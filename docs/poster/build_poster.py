"""Fill the CBIT poster template. Usage: python docs/poster/build_poster.py <template.pptx> <out.pptx>"""
import sys, os, copy
from pptx import Presentation
from pptx.util import Pt, Inches, Emu
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
HERE = os.path.dirname(__file__)
tpl, out = sys.argv[1], sys.argv[2]
prs = Presentation(tpl); s = prs.slides[0]
FONT = "Times New Roman"

for sh in list(s.shapes):                       # remove template instructions
    if sh.name in ("TextBox 2", "Group 6", "TextBox 14", "TextBox 4"):
        sh._element.getparent().remove(sh._element)
tables = {sh.name: sh for sh in s.shapes if sh.has_table}

def runs(par, parts, size, color=None):
    for txt, bold, ital in parts:
        r = par.add_run(); r.text = txt; r.font.size = Pt(size); r.font.bold = bold; r.font.italic = ital; r.font.name = FONT
        if color: r.font.color.rgb = RGBColor(*color)

def add(cell, parts, size=24, align=PP_ALIGN.LEFT, after=4, color=None):
    tf = cell.text_frame; par = tf.add_paragraph(); par.alignment = align; par.space_after = Pt(after)
    if isinstance(parts, str): parts = [(parts, False, False)]
    runs(par, parts, size, color); return par
def B(t): return (t, True, False)
def N(t): return (t, False, False)
def I(t): return (t, False, True)

# ---- title cell
tc = tables["Table 12"].table.cell(0, 0); tf = tc.text_frame
paras = tf.paragraphs
def settext(par, txt, size=None):
    rs = par.runs; rs[0].text = txt
    for r in rs[1:]: r.text = ""
    if size: rs[0].font.size = Pt(size)
settext(paras[0], "Context-Aware Anomaly Detection and Device Localisation in Smart Homes using a Neuro-Symbolic Spatio-Temporal Graph Transformer", 30)
settext(paras[1], "Laksh Jain, Author 2 and Author 3", 24)
settext(paras[2], "Department of ______, Chaitanya Bharathi Institute of Technology", 20)
for p_ in paras[3:]: p_._p.getparent().remove(p_._p)

T = tables["Table 13"].table
from pptx.enum.text import MSO_ANCHOR
for r_ in T.rows:                                # drop the template's hidden empty paragraphs; anchor text at the top
    for c_ in r_.cells:
        for p_ in list(c_.text_frame.paragraphs)[1:]: p_._p.getparent().remove(p_._p)
        c_.vertical_anchor = MSO_ANCHOR.TOP
L = Emu(tables["Table 13"].left).inches; TOP = Emu(tables["Table 13"].top).inches
CW = 10.1; PIC_W = 9.4
def pic(name, x_in, y_in, w=PIC_W): return s.shapes.add_picture(os.path.join(HERE, name), Inches(x_in), Inches(y_in), width=Inches(w))
XL, XR = L + 0.35, L + CW + 0.35
Y = [TOP]; 
for r in T.rows: Y.append(Y[-1] + Emu(r.height).inches)

# ---- Abstract (one paragraph, no findings)
c = T.cell(0, 0)
add(c, [N("Anomaly detection in smart homes means recognising when a device’s behaviour departs from what is normal for that device, at that hour, given what the other devices are doing. A threshold on one meter cannot do this: a reading that is ordinary at one time is anomalous at another. We propose a neuro-symbolic approach. Patterns of how devices switch in time, and share one supply in space, are learned as a graph. A time-of-day model and a graph transformer score each reading against that context, and physical rules name the likely cause. The system raises an alarm, states whether the cause is changed use, a faulty meter or corrupted data, and points to the device involved. It is built on a three-socket testbed and evaluated on a public year-long household dataset and a larger benchmark home.")], 25, after=4)

# ---- Introduction
c = T.cell(1, 0)
add(c, [B("The problem. "), N("A smart home streams power readings from many devices. The task is to detect anomalies: readings or activity that depart from what is normal for a device, at that hour, given what its neighbours are doing. Context decides: 1.5 kW is normal for a kettle at 7 am and a hazard for a stove ring at 3 am. Safety follows from detection, but detection is the task.")], 20, after=4)
add(c, [B("Three possible causes. "), N("A change in how the home is used, a faulty meter, or data corrupted on its way to the cloud can look the same on one meter. A detector should also say which.")], 20, after=4)
add(c, [B("Why a shared circuit matters. "), N("In a house, the distribution board (fuse box) holds one circuit breaker per circuit. It is the only switch that cuts every socket on that circuit, and it cannot single one out. All sockets share one voltage, so a heavy load on one lowers the voltage on its neighbours: where a device sits changes what the others read.")], 20, after=4)
add(c, [B("Our idea: patterns first, then detection. "), N("(1) Learn patterns as a graph: “B switches on a fixed time after A” (time) and “B’s voltage moves when A switches” (space). (2) Score each reading against its context: the device’s own history, its neighbours along graph edges, and the hour. (3) Apply physical rules to name the cause.")], 20, after=4)

