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
settext(paras[0], "Context-Aware Anomaly Detection and Device Localisation in Smart Homes using a Neuro-Symbolic Spatio-Temporal Graph", 32)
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
add(c, [N("A smart-home safety system must decide, from a few power meters, whether an unusual reading means a risky change in how the home is used, a faulty meter, or corrupted data. A threshold on one meter cannot tell these apart, because ordinary use, such as starting a mixer, looks like a fault. We propose a neuro-symbolic approach that combines physical rules with a learned graph of how devices on one circuit influence each other, in time (one switches after another) and in space (they share the same supply), and with a model of what is normal at each hour of the day. The system raises an alarm together with a probable cause and points to the device involved. We evaluate it on a three-socket board we instrumented and on a public year-long household dataset.")], 27, after=4)

# ---- Introduction
c = T.cell(1, 0)
add(c, [B("The challenge: three suspects, one reading. "), N("A phone charger, a speaker and a kitchen mixer share one extension board. The power meter jumps. Is the mixer simply starting (normal), is a meter misreading (instrument fault), or was the number damaged on its way to the cloud (data-path fault)? Guess wrong and a system either misses a hazard or raises false alarms until people switch it off.")], 20, after=4)
add(c, [B("Why a shared circuit makes it harder. "), N("In a house, the distribution board (the fuse box) holds one circuit breaker per circuit. That breaker is the only switch that cuts power to every socket on the circuit, and it cannot single out one socket. So (i) a fault on one plug trips them all, and (ii) all sockets share one voltage: a heavy load on one lowers the voltage on its neighbours. Where a device sits on the circuit changes what the others read.")], 20, after=4)
add(c, [B("Our idea. "), N("Physical rules say what can never be true (power cannot exceed voltage × current). A learned graph says what usually happens: each device is a node, a time edge means “B tends to switch on a fixed time after A”, a space edge means “B’s voltage moves when A switches”. A time-of-day model says what is normal at this hour. Together they say whether a reading is unusual and why.")], 20, after=4)
add(c, [B("Goal. "), N("Detect anomalies, name the likely cause, and localise the device, without hand-written rules per household.")], 20, after=4)

# ---- Data acquisition (vertical steps + trace)
c = T.cell(2, 0)
for t_ in ("1  Sensing: three PZEM-004T meters, one per socket, measure voltage, current and power.",
           "2  Transport: an ESP32 sends a reading about every 20 s to the ThingSpeak cloud.",
           "3  Experiment: a timed script switches the charger, mixer and speaker; every action is time-stamped."):
    add(c, [N(t_)], 20, after=2)
da_y = Y[2] + 2.3
pic("fig2_mixer_trace.png", XL, da_y, 7.6)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 2.55), Inches(9.4), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Mixer power with the logged ON (green) and OFF (red) times.", False, True)], 18)

# ---- Methodology: plain steps
box = s.shapes.add_textbox(Inches(XL - 0.1), Inches(Y[4] + 0.75), Inches(9.6), Inches(6.0)); tfm = box.text_frame; tfm.word_wrap = True
def mpar(parts, sz, first=False, before=3):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); par.space_before = Pt(before); par.space_after = Pt(0); runs(par, parts, sz); return par
def code(lines, sz=13):
    for ln in lines:
        par = tfm.add_paragraph(); par.space_after = Pt(0)
        r = par.add_run(); r.text = ln; r.font.size = Pt(sz); r.font.name = "Courier New"
mpar([B("Step 1 – Find the switching moments. "), N("A jump in power that stays is a device turning on or off. Each one is an event (plug, time, up or down).")], 17, first=True)
mpar([B("Step 2 – Build the graph. "), N("Every device is a node. For each pair (A, B) we ask: does B switch after A, at a repeatable delay, more often than when B’s times are shuffled? Pairs that pass become time edges. Devices on the same circuit are also joined by space edges, from how voltage moves when a neighbour switches.")], 17)
mpar([B("Step 3 – Learn the hour. "), N("A zone is one metered socket (in the public dataset, one room’s devices). We count which zones are on together at each hour; a combination rare at that hour is “surprising”.")], 17)
mpar([B("Step 4 – Check the physics. "), N("Rules reject impossible readings, e.g. power above voltage × current, or one meter’s voltage far from the other two.")], 17)
mpar([B("Combine. "), N("Steps 2–4 run on the same events. Physics violations give a cause (meter or data path); a missing graph edge or an hour-unusual state means the household changed what it does. All go in one alarm table.")], 17)
mpar([B("Evaluate. "), N("Learn on the first half of the data and test on the second; compare with shuffled times (false-discovery controlled); inject faults and compare with two standard detectors.")], 17)
mpar([B("Core of Step 2 (from our code)")], 16, before=5)
code(["for A in events:  for B in events:",
      "  hit[d] = #{A followed by B within (d, d+w]}",
      "  z = (hit - mean_shuffled) / sd_shuffled",
      "  p = (1 + #{shuffles >= best z}) / (1 + N)",
      "keep edge if q < .05 (false-discovery) and lift >= 1.5"], 13)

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

