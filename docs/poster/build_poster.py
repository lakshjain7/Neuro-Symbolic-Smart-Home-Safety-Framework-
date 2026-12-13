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
add(c, [B("Problem. "), N("An odd reading on one power strip can mean three different things: the household did something, a meter is wrong, or the data path corrupted it. We want to flag it and say which cause fits, or say “undetermined”.")], 25)
add(c, [B("Approach. "), N("Physics and statistical detectors, a relation graph learned from switch events, and a time-of-day context model (surprise = −ln P(state | hour)).")], 25)
add(c, [B("Result. "), N("On a labelled 2-hour session (3 PZEM-004T meters, 78 logged actions), 81% of actions were recovered (95% interval 71–88%); a charger→mixer relation was recovered from signals alone (delay 36.5 s, q = 0.004). At equal false-alarm rate the rule-based detector bank matches a linear predictor and Isolation Forest in recall (0.70, 0.69, 0.67) but names the likely cause and needs no training. Graph and time-context results are simulation studies and are labelled as such.")], 25)

# ---- Introduction
c = T.cell(1, 0)
add(c, [B("Why a power strip is hard. "), N("One breaker, no per-plug switch: all three plugs share one supply, so a load on plug 3 also moves the voltage seen on plugs 1 and 2. A threshold on one meter cannot tell a new load from a faulty meter.")], 25)
add(c, [B("Neuro-symbolic idea. "), N("Symbolic part: physics rules that must hold (P ≤ V·I, same supply voltage on all meters). Learned part: which plug tends to switch after which, and what combinations are normal at each hour.")], 25)
add(c, [B("What is new here. "), N("(1) Event extraction that keeps short motor bursts real. (2) Relations tested against jittered nulls with multiple-testing control. (3) Hour-aware surprise with neighbouring hours sharing counts. (4) Every result tagged by data source.")], 25)

# ---- Data acquisition  (rows 2-3 merged at left)
c = T.cell(2, 0)
add(c, [N("3 PZEM-004T → ESP32 → ThingSpeak, one reading per ~20 s (V, I, P, S, pf, f, energy). One 3-socket board on one C16 breaker. Guided session, 12 Dec 2026, 13:10–15:20 IST: 78 timestamped switch actions on charger, speaker and mixer.")], 21)
da_y = Y[2] + 1.75
pic("fig2_mixer_trace.png", XL, da_y, 8.9)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.15), Inches(9.4), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [(  "Fig. 1 [real] Mixer power with logged ON/OFF. Log and data align to 5–15 s.", False, True)], 18)

# ---- Methodology (rows 4-5 merged at left)
c = T.cell(4, 0)
add(c, [N("")], 6, after=0)
me_y = Y[4] + 0.65
pic("fig1_pipeline.png", XL, me_y, PIC_W)
y = me_y + 2.55
box = s.shapes.add_textbox(Inches(XL), Inches(y), Inches(9.4), Inches(3.3)); tfm = box.text_frame; tfm.word_wrap = True
first = True
for parts in (
    [B("Detectors: "), N("range, Hampel outlier with V/I/P agreement, stuck voltage, P ≤ V·I, cross-meter voltage vote.")],
    [B("Events: "), N("steps and 3-sample window-mean shifts; a short up-and-back pulse counts as a real on/off pair if ΔP and ΔS agree.")],
    [B("Relations: "), N("“A then B after ≈ d s” vs. a null that moves B by ±150 s; Benjamini–Hochberg q-values.")],
    [B("Context: "), N("S = −ln P(c | h),  P(c | h) = (Σ_b K(h,b) N[b,c] + α) / (Σ_b K(h,b) N[b] + α|C|).  K: circular Gaussian over hour, so neighbouring hours share counts; α: Laplace smoothing.")],
):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); first = False
    par.space_after = Pt(4); runs(par, parts, 20)

