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
settext(paras[0], "Learning What Is Normal for a Plug Board: Fault, Relation and Time-of-Day Checks from Three Power Meters", 34)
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

# ---- Abstract
c = T.cell(0, 0)
add(c, [B("Problem. "), N("An odd reading on a shared power strip can come from the household, the meter, or the data path. Telling them apart needs an algorithm that knows what is normal.")], 24)
add(c, [B("Algorithms. "), N("(1) Event extraction from power steps. (2) Relation learning: “A then B after d seconds”, tested against shuffled event times. (3) Time context: surprise = −ln P(plugs on | hour). (4) Fault checks that name a likely cause.")], 24)
add(c, [B("Findings. "), N("The relation learner recovered the intended charger→mixer pattern (delay 36.5 s) and also exposed structure created by the experiment script; on a synthetic benchmark it recovered a planted 120 s delay as 117 s. On a year of real household data (AMPds2), hour-aware surprise explained the next year better than a fixed day/night split (+0.19 nats per 5-min sample, interval 0.18 to 0.20). The fault checks match two standard detectors and add a cause label.")], 24)

# ---- Introduction (text + pipeline figure)
c = T.cell(1, 0)
add(c, [B("Why a power strip is hard. "), N("One breaker, no per-plug switch: all plugs share one supply, so a load on plug 3 also moves the voltage seen on plugs 1 and 2. A threshold on one meter cannot tell a new load from a faulty meter.")], 21, after=3)
add(c, [B("Neuro-symbolic idea. "), N("Symbolic: physics rules that must hold (P ≤ V·I, same supply voltage on all meters). Learned: which plug tends to switch after which, and which combinations are normal at each hour.")], 21, after=3)
pic("fig1_pipeline.png", XL, Y[1] + 3.5, PIC_W)

# ---- Data acquisition  (rows 2-3 merged at left)
c = T.cell(2, 0)
add(c, [N("3 PZEM-004T → ESP32 → ThingSpeak, one reading per ~20 s (V, I, P, S, pf, f, energy). One 3-socket board on one C16 breaker. Guided run: charger, speaker and mixer switched on a timed script; each action timestamped.")], 21)
da_y = Y[2] + 1.75
pic("fig2_mixer_trace.png", XL, da_y, 8.9)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.15), Inches(9.4), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Mixer power with logged ON/OFF. Algorithm 1 locates 63/78 logged actions.", False, True)], 17)

# ---- Methodology: split / use / combine / evaluate + one real snippet + algorithm steps
box = s.shapes.add_textbox(Inches(XL - 0.1), Inches(Y[4] + 0.75), Inches(9.6), Inches(6.0)); tfm = box.text_frame; tfm.word_wrap = True
def mpar(parts, sz, first=False, before=3):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); par.space_before = Pt(before); par.space_after = Pt(0); runs(par, parts, sz); return par
def code(lines, sz=13):
    for ln in lines:
        par = tfm.add_paragraph(); par.space_after = Pt(0)
        r = par.add_run(); r.text = ln; r.font.size = Pt(sz); r.font.name = "Courier New"
mpar([B("Split. "), N("Four independent components read the same stream: (1) events, (2) relations, (3) time context, (4) fault checks. Each is trained and scored on its own.")], 17, first=True)
mpar([B("Use. "), N("Meters → events (power steps) → relations and context learn “normal” → fault checks run live. Alarm = a broken pattern, an hour-unusual state, or a physics violation.")], 17)
mpar([B("Combine. "), N("One alarm table (time, plug, type, cause). Fault checks give instrument / data-path / undetermined; a broken pattern or hour-unusual state points to a change in household use.")], 17)
mpar([B("Evaluate. "), N("Held-out time (train year 1, test year 2); shuffled-time nulls with FDR; faults injected at a matched false-alarm rate against two baselines; a planted-answer benchmark.")], 17)
mpar([B("Algorithm 2 core (condensed from the code)")], 17, before=6)
code(["for A in event_types:  for B in event_types:",
      "  hit[d] = #{A: B in (d, d+w]}      # every delay band d",
      "  z = (hit - mean_null) / sd_null   # null: B shifted +-150 s",
      "  best = argmax(z);  p = (1+#{null_max >= z[best]})/(1+N)",
      "q = benjamini_hochberg(p)  # keep q<.05, lift>=1.5, hits>=4"], 14)
mpar([B("Steps of the other algorithms")], 17, before=6)
mpar([B("1 Events: "), N("D = mean of next 3 P − mean of previous 3 P; step if |D| > max(3σ, 2 W); a short up-and-back pulse counts as ON+OFF.")], 15, before=1)
mpar([B("3 Context: "), N("P(c|h) = (Σ K(h,b) N[b,c] + α) / (Σ K(h,b) N[b] + α|C|); surprise = −ln P; alarm if above the 99th percentile of training for k samples.")], 15, before=1)
mpar([B("4 Faults: "), N("range → data path; P > 1.05·V·I, frozen voltage, or one meter > 2 V off the median of three → instrument; other outliers → undetermined.")], 15, before=1)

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

