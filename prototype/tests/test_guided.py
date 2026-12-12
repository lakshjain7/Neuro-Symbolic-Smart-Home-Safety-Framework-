import glob
import os

import pytest

from nsg.actionlog import ActionLog, read_log
from nsg.guided import estimate_minutes, parse_script, run

SESSIONS = os.path.join(os.path.dirname(__file__), "..", "sessions")


def test_parse_basic_steps():
    steps = parse_script("""
# comment
ACT 3 on mixer ; speed 1 | Mixer ON
NOTE speed 2 | knob
MAIN_OFF | cut
WAIT 12 | rest
SAY | set up
""")
    assert [s.kind for s in steps] == ["act", "note", "main_off", "wait", "say"]
    a = steps[0]
    assert (a.node, a.action, a.device, a.note) == (3, "on", "mixer", "speed 1")
    assert steps[3].seconds == 12


@pytest.mark.parametrize("bad", ["ACT 3 maybe mixer | x", "ACT | x", "WAIT abc", "SAY", "JUMP 3"])
def test_parse_rejects_bad_lines(bad):
    with pytest.raises(ValueError):
        parse_script(bad)


def test_every_shipped_session_script_parses():
    files = sorted(glob.glob(os.path.join(SESSIONS, "*.txt")))
    assert len(files) >= 4
    for f in files:
        with open(f, encoding="utf-8") as fh:
            steps = parse_script(fh.read())
        acts = [s for s in steps if s.kind == "act"]
        # every device that is switched on is also switched off later in the same script
        on = {(s.node, s.device) for s in acts if s.action == "on"}
        off = {(s.node, s.device) for s in acts if s.action == "off"}
        assert on <= off, (f, on - off)
        assert 20 < estimate_minutes(steps) < 60


def test_run_logs_on_enter_and_handles_skip_remark_quit(tmp_path):
    steps = parse_script("""
SAY | setup
ACT 3 on mixer ; speed 1 | on
WAIT 5 | w
ACT 3 off mixer | off
NOTE odd | note
MAIN_ON | back
""")
    # SAY -> Enter (nothing logged); on -> Enter; off -> remark; NOTE -> skip; MAIN_ON -> Enter
    answers = iter(["", "", "bumped", "skip", ""])
    lg = ActionLog(str(tmp_path / "a.csv"))
    n = run(steps, lg, scale=0, inp=lambda _p: next(answers), out=lambda *a, **k: None, sleep=lambda s: None)
    assert n == 3
    df = read_log(str(tmp_path / "a.csv"))
    assert list(df["kind"]) == ["action", "action", "main_on"]
    assert df.loc[1, "note"] == "bumped"


def test_run_row_contents(tmp_path):
    steps = parse_script("""
ACT 3 on mixer ; speed 1 | on
ACT 3 off mixer | off
NOTE knob | n
MAIN_OFF | cut
""")
    answers = iter(["remark", "", "", ""])
    lg = ActionLog(str(tmp_path / "a.csv"))
    n = run(steps, lg, scale=0, inp=lambda _p: next(answers), out=lambda *a, **k: None, sleep=lambda s: None)
    assert n == 4
    df = read_log(str(tmp_path / "a.csv"))
    assert list(df["kind"]) == ["action", "action", "note", "main_off"]
    assert df.loc[0, "note"] == "speed 1 / remark"
    assert df.loc[0, "node"] == 3 and df.loc[0, "device"] == "mixer" and df.loc[0, "action"] == "on"
    assert df.loc[1, "action"] == "off"


def test_run_start_resumes_and_quit_stops(tmp_path):
    steps = parse_script("ACT 1 on a | x\nACT 1 off a | y\nACT 2 on b | z\n")
    answers = iter(["", "q"])
    lg = ActionLog(str(tmp_path / "a.csv"))
    n = run(steps, lg, start=2, inp=lambda _p: next(answers), out=lambda *a, **k: None, sleep=lambda s: None)
    assert n == 1
    df = read_log(str(tmp_path / "a.csv"))
    assert list(df["action"]) == ["off"]
