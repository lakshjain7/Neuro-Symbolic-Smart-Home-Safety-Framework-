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

import re
def san(t_):
    """no hyphens or dashes in poster text (true minus signs U+2212 stay)"""
    t_ = t_.replace("PZEM-004T", "PZEM 004T").replace("Benjamini–Hochberg", "Benjamini and Hochberg")
    t_ = re.sub(r"(?<=\d)–(?=\d)", " to ", t_); t_ = t_.replace("–", " ").replace("—", " ")
    return re.sub(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])", " ", t_)
def runs(par, parts, size, color=None):
    for txt, bold, ital in parts:
        r = par.add_run(); r.text = san(txt); r.font.size = Pt(size); r.font.bold = bold; r.font.italic = ital; r.font.name = FONT
        if color: r.font.color.rgb = RGBColor(*color)

def add(cell, parts, size=24, align=PP_ALIGN.JUSTIFY, after=4, color=None):
    tf = cell.text_frame; par = tf.add_paragraph(); par.alignment = align; par.space_before = Pt(0); par.space_after = Pt(after); par.line_spacing = 1.0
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
settext(paras[1], "Laksh Jain, A. Sirisha, Aryaman Gajrani and Gaurav Kesari", 24)
settext(paras[2], "Department of Information Technology, Chaitanya Bharathi Institute of Technology", 20)
for p_ in paras[3:]: p_._p.getparent().remove(p_._p)
for p_ in paras[:3]: p_.alignment = PP_ALIGN.CENTER
_t12 = tables["Table 12"]; _t13 = tables["Table 13"]                    # centre the title block over the poster body
_t12.left = Emu(int(_t13.left + _t13.width / 2 - _t12.width / 2 + Inches(0.5)))

T = tables["Table 13"].table
for _r in T.rows:
    for _c in _r.cells:
        for _p in _c.text_frame.paragraphs:
            for _x in _p.runs: _x.text = _x.text.replace(" *", "").replace("*", "").replace("Conclusions", "Conclusion")
from pptx.enum.text import MSO_ANCHOR
for r_ in T.rows:                                # drop the template's hidden empty paragraphs; anchor text at the top
    for c_ in r_.cells:
        for p_ in list(c_.text_frame.paragraphs)[1:]: p_._p.getparent().remove(p_._p)
        c_.vertical_anchor = MSO_ANCHOR.TOP
for _i, _d in ((2, 3.3), (3, -3.7), (4, 2.2), (5, 1.5)): T.rows[_i].height = Emu(T.rows[_i].height + Inches(_d))
L = Emu(tables["Table 13"].left).inches; TOP = Emu(tables["Table 13"].top).inches
CW = 10.1; PIC_W = 9.4
def pic(name, x_in, y_in, w=PIC_W): return s.shapes.add_picture(os.path.join(HERE, name), Inches(x_in), Inches(y_in), width=Inches(w))
XL, XR = L + 0.35, L + CW + 0.35
Y = [TOP]; 
for r in T.rows: Y.append(Y[-1] + Emu(r.height).inches)

# ---- Abstract (one paragraph, no findings)
c = T.cell(0, 0)
add(c, [N("Anomaly detection in smart homes means recognising when a device behaves differently from what is normal for that device, at that hour, given what the other devices are doing. A threshold on a single meter cannot do this, because a reading that is ordinary at one time is anomalous at another. We propose a neuro-symbolic approach in which patterns of how devices switch in time and share one supply in space are learned as a graph. A time-of-day model and a graph transformer then score each reading against that context, and physical rules assign the likely cause. The system raises an alarm, states whether the cause is a change in use, a faulty meter or corrupted data, and points to the device involved. It is built on a three-socket measurement board and evaluated on a public two-year household dataset and on a larger generated home.")], 26, after=4)