# ---- Results (rows 0-2 merged at right)
c = T.cell(0, 1)
add(c, [N("")], 4, after=0)
ry = Y[0] + 0.7
pic("fig3_event_detection.png", XR, ry, 8.6)
box = s.shapes.add_textbox(Inches(XR), Inches(ry + 3.2), Inches(9.4), Inches(2.6)); tfm = box.text_frame; tfm.word_wrap = True
first = True
for parts, sz in (
    ([I("Fig. 2 [real, with log] Logged actions found, 95% Wilson interval.")], 18),
    ([B("Relations [real]. "), N("Charger→mixer recovered from signals alone: 6/6 overlap trials, delay 36.5 s, p ≤ 0.0005, q = 0.004. Speaker→mixer not recovered from signals (speaker step 2.7 W vs noise 1.2 W); with the log p = 0.042.")], 21),
    ([B("Burst aliasing [real]. "), N("Mixer ran in short bursts (duty 0.52). P(no high sample in a 3-sample run) = (1−0.52)³ = 0.11; observed 2/19 = 0.105. “Energy rose, power read zero” is this effect, not a fault.")], 21),
):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); first = False
    par.space_after = Pt(4); runs(par, parts, sz)

# baseline table
ty = ry + 6.05
rows = [("Method", "Recall", "F1", "Trains?", "Names cause?"), ("Detector bank", "0.70", "0.35", "No", "Yes"), ("Linear predictor", "0.69", "0.38", "Yes", "No"), ("Isolation Forest", "0.67", "0.27", "Yes", "No")]
gt = s.shapes.add_table(4, 5, Inches(XR), Inches(ty), Inches(9.4), Inches(1.6)).table
for ri, row in enumerate(rows):
    for ci, v in enumerate(row):
        cell = gt.cell(ri, ci); cell.text_frame.text = ""; runs(cell.text_frame.paragraphs[0], [(v, ri == 0, False)], 19)
        cell.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER if ci else PP_ALIGN.LEFT
gt.columns[0].width = Inches(2.6)
for ci in range(1, 5): gt.columns[ci].width = Inches(1.7)
box = s.shapes.add_textbox(Inches(XR), Inches(ty + 2.3), Inches(9.4), Inches(0.9)); box.text_frame.word_wrap = True
runs(box.text_frame.paragraphs[0], [("Table 1 [injected faults on real recording] Same clean-data alarm rate (≈ 22/h). Equal recall: no accuracy claim. Isolation Forest cannot score a value beyond its training range above the training maximum.", False, True)], 18)

# context figure
cy = ty + 3.35
pic("fig4_context.png", XR, cy, 9.0)
box = s.shapes.add_textbox(Inches(XR), Inches(cy + 3.5), Inches(9.4), Inches(1.6)); box.text_frame.word_wrap = True
runs(box.text_frame.paragraphs[0], [("Fig. 3 [simulated household] Light + fan is routine at 14:00 (47% of samples) and rare at 03:00 (1.2%): surprise 0.74 vs 4.54 nats. Detection AUC: ignoring the hour 0.52–0.56; hour-aware 0.95–0.98. Learned graph: broken-relation recall 1.0 at 0.02 false alarms/h (unfiltered dense graph: 5.9/h).", False, True)], 18)

# ---- Conclusions (rows 3-4 merged at right)
c = T.cell(3, 1)
add(c, [B("• "), N("Recovered 81% of 78 real switch actions (71–88%) and one real relation from signals alone.")], 23, after=3)
add(c, [B("• "), N("Detector accuracy equals two standard baselines; the advantage is cause labelling without training.")], 23, after=3)
add(c, [B("• "), N("Hour-aware surprise and a learned graph work in simulation; "), B("not yet validated on a real multi-day home.")], 23, after=3)
add(c, [B("Limits. "), N("One board, 2 h labelled; speaker near the noise floor; a device class gives the power signature, not its usage habit (a charger runs overnight, a light does not).")], 23, after=3)
add(c, [B("Next. "), N("Validate hour-aware surprise on public multi-day data (iAWE, AMPds2); weeks-long deployment.")], 23, after=3)

# ---- References
c = T.cell(5, 1)
for ref in ("Liu, Ting, Zhou, “Isolation Forest,” IEEE ICDM, 2008.",
            "Benjamini, Hochberg, “Controlling the false discovery rate,” J. R. Stat. Soc. B, 57(1), 1995.",
            "Makonin et al., “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014 (AMPds2),” Sci. Data, 2016.",
            "Batra et al., “Indian data for ambient water and electricity sensing (iAWE),” BuildSys, 2013.",
            "Wilson, “Probable inference, the law of succession, and statistical inference,” JASA, 22, 1927."):
    add(c, [N(ref)], 20, after=4)
prs.save(out); print("saved", out)