# ---- Data acquisition: testbed photo + data sources
c = T.cell(2, 0)
add(c, [N("Three PZEM-004T meters, one per socket, measure voltage, current and power about every 20 s. An ESP32 sends them to a cloud channel. Timed sessions switch a charger, a speaker and a mixer, and every action is logged.")], 18, after=2)
da_y = Y[2] + 1.55
pic("fig_testbed.png", XL, da_y, 2.8)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.4), Inches(3.6), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Testbed: one 3-socket board on one C16 breaker.", False, True)], 15)
gt = s.shapes.add_table(5, 3, Inches(XL + 3.2), Inches(da_y + 0.05), Inches(6.2), Inches(3.6)).table
rows_ = [("Source", "Data", "Used for"),
         ("Testbed (real)", "3 plugs on 1 circuit; V, I, P, f, E; 78 logged actions", "event extraction, patterns, voltage coupling, fault checks"),
         ("AMPds2 [3] (real, public)", "1 house, 21 meters, 1-min, 2 years", "patterns, hour-of-day model"),
         ("Benchmark home (synthetic)", "8 devices, 2 circuits, 26 days, 1-min; 60 injected anomalies", "graph transformer, edge learning"),
         ("Injected faults", "faults added to the testbed recording", "fault checks, Isolation Forest")]
for ri, row in enumerate(rows_):
    gt.rows[ri].height = Inches(0.4 if ri == 0 else 0.8)
    for ci, v in enumerate(row):
        cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.03)
        runs(cell.text_frame.paragraphs[0], [(v, ri == 0 or ci == 0, False)], 13)
for ci, w_ in enumerate([1.6, 2.4, 2.2]): gt.columns[ci].width = Inches(w_)

# ---- Methodology
box = s.shapes.add_textbox(Inches(XL - 0.1), Inches(Y[4] + 0.7), Inches(9.6), Inches(6.0)); tfm = box.text_frame; tfm.word_wrap = True
def mpar(parts, sz, first=False, before=3):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); par.space_before = Pt(before); par.space_after = Pt(0); runs(par, parts, sz); return par
def code(lines, sz=13):
    for ln in lines:
        par = tfm.add_paragraph(); par.space_after = Pt(0)
        r = par.add_run(); r.text = ln; r.font.size = Pt(sz); r.font.name = "Courier New"
mpar([B("1  Events. "), N("A power jump that stays is a device switching on or off: an event (device, time, direction).")], 17, first=True)
mpar([B("2  Patterns → graph. "), N("Every device is a node. For each pair (A, B), does B switch after A at a repeatable delay more often than when B’s times are shuffled? Passing pairs become time edges (false discovery controlled [2]). Devices on one circuit are joined by space edges. This pattern-learning stage produces the structure the detectors use.")], 17)
mpar([B("3  Scoring in context. "), N("Pattern rule: a learned follower that fails to follow its trigger raises an alarm. Hour model: states unlikely at this hour are surprising. Graph transformer: attention over each device’s recent past and, along graph edges, over its neighbours, plus the hour, predicts a hidden device’s readings; the surprise −ln P of the true readings is the score, and the highest-scoring device is the suspect. Isolation Forest [1] scores each device’s readings alone, with no hour and no neighbours.")], 17)
mpar([B("4  Cause. "), N("Physical rules (power cannot exceed voltage × current; meters on one supply agree on voltage) label meter faults and data-path faults.")], 17)
mpar([B("5  Output and evaluation. "), N("One alarm table: time, device, type, cause. Learned on the first part of the data, tested on the rest, with faults injected at known times.")], 17)
mpar([B("Core of step 2 (from our code)")], 15, before=3)
code(["z = (hits(A then B in (d, d+w]) - shuffled) / sd",
      "p = (1 + #{shuffles >= best z}) / (1 + N)",
      "keep edge if q < .05 and lift >= 1.5"], 14)

# ---- Results (rows 0-2 merged at right)
c = T.cell(0, 1)
ry = Y[0] + 0.6
def txt(y, h, parts_list, sz):
    bx = s.shapes.add_textbox(Inches(XR), Inches(y), Inches(9.4), Inches(h)); f_ = bx.text_frame; f_.word_wrap = True
    for k, parts in enumerate(parts_list):
        par = f_.paragraphs[0] if k == 0 else f_.add_paragraph(); par.space_after = Pt(3); runs(par, parts, sz)
def table(rows, widths, y, size, rh=0.36):
    gt = s.shapes.add_table(len(rows), len(widths), Inches(XR), Inches(y), Inches(sum(widths)), Inches(rh * len(rows))).table
    for ri, row in enumerate(rows):
        gt.rows[ri].height = Inches(rh)
        for ci, v in enumerate(row):
            cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.02)
            runs(cell.text_frame.paragraphs[0], [(v, ri == 0, False)], size)
            cell.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
    for ci, w_ in enumerate(widths): gt.columns[ci].width = Inches(w_)