# ---- Introduction
c = T.cell(1, 0)
add(c, [B("The problem. "), N("A smart home streams power readings from many devices, and the task is to detect anomalies in them. An anomaly is a reading or a pattern of activity that departs from what is normal for a device at that hour, given what its neighbours are doing. Context decides the outcome: 1.5 kW is normal for a kettle at 7 am and a hazard for a stove ring at 3 am.")], 18, after=8)
add(c, [B("Aim. "), N("To detect anomalous behaviour of a home appliance from power readings, to name the device involved and to state whether the cause is a change in use, a faulty meter or a data path fault, using context that is learned from the home itself.")], 18, after=8)
add(c, [B("Why the cause matters. "), N("A reading can be anomalous because the household changed what it does or because the measurement is wrong, and the measurement can be wrong at the meter or on the way to the cloud. A single meter cannot separate these, so a detector should also say which one applies.")], 18, after=8)
add(c, [B("Why a shared circuit matters. "), N("In a house, the distribution board (the fuse box) holds one circuit breaker per circuit. That breaker is the only switch that cuts power to every socket on the circuit, and it cannot single one out. All sockets share one voltage, so a heavy load on one socket lowers the voltage on its neighbours. Where a device sits therefore changes what the other devices read.")], 18, after=8)
add(c, [B("Our approach: patterns first, then detection. "), N("We first learn two kinds of pattern as a graph, namely that one device tends to switch a fixed time after another and that devices on one circuit disturb each other’s voltage. We then score every reading against its context, which consists of the device’s own history, its neighbours along graph edges and the hour of day, and apply physical rules to name the cause.")], 18, after=8)

# ---- Data acquisition: measurement board photo + data sources
c = T.cell(2, 0)
add(c, [N("Three PZEM-004T meters, one per socket, record voltage, current and power about every 20 s. An ESP32 microcontroller uploads each reading to a cloud channel. Timed sessions switch a charger, a speaker and a mixer on and off, and every action is logged with its time.")], 18, after=2)
da_y = Y[2] + 1.55
pic("fig_testbed.png", XL, da_y, 2.5)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.05), Inches(3.0), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Measurement board with three sockets on one C16 breaker.", False, True)], 14)
gt = s.shapes.add_table(5, 2, Inches(XL + 3.2), Inches(da_y + 0.05), Inches(6.2), Inches(3.0)).table
rows_ = [("Source", "Content"),
         ("Board data (real)", "3 sockets on 1 circuit, 78 logged switching actions"),
         ("AMPds2 (real, public)", "1 house, 16 circuits, 2 years"),
         ("Generated home (synthetic)", "8 devices, 26 days, 60 anomalies of 5 types"),
         ("Fault set", "8 fault types, 20 placements each")]
for ri, row in enumerate(rows_):
    gt.rows[ri].height = Inches(0.4 if ri == 0 else 0.62)
    for ci, v in enumerate(row):
        cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.03)
        runs(cell.text_frame.paragraphs[0], [(v, ri == 0 or ci == 0, False)], 15)
for ci, w_ in enumerate([2.4, 3.8]): gt.columns[ci].width = Inches(w_)

# ======================= layout helpers (text height is estimated from font metrics) =======================
from PIL import Image, ImageFont
_F = {}
def _font(sz, bold=False):
    k = (sz, bold)
    if k not in _F: _F[k] = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-%s.ttf" % ("Bold" if bold else "Regular"), int(sz * 10))
    return _F[k]
def est(parts, sz, width_in):
    wpt = (width_in - 0.1) * 72 * 10; lines, cur = 1, 0.0; sp = _font(sz).getlength(" ")
    for t_, b_, i_ in parts:
        for w in san(t_).split(" "):
            if not w: continue
            wl = _font(sz, b_).getlength(w) * 1.03
            if cur and cur + sp + wl > wpt: lines += 1; cur = wl
            else: cur += (sp if cur else 0) + wl
    return lines * sz * 1.17 / 72
def tbox(x, y, w, blocks, sz, after=5, fill=None, just=True):
    """blocks: list of parts lists. Returns bottom y."""
    h = sum(est(b, sz, w) + after / 72 for b in blocks) + 0.05
    bx = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); f_ = bx.text_frame; f_.word_wrap = True
    f_.margin_left = f_.margin_right = Inches(0.05); f_.margin_top = f_.margin_bottom = Inches(0.02)
    if fill: bx.fill.solid(); bx.fill.fore_color.rgb = RGBColor(*fill); bx.line.color.rgb = RGBColor(0x1F, 0x5F, 0xA8)
    for k, parts in enumerate(blocks):
        par = f_.paragraphs[0] if k == 0 else f_.add_paragraph(); par.space_before = Pt(0); par.space_after = Pt(after); par.line_spacing = 1.0
        if just: par.alignment = PP_ALIGN.JUSTIFY
        runs(par, parts, sz)
    return y + h
def head(x, y, text):
    return tbox(x, y, 9.4, [[B(text)]], 20, after=0, just=False) + 0.04