txt(ry, 0.4, [[B("1  What Algorithm 2 finds: repeatable “A then B” patterns")]], 20)
pic("fig5_relations.png", XR + 1.2, ry + 0.45, 7.0)
y = ry + 2.15
table([("Relation (A → B)", "hits", "delay", "lift", "q", "origin"),
       ("charger on → mixer on", "6/10", "36.5 s", "3.5", "0.017", "intended"),
       ("mixer on → charger off", "6/18", "97 s", "4.2", "0.006", "script rest"),
       ("mixer off → charger on", "6/17", "148 s", "2.7", "0.006", "script rest"),
       ("mixer on → charger on", "6/18", "196 s", "4.3", "0.008", "script rest"),
       ("mixer on → speaker off", "5/18", "58 s", "2.8", "0.012", "script rest"),
       ("mixer off → charger off", "5/17", "39 s", "5.0", "0.036", "script wait")], [3.0, 0.9, 1.1, 0.8, 1.0, 2.6], y, 16)
txt(y + 2.6, 2.2, [[B("Reading it: "), N("hits = switch-ons of A followed by B within 300 s (6 of 10). Lift = follow-rate ÷ chance (0.63 ÷ 0.20 = 3.5). q = adjusted p-value: shuffling event times by ±150 s seldom reproduces the alignment; about 1.7% of findings at this level are expected to be false. The learner reports any repeatable alignment, so it also reports what the script’s fixed rests created.")],
                   [B("Check on a synthetic benchmark (24 h × 5 runs, delay planted at 120 ± 15 s): "), N("recovered 5/5, mean 117 s (3 s error).")]], 17)
y = y + 4.75
txt(y, 0.4, [[B("2  Algorithm 4 against two standard detectors (injected faults)")]], 20)
table([("Method", "Recall", "F1", "Trains?", "Names cause?"), ("Fault checks (ours)", "0.70", "0.35", "No", "Yes"), ("Linear predictor", "0.69", "0.38", "Yes", "No"), ("Isolation Forest", "0.67", "0.27", "Yes", "No")], [3.1, 1.4, 1.3, 1.5, 2.1], y + 0.45, 16)
txt(y + 1.95, 0.9, [[B("Reading it: "), N("recall = share of injected faults caught; all three catch about 7 in 10 at the same false-alarm rate, so accuracy is a tie. Only ours states a cause and needs no training.")]], 17)
y = y + 2.8
txt(y, 0.4, [[B("3  Algorithm 3 on a real household (AMPds2: train on year 1, test on year 2)")]], 20)
pic("fig6_habits.png", XR + 1.3, y + 0.4, 6.6)
txt(y + 2.85, 1.5, [[B("Result: "), N("held-out log-likelihood per 5-min sample: hour-blind −2.27, fixed day/night −2.22, kernel −2.03 (kernel − fixed: +0.19, interval 0.18 to 0.20).")],
                    [B("Reading it: "), N("log-likelihood = average ln P of what actually happened at that hour; +0.19 means e^0.19 ≈ 1.2× more probability on average. Each device has its own habit (TV peaks at 22:00, fridge is flat), so the same power class needs its own profile.")]], 16)

# ---- Conclusions (rows 3-4 merged at right)
c = T.cell(3, 1)
add(c, [B("• "), N("The relation learner gives each pattern a delay, a strength (lift) and a false-discovery-adjusted p-value. It cannot tell designed structure from structure the protocol created.")], 22, after=3)
add(c, [B("• "), N("Hour-aware surprise, learned from one year of a real household, predicted the next year better than ignoring the hour or using a fixed day/night split.")], 22, after=3)
add(c, [B("• "), N("Fault checks equal standard detectors in accuracy and add a cause label without training.")], 22, after=3)
add(c, [B("Limits. "), N("Validated on one board and one public household. Usage habits differ per device (a charger runs overnight, a light does not), so each device needs its own profile.")], 22, after=3)
add(c, [B("Next. "), N("Repeat on an Indian household (iAWE) and across homes; weeks-long deployment.")], 22, after=3)

# ---- References
c = T.cell(5, 1)
for ref in ("Liu, Ting, Zhou, “Isolation Forest,” IEEE ICDM, 2008.",
            "Benjamini, Hochberg, “Controlling the false discovery rate,” J. R. Stat. Soc. B, 57(1), 1995.",
            "Makonin et al., “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014 (AMPds2),” Sci. Data, 2016.",
            "Batra et al., “Indian data for ambient water and electricity sensing (iAWE),” BuildSys, 2013.",
            "Wilson, “Probable inference, the law of succession, and statistical inference,” JASA, 22, 1927."):
    add(c, [N(ref)], 20, after=4)
prs.save(out); print("saved", out)