txt(ry, 0.4, [[B("1  Patterns on the testbed: a graph with time and space edges")]], 20)
pic("fig7_graph.png", XR + 1.4, ry + 0.4, 6.4)
y = ry + 3.4
table([("A → B (A switches, then B)", "B followed A", "delay", "lift", "q", "origin"),
       ("charger on → mixer on", "6 of 10", "36.5 s", "3.5", "0.017", "designed"),
       ("mixer on → charger off", "6 of 18", "97 s", "4.2", "0.006", "scripted wait"),
       ("mixer off → charger on", "6 of 17", "148 s", "2.7", "0.006", "scripted wait"),
       ("mixer on → speaker off", "5 of 18", "58 s", "2.8", "0.012", "scripted wait")], [3.3, 1.4, 1.0, 0.7, 0.9, 1.9], y, 14, 0.31)
txt(y + 1.6, 1.3, [[B("Reading it. "), N("“B followed A”: B switched within 5 min of A. “Delay”: typical wait between them. Lift: how much more often than chance (0.63 ÷ 0.20 = 3.5). q: p-value corrected for testing many pairs. Rows marked “scripted wait” come from the pauses in our timed sessions.")]], 14)
y = ry + 5.75
txt(y, 0.4, [[B("2  Patterns in a real household (AMPds2, 17 devices, 148,466 switch events)")]], 20)
txt(y + 0.4, 1.4, [[N("Learned on year 1 and re-tested on year 2, the learner found 543 time edges, with delays of 5 to 16 min, and 435 of them (80%) appeared again in year 2. The strongest centre on the water heater (4,981 switch-ons): other devices change state within minutes of it, for example the TV turns on about 9 min after it switches off.")]], 15)
y = ry + 7.3
txt(y, 0.4, [[B("3  Patterns and context used for detection")]], 20)
txt(y + 0.4, 2.7, [[B("Pattern rule. "), N("On 10 benchmark recordings of 24 h each with the follower withheld, the learned graph caught 100% of missing followers at 0.02 false alarms per hour; checking every device pair also caught 100% but raised 5.89 false alarms per hour.")],
                   [B("Graph transformer (benchmark home, 60 injected anomalies, about 2 false alarms per day). "), N("It flagged 19 and named the right device in all 19; a context-free z-score flagged 12 and named 6. Use at the wrong hour: 8 of 12 against 0. Data spikes: 11 of 12 against 6.")],
                   [B("Isolation Forest [1] on faults injected into the testbed recording. "), N("Recall (share of faults caught) 0.67; our physics checks 0.70, and they name a cause.")]], 15)
y = ry + 10.3
txt(y, 0.4, [[B("4  Hour-of-day model on AMPds2 (learn year 1, test year 2)")]], 20)
pic("fig6_habits.png", XR + 2.2, y + 0.4, 4.8)
txt(y + 2.15, 1.3, [[B("Reading it. "), N("Score = average log-probability given to what really happened in each 5-min slot (higher is better). −2.27 means a typical true state got probability e^−2.27 ≈ 10%; our hour model scores −2.03 (≈ 13%), a fixed day/night split −2.22 (≈ 11%). Each device has its own habit (the TV is almost never on at midnight).")]], 15)

# ---- Conclusions (rows 3-4 merged at right)
c = T.cell(3, 1)
add(c, [B("• "), N("Switching and shared-supply patterns can be learned as a graph from a few meters: the designed charger → mixer pattern (36.5 s) was recovered on the testbed, and 435 of 543 patterns from year 1 of a real household reappeared in year 2.")], 20, after=3)
add(c, [B("• "), N("Patterns drive detection: the learned graph catches missing followers at 0.02 false alarms per hour, against 5.89 when every pair is checked.")], 20, after=3)
add(c, [B("• "), N("The graph transformer flags use at the wrong hour and data spikes that a context-free score misses (19 against 12 of 60 anomalies, right device in 19 against 6); the hour model explains a real household’s next year better than a fixed day/night split (−2.03 against −2.22).")], 20, after=3)
add(c, [B("• "), N("Physical rules name the cause. Next: more rooms and homes (iAWE), longer deployment.")], 20, after=3)

# ---- References (IEEE style)
c = T.cell(5, 1)
for ref in ("[1] F. T. Liu, K. M. Ting and Z.-H. Zhou, “Isolation forest,” in Proc. 8th IEEE Int. Conf. Data Mining (ICDM), Pisa, Italy, 2008, pp. 413–422.",
            "[2] Y. Benjamini and Y. Hochberg, “Controlling the false discovery rate: a practical and powerful approach to multiple testing,” J. R. Stat. Soc. B, vol. 57, no. 1, pp. 289–300, 1995.",
            "[3] S. Makonin, B. Ellert, I. V. Bajić and F. Popowich, “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014,” Sci. Data, vol. 3, art. 160037, 2016."):
    add(c, [N(ref)], 19, after=4)
prs.save(out); print("saved", out)