def eqpic(name, x, y, colw, scale=0.9):
    im = Image.open(os.path.join(HERE, "eq", name + ".png")); w, h = im.size[0] / 300 * scale, im.size[1] / 300 * scale
    if w > colw: h *= colw / w; w = colw
    s.shapes.add_picture(os.path.join(HERE, "eq", name + ".png"), Inches(x + (colw - w) / 2), Inches(y), width=Inches(w)); return y + h
def table(rows, widths, x, y, size, rh=0.3, first_left=True, hh=None):
    gt = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(rh * len(rows))).table
    for ri, row in enumerate(rows):
        gt.rows[ri].height = Inches(hh if (ri == 0 and hh) else rh)
        for ci, v in enumerate(row):
            cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.02); cell.margin_left = cell.margin_right = Inches(0.05)
            runs(cell.text_frame.paragraphs[0], [(v, ri == 0, False)], size)
            cell.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT if (ci == 0 and first_left) else PP_ALIGN.CENTER
    for ci, w_ in enumerate(widths): gt.columns[ci].width = Inches(w_)
    return y + (hh if hh else rh) + rh * (len(rows) - 1)

# ======================= Methodology: two columns, each item is text, an equation or a boxed algorithm =======================
MX, MY = XL - 0.1, Y[4] + 0.7; CWm = 4.6; MS = 17.2
def flow(x, y, items):
    for it in items:
        kind = it[0]
        if kind == "t": y = tbox(x, y, CWm, [it[1]], MS, after=3) + 0.02
        elif kind == "e": y = eqpic(it[1], x, y, CWm, it[2] if len(it) > 2 else 1.15) + 0.07
        elif kind == "box": y = tbox(x, y, CWm, it[1], MS, after=2, fill=(0xEE, 0xF3, 0xFA)) + 0.08
    return y
left = [
 ("t", [B("Event extraction. "), N("A step in power is an event when the mean of the next three samples differs from the mean of the previous three by more than three standard deviations and 2 W.")]),
 ("e", "e1"),
 ("t", [B("Pattern learning. "), N("For each ordered pair A, B the learner counts A events followed by B within a delay band and keeps the band of largest standardised count T, where μ₀ and σ₀ come from shifting B by ±150 s.")]),
 ("e", "e4"),
 ("t", [N("2000 shuffles give p, and after Benjamini and Hochberg correction an edge needs q < 0.05, lift ≥ 1.5 and 4 hits.")]),
 ("e", "e5"),
 ("t", [B("Missing follower. "), N("An alarm is raised after k ≥ 2 absences of a follower whose follow probability is p.")]),
 ("e", "e7"),
 ("t", [B("Cause rules. "), N("A load on one socket lowers the voltage of the others, and power above 1.05 V I marks a meter fault.")]),
 ("e", "e10"),
]
right = [
 ("box", [[B("Algorithm 1. Pattern graph and scoring")],
          [N("1.  Extract ON and OFF events.")],
          [N("2.  Find the best delay band for every pair.")],
          [N("3.  Shuffle B 2000 times to get p and q.")],
          [N("4.  Keep edges with q < 0.05 and lift ≥ 1.5.")],
          [N("5.  Add same breaker edges and train.")],
          [N("6.  Score readings, apply physical rules.")]]),
 ("t", [B("Hour model. "), N("Counts of each device state in 48 half hour bins are smoothed by a circular Gaussian kernel of width 0.5 h.")]),
 ("e", "e6", 0.86),
 ("t", [B("Graph transformer. "), N("Tokens are devices at time steps. Temporal attention runs within a device over 10 steps, and spatial attention runs across devices through a mask M of same breaker and learned edges. It has width 48, 4 heads and 2 layers.")]),
 ("e", "e8"),
 ("t", [N("Training hides the last reading of some devices and predicts a Gaussian mean and variance, and the score is the negative log likelihood.")]),
 ("e", "e9"),
]
yl = flow(MX, MY, left); yr = flow(MX + 4.8, MY, right)
print("methodology bottoms", round(yl, 2), round(yr, 2), "limit", round(Y[4] + (Emu(T.rows[4].height).inches + Emu(T.rows[5].height).inches), 2))

# ======================= Results =======================
RW = 9.4; ry = Y[0] + 0.6
BS = 17.2; TS = 16.5
def bullets(y, items, sz=BS):
    return tbox(XR, y, RW, [[N("\u2022  "), B(t_[0]), N(t_[1])] for t_ in items], sz, after=3) + 0.06