txt(ry, 0.4, [[B("1  The learned graph on our board (time edges and space edges)")]], 20)
pic("fig7_graph.png", XR + 1.0, ry + 0.45, 7.4)
y = ry + 3.85
table([("A → B (A switches, then B)", "B followed A", "delay", "lift", "q", "why it exists"),
       ("charger on → mixer on", "6 of 10", "36.5 s", "3.5", "0.017", "designed"),
       ("mixer on → charger off", "6 of 18", "97 s", "4.2", "0.006", "script pause"),
       ("mixer off → charger on", "6 of 17", "148 s", "2.7", "0.006", "script pause"),
       ("mixer on → speaker off", "5 of 18", "58 s", "2.8", "0.012", "script pause")], [3.3, 1.4, 1.0, 0.7, 0.9, 1.9], y, 15, 0.34)
txt(y + 1.8, 1.5, [[B("Reading it. "), N("“B followed A” counts how often B switched within 5 min of A. “Delay” is the typical wait between them. Lift is how much more often than chance (0.63 ÷ 0.20 = 3.5); q is the p-value corrected for testing many pairs. “Script pause” means a wait we ourselves put between actions, so it repeats by construction: the learner finds it, but it is not a household habit. Only the first row was designed.")]], 15)
y = ry + 7.2
txt(y, 0.4, [[B("2  Same learner on a real year-long household (AMPds2, device codes)")]], 20)
txt(y + 0.45, 1.5, [[N("Learned on year 1, re-tested on year 2 (events = devices switching ON/OFF, 148,466 of them; 17 devices). Year 1 gave 543 time edges, with delays of 5 to 16 min; 435 of them (80%) appear again in year 2. The 15 strongest all involve the water heater (4,981 switch-ons): other devices change state within minutes of it, e.g. the TV turns on about 9 min after it switches off. With delays of 20 min or more, no edge passed the test. So the patterns that repeat are short-range coupling, not long habits. Names are AMPds2 codes.")]], 15)
y = ry + 9.25
txt(y, 0.4, [[B("3  Hour-of-day model on the same household (learn year 1, test year 2)")]], 20)
pic("fig6_habits.png", XR + 1.8, y + 0.4, 5.6)
txt(y + 2.5, 1.8, [[B("Reading it. "), N("The score is the average log-probability the model gave to what really happened in each 5-minute slot. Higher is better: −2.27 means a typical true state was given probability e^−2.27 ≈ 10%; our hour-aware model scores −2.03 (≈ 13%), against −2.22 (≈ 11%) for a fixed day/night split. The gain, +0.19 (interval 0.18 to 0.20), is small per slot but consistent. Each device keeps its own habit: the TV is almost never on at midnight, the fridge is on all day.")]], 15)
y = ry + 13.3
txt(y, 0.9, [[B("4  Physics checks vs two standard detectors (injected faults). "), N("Recall, the share of injected faults caught at the same false-alarm rate: our checks 0.70, linear predictor 0.69, Isolation Forest [1] 0.67. Accuracy is a tie; ours needs no training and names a cause.")]], 15)

# ---- Conclusions (rows 3-4 merged at right)
c = T.cell(3, 1)
add(c, [B("• "), N("On our board the learner recovered the one designed pattern (charger on, then mixer on, 36.5 s later) and showed that mixer switching shifts the voltage seen by its neighbours: the graph has both time and space edges.")], 21, after=3)
add(c, [B("• "), N("On a real year-long household, 435 of 543 time edges found in year 1 reappeared in year 2, all at delays under 16 min; none appeared at 20 min or more, and the strongest centre on the water heater.")], 21, after=3)
add(c, [B("• "), N("An hour-aware model predicted a real household’s next year better than a fixed day/night split (average log-probability −2.03 vs −2.22).")], 21, after=3)
add(c, [B("• "), N("Physics checks match standard detectors in accuracy and add a cause.")], 21, after=3)
add(c, [B("Limits. "), N("One board, one public household, no graph transformer yet. Next: iAWE (Indian household), weeks-long deployment, a learned attention layer over the graph.")], 21, after=3)

# ---- References (IEEE style)
c = T.cell(5, 1)
for ref in ("[1] F. T. Liu, K. M. Ting and Z.-H. Zhou, “Isolation forest,” in Proc. 8th IEEE Int. Conf. Data Mining (ICDM), Pisa, Italy, 2008, pp. 413–422.",
            "[2] Y. Benjamini and Y. Hochberg, “Controlling the false discovery rate: a practical and powerful approach to multiple testing,” J. R. Stat. Soc. B, vol. 57, no. 1, pp. 289–300, 1995.",
            "[3] S. Makonin, B. Ellert, I. V. Bajić and F. Popowich, “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014,” Sci. Data, vol. 3, art. 160037, 2016.",
            "[4] E. B. Wilson, “Probable inference, the law of succession, and statistical inference,” J. Am. Stat. Assoc., vol. 22, no. 158, pp. 209–212, 1927."):
    add(c, [N(ref)], 19, after=4)
prs.save(out); print("saved", out)
