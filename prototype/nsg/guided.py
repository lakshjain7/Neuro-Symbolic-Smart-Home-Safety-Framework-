"""Guided data-collection session: shows each step, counts down the waits and logs
an action only when the operator presses Enter (so the timestamp is the moment of
the real switch). Writes the same CSV as ``nsg.actionlog``.

Script file, one step per line, ``KIND args [; auto-note] | instruction``:

    ACT 3 on mixer ; speed 1 | Switch the mixer ON, press Enter at that moment
    ACT 3 off mixer | Switch it OFF, press Enter at that moment
    NOTE speed 2 | Turn the knob to 2, press Enter at that moment
    MAIN_OFF | Cut the main switch, press Enter
    MAIN_ON  | Restore the main switch, press Enter
    WAIT 60 | mixer running      (countdown, nothing is logged)
    SAY | Set things up, then press Enter   (not logged)
    # comment

At any prompt: type a remark before Enter and it is saved as a note on that row;
``skip`` skips the step without logging; ``q`` ends the session.
Run:  python -m nsg.guided --script sessions/A_singles.txt --out data/sessions/s02/actions.csv
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from typing import Callable, List, Optional

from .actionlog import ActionLog

PROMPT_SECONDS = 15.0  # rough time a person needs per prompt (for estimates)


@dataclass
class Step:
    kind: str                      # act, note, main_off, main_on, wait, say
    text: str                      # instruction shown to the operator
    node: Optional[int] = None
    action: str = ""
    device: str = ""
    note: str = ""
    seconds: float = 0.0
    line_no: int = 0


def parse_script(text: str) -> List[Step]:
    steps: List[Step] = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        spec, _, instr = line.partition("|")
        instr = instr.strip()
        spec, _, auto = spec.partition(";")
        auto = auto.strip()
        parts = spec.split()
        if not parts:
            raise ValueError(f"line {n}: empty step")
        head = parts[0].upper()
        try:
            if head == "ACT":
                node, action = int(parts[1]), parts[2].lower()
                if action not in ("on", "off"):
                    raise ValueError("action must be on or off")
                steps.append(Step("act", instr or f"plug {node} {action}", node=node, action=action,
                                  device=" ".join(parts[3:]), note=auto, line_no=n))
            elif head == "NOTE":
                note = " ".join(parts[1:])
                steps.append(Step("note", instr or note, note=note, line_no=n))
            elif head in ("MAIN_OFF", "MAIN_ON"):
                steps.append(Step(head.lower(), instr or head, note=auto, line_no=n))
            elif head == "WAIT":
                steps.append(Step("wait", instr or "wait", seconds=float(parts[1]), line_no=n))
            elif head == "SAY":
                if not instr:
                    raise ValueError("SAY needs text after |")
                steps.append(Step("say", instr, line_no=n))
            else:
                raise ValueError(f"unknown step {head!r}")
        except (IndexError, ValueError) as e:
            raise ValueError(f"line {n}: {e}: {raw.strip()!r}") from None
    return steps


def estimate_minutes(steps: List[Step], scale: float = 1.0) -> float:
    waits = sum(s.seconds for s in steps if s.kind == "wait") * scale
    prompts = sum(1 for s in steps if s.kind != "wait") * PROMPT_SECONDS
    return (waits + prompts) / 60.0


def _countdown(seconds: float, text: str, out, sleep) -> None:
    left = int(round(seconds))
    try:
        while left > 0:
            out(f"\r  wait {left:4d} s   {text}        ", end="", flush=True)
            sleep(1)
            left -= 1
    except KeyboardInterrupt:
        out("\n  (wait skipped)")
        return
    out("\r" + " " * 70 + "\r\a", end="", flush=True)


def run(steps: List[Step], log: ActionLog, scale: float = 1.0, start: int = 1,
        inp: Callable[[str], str] = input, out: Callable = print,
        sleep: Callable[[float], None] = time.sleep) -> int:
    """Run the steps. Returns the number of rows written to the log."""
    written, total = 0, len(steps)
    for i, st in enumerate(steps, 1):
        if i < start:
            continue
        out(f"\n[{i}/{total}] {st.kind.upper()}  {st.text}")
        if st.kind == "wait":
            _countdown(st.seconds * scale, st.text, out, sleep)
            continue
        out("\a", end="")
        hint = "Enter when done" if st.kind == "say" else "press Enter AT THE MOMENT you do it"
        resp = inp(f"  ({hint}; remark / skip / q) > ").strip()
        if resp.lower() in ("q", "quit"):
            out("session ended by operator")
            break
        if resp.lower() == "skip" or st.kind == "say":
            if resp.lower() == "skip":
                out("  skipped, nothing logged")
            continue
        note = " / ".join(x for x in (st.note, resp) if x)
        if st.kind == "act":
            row = log.log("action", node=st.node, device=st.device, action=st.action, note=note)
        elif st.kind == "note":
            row = log.log("note", note=note)
        else:
            row = log.log(st.kind, note=note)
        written += 1
        out(f"  logged {row['ts']}  {row['kind']} {row['node']} {row['device']} {row['action']} {row['note']}")
    out(f"\nsession finished: {written} rows logged")
    return written


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", help="actions CSV (appended to)")
    ap.add_argument("--tz", default="Asia/Kolkata")
    ap.add_argument("--start", type=int, default=1, help="resume from this step number")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply wait times (0 = dry run)")
    ap.add_argument("--estimate", action="store_true", help="only print the expected duration")
    a = ap.parse_args(argv)
    with open(a.script, encoding="utf-8") as fh:
        steps = parse_script(fh.read())
    n_prompts = sum(1 for s in steps if s.kind in ("act", "note", "main_off", "main_on"))
    print(f"{a.script}: {len(steps)} steps, {n_prompts} logged actions, "
          f"about {estimate_minutes(steps, a.scale):.0f} min")
    if a.estimate:
        return
    if not a.out:
        sys.exit("--out is required")
    log = ActionLog(a.out, a.tz)
    log.log("note", note=f"guided script {a.script} start")
    run(steps, log, scale=a.scale, start=a.start)


if __name__ == "__main__":
    main()