y = head(XR, ry, "\u25aa  Patterns on the measurement board")
im = Image.open(os.path.join(HERE, "fig7_graph.png")); fw = 4.5; fh = fw * im.size[1] / im.size[0]
s.shapes.add_picture(os.path.join(HERE, "fig7_graph.png"), Inches(XR + (RW - fw) / 2), Inches(y), width=Inches(fw)); y += fh + 0.05
y = table([("A, then B", "B followed A", "median delay", "lift"),
           ("charger on, mixer on", "6 of 10", "36.5 s", "3.5"),
           ("mixer on, charger off", "6 of 18", "97 s", "4.2")], [3.7, 2.1, 2.2, 1.4], XR, y, TS, 0.36, hh=0.4) + 0.06
y = bullets(y, [
 ("Meaning. ", "B followed A is how often B switched within 300 s of A. Lift divides this by the count after shuffling the B times, so a lift of 3.5 means the mixer follows the charger 3.5 times as often as random timing gives."),
 ("Result. ", "The learner recovered the 20 to 54 s wait of the sessions without being told. The voltage rose by 0.8 V and 1.0 V on the other sockets when the mixer switched off, as expected on a shared supply.")])

y = head(XR, y, "\u25aa  Patterns in a real household (AMPds2)")
y = table([("A, then B", "A events", "B followed A", "lift year 1", "lift year 2"),
           ("TV on, then south bedroom on", "614", "29", "13.06", "9.78"),
           ("TV off, then home office on", "614", "18", "18.65", "16.00")], [3.8, 1.1, 1.6, 1.4, 1.5], XR, y, TS, 0.36, hh=0.4) + 0.06
y = bullets(y, [
 ("Meaning. ", "AMPds2 is a public record of one house with 16 appliance circuits metered for two years. Lift year 1 is measured on the first year and lift year 2 on the second year alone."),
 ("Result. ", "Of 441 patterns found in year 1, 348, which is 79%, were found again in year 2, so most are stable habits and not chance. The 5 minute slots set the shortest delay that can be measured.")])

y = head(XR, y, "\u25aa  Hour of day in the same household")
im = Image.open(os.path.join(HERE, "fig6_habits.png")); fw = 4.4; fh = fw * im.size[1] / im.size[0]
s.shapes.add_picture(os.path.join(HERE, "fig6_habits.png"), Inches(XR), Inches(y), width=Inches(fw))
yt = table([("Model", "score"), ("ignores hour", "\u22122.265"), ("day and night", "\u22122.223"), ("smooth hour", "\u22122.035")], [2.6, 1.9], XR + 4.6, y + 0.1, TS, 0.38)
y = max(y + fh, yt) + 0.06
y = bullets(y, [
 ("Meaning. ", "The TV is ON in 70% of the 22:00 hours and almost never before 08:00, whereas the fridge is ON about 35% of the time at every hour. A model predicts which of the 16 ON and OFF combinations of four devices occurs, and the score is the average log probability of the combination that occurred."),
 ("Result. ", "A score of \u22122.035 means 13% probability on average, against 11% and 10% for the other models and 6% for a guess, so unusual states stand out more.")])

y = head(XR, y, "\u25aa  Detection")
ya = tbox(XR, y, 4.5, [[B("Generated home, 60 anomalies")]], 16.5, after=0)
yb = tbox(XR + 4.8, y, 4.6, [[B("Measurement board")]], 16.5, after=0)
y = ya + 0.02
ta = table([("Method", "found", "false alarms per day"), ("Graph transformer", "19", "2"), ("Per device z score", "12", "2"), ("Pattern rule", "5", "0.7"), ("Both with rule", "24", "2.7")], [2.3, 0.9, 1.3], XR, y, TS, 0.34, hh=0.7)
tb_ = table([("Method", "caught", "F1"), ("Physical rules", "70%", "0.35"), ("Linear predictor", "69%", "0.38"), ("Isolation Forest", "67%", "0.27")], [2.1, 1.2, 1.2], XR + 4.8, y, TS, 0.34, hh=0.7)
y = max(ta, tb_) + 0.06
y = bullets(y, [
 ("Result. ", "We added 12 each of wrong hour use, data spikes, stuck voltage, slow drift and a missing follower. The graph transformer found 19 of 60, whereas a z score that ignores the other devices and the hour found 12. The gain is wrong hour use, 8 of 12 against none, because such readings are normal at another time."),
 ("Board. ", "Only the physical rules also state the cause. F1 balances real alarms against faults found.")])
print("results bottom", round(y, 2), "limit", round(Y[3], 2))

from pptx.enum.shapes import MSO_CONNECTOR
_ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(XR - 0.35), Inches(Y[3]), Inches(L + Emu(tables["Table 13"].width).inches), Inches(Y[3]))
_ln.line.color.rgb = RGBColor(0, 0, 0); _ln.line.width = Pt(1.5)
# ======================= Conclusions =======================
c = T.cell(3, 1)
for k_, txt_ in enumerate((
 "Dependencies between devices can be recovered from power readings alone. The learner found the order built into the board sessions without being told, and 79% of the patterns learned in one year of a real household held in the next.",
 "Time of day informs each device differently, and a model that smooths across neighbouring hours predicts a household better than a fixed day and night split.",
 "No single detector covers every anomaly type, so context scoring, the pattern rule and the physical rules complement each other.",
 "Devices on one circuit are coupled through the shared supply, so a device's position on the circuit is part of its context.")):
    add(c, [B("• "), N(txt_)], 17.2, after=5)

# ======================= References (IEEE style, page ranges written with the word to) =======================
c = T.cell(5, 1)
REFS = (
 "G. W. Hart, “Nonintrusive appliance load monitoring,” Proc. IEEE, vol. 80, no. 12, pp. 1870 to 1891, 1992.",
 "Y. Himeur, K. Ghanem, A. Alsalemi, F. Bensaali and A. Amira, “Artificial intelligence based anomaly detection of energy consumption in buildings: a review, current trends and new perspectives,” Appl. Energy, vol. 287, art. 116601, 2021.",
 "V. Jakkula and D. J. Cook, “Anomaly detection using temporal data mining in a smart home environment,” Methods Inf. Med., vol. 47, no. 1, pp. 70 to 75, 2008.",
 "S. Makonin, B. Ellert, I. V. Bajić and F. Popowich, “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014,” Sci. Data, vol. 3, art. 160037, 2016.",
 "F. T. Liu, K. M. Ting and Z. H. Zhou, “Isolation forest,” in Proc. 8th IEEE Int. Conf. Data Mining, Pisa, Italy, 2008, pp. 413 to 422.",
 "Y. Benjamini and Y. Hochberg, “Controlling the false discovery rate: a practical and powerful approach to multiple testing,” J. R. Stat. Soc. B, vol. 57, no. 1, pp. 289 to 300, 1995.",
 "A. Amarasingham, M. T. Harrison, N. G. Hatsopoulos and S. Geman, “Conditional modeling and the jitter method of spike resampling,” J. Neurophysiol., vol. 107, no. 2, pp. 517 to 531, 2012.",
 "D. A. Nix and A. S. Weigend, “Estimating the mean and variance of the target probability distribution,” in Proc. IEEE Int. Conf. Neural Networks, 1994, vol. 1, pp. 55 to 60.",
 "A. Vaswani et al., “Attention is all you need,” in Proc. Adv. Neural Inf. Process. Syst. 30, 2017, pp. 5998 to 6008.",
 "V. P. Dwivedi and X. Bresson, “A generalization of transformer networks to graphs,” in AAAI Workshop on Deep Learning on Graphs, 2021.")
for k, ref in enumerate(REFS, 1):
    add(c, [N("[%d] %s" % (k, ref))], 16.5, after=4)
# ======================= rescale the 22.84 x 32.68 in template to the required 24 x 36 in =======================
W0, H0 = prs.slide_width, prs.slide_height
prs.slide_width, prs.slide_height = Inches(24), Inches(36)
SX, SY = Inches(24) / W0, Inches(36) / H0
def _fonts(tf):
    for par in tf.paragraphs:
        if par.space_after is not None: par.space_after = Pt(par.space_after.pt * SX)
        for r in par.runs:
            if r.font.size is not None: r.font.size = Pt(round(r.font.size.pt * SX * 4) / 4)
for sh in s.shapes:
    pic_like = sh.shape_type in (13, 6)            # picture or group keeps its aspect ratio
    l, t, w, h = sh.left, sh.top, sh.width, sh.height
    sh.left, sh.top, sh.width = int(l * SX), int(t * SY), int(w * SX)
    sh.height = int(h * (SX if pic_like else SY))
    if sh.has_text_frame: _fonts(sh.text_frame)
    if sh.has_table:
        tb = sh.table
        for c_ in tb.columns: c_.width = int(c_.width * SX)
        for r_ in tb.rows:
            r_.height = int(r_.height * SY)
            for cell in r_.cells:
                _fonts(cell.text_frame)
                cell.margin_left, cell.margin_right = int(cell.margin_left * SX), int(cell.margin_right * SX)
prs.save(out); print("saved", out)
