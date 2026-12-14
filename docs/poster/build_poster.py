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
from pptx.enum.text import MSO_ANCHOR
for r_ in T.rows:                                # drop the template's hidden empty paragraphs; anchor text at the top
    for c_ in r_.cells:
        for p_ in list(c_.text_frame.paragraphs)[1:]: p_._p.getparent().remove(p_._p)
        c_.vertical_anchor = MSO_ANCHOR.TOP
for _i, _d in ((2, 2.4), (3, -2.8), (4, 2.2), (5, 1.5)): T.rows[_i].height = Emu(T.rows[_i].height + Inches(_d))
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
add(c, [B("The problem. "), N("A smart home streams power readings from many devices, and the task is to detect anomalies in them. An anomaly is a reading or a pattern of activity that departs from what is normal for a device at that hour, given what its neighbours are doing. Context decides the outcome: 1.5 kW is normal for a kettle at 7 am and a hazard for a stove ring at 3 am. Safety follows from detection, but detection is the task.")], 18, after=8)
add(c, [B("Why the cause matters. "), N("A reading can be anomalous because the household changed what it does or because the measurement is wrong, and the measurement can be wrong at the meter or on the way to the cloud. A single meter cannot separate these, so a detector should also say which one applies.")], 18, after=8)
add(c, [B("Why a shared circuit matters. "), N("In a house, the distribution board (the fuse box) holds one circuit breaker per circuit. That breaker is the only switch that cuts power to every socket on the circuit, and it cannot single one out. All sockets share one voltage, so a heavy load on one socket lowers the voltage on its neighbours. Where a device sits therefore changes what the other devices read.")], 18, after=8)
add(c, [B("Our approach: patterns first, then detection. "), N("We first learn two kinds of pattern as a graph, namely that one device tends to switch a fixed time after another and that devices on one circuit disturb each other’s voltage. We then score every reading against its context, which consists of the device’s own history, its neighbours along graph edges and the hour of day, and apply physical rules to name the cause.")], 18, after=8)

# ---- Data acquisition: measurement board photo + data sources
c = T.cell(2, 0)
add(c, [N("Three PZEM-004T meters, one per socket, record voltage, current and power about every 20 s. An ESP32 microcontroller uploads each reading to a cloud channel. Timed sessions switch a charger, a speaker and a mixer on and off, and every action is logged with its time.")], 18, after=2)
da_y = Y[2] + 1.55
pic("fig_testbed.png", XL, da_y, 2.5)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.05), Inches(3.0), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Measurement board with three sockets on one C16 breaker.", False, True)], 12)
gt = s.shapes.add_table(5, 3, Inches(XL + 3.2), Inches(da_y + 0.05), Inches(6.2), Inches(3.6)).table
rows_ = [("Source", "Content", "Used for"),
         ("Board data (real)", "3 sockets on 1 circuit, voltage, current, power, frequency and energy per socket, 78 logged switching actions", "event extraction, pattern learning, voltage coupling"),
         ("AMPds2 (real, public)", "1 house, 21 meters, 1-min readings, 2 years", "pattern learning, hour-of-day model"),
         ("Generated home (synthetic)", "8 devices on 2 circuits, 26 days at 1-min, 60 anomalies of 5 types added to the last 7 days", "graph transformer, pattern rule"),
         ("Fault set", "8 fault types, 20 random placements each, added to the board data", "physical rules, Isolation Forest")]
for ri, row in enumerate(rows_):
    gt.rows[ri].height = Inches(0.38 if ri == 0 else 0.68)
    for ci, v in enumerate(row):
        cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.03)
        runs(cell.text_frame.paragraphs[0], [(v, ri == 0 or ci == 0, False)], 13)
for ci, w_ in enumerate([1.5, 2.8, 1.9]): gt.columns[ci].width = Inches(w_)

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
MX, MY = XL - 0.1, Y[4] + 0.7; CWm = 4.6; MS = 12
def flow(x, y, items):
    for it in items:
        kind = it[0]
        if kind == "t": y = tbox(x, y, CWm, [it[1]], MS, after=3) + 0.02
        elif kind == "e": y = eqpic(it[1], x, y, CWm, it[2] if len(it) > 2 else 0.84) + 0.07
        elif kind == "box": y = tbox(x, y, CWm, it[1], MS, after=2, fill=(0xEE, 0xF3, 0xFA)) + 0.08
    return y
left = [
 ("t", [B("Event extraction. "), N("A switching event is a lasting step in power, so at each sample i the detector compares the mean of the next three power samples P with the mean of the previous three. A step is declared when the difference D exceeds both three standard deviations of D and a 2 W floor, and windows that span a gap longer than 60 s are skipped.")]),
 ("e", "e1"),
 ("t", [N("A short pulse such as a mixer burst is paired into one ON and one OFF event when the real power change ΔP and the apparent power change ΔS have the same sign and a ratio between 0.15 and 1.05.")]),
 ("t", [B("Pattern learning. "), N("A pattern is an ordered pair of event types, for example charger on then mixer on. For a delay band from d to d + w seconds, the learner counts the A events that have a B event inside the band.")]),
 ("e", "e3"),
 ("t", [N("It scans d from 15 s to 300 s and keeps the band with the largest standardised count. Here μ₀ and σ₀ are the mean and standard deviation of the count after every B time is shifted by a random amount drawn uniformly from ±150 s, which keeps the rate and burstiness of B but removes its alignment with A.")]),
 ("e", "e4"),
 ("t", [N("The best band is chosen after looking at the data, so the band search is repeated inside each of N = 2000 shuffles, and the statistic of the m th shuffle enters the p value below. Benjamini and Hochberg correction over all pairs turns p into q. An edge is kept when q < 0.05, lift ≥ 1.5 and at least 4 hits.")]),
 ("e", "e5"),
 ("t", [B("Cause rules. "), N("All sockets share one supply, so a load on one socket lowers the voltage of the others as given below. A power above 1.05 V I marks a meter fault, as does a voltage frozen for 6 samples or 2 V away from the median of the three meters, and a value outside the physical range marks a data path fault.")]),
 ("e", "e10"),
]
right = [
 ("box", [[B("Algorithm 1. Pattern graph and scoring")],
          [N("1.  Extract ON and OFF events from every power stream.")],
          [N("2.  For every ordered pair (A, B), compute the count n over all delay bands and the statistic T.")],
          [N("3.  Repeat step 2 on N = 2000 copies in which B is jittered, and compute p.")],
          [N("4.  Apply Benjamini and Hochberg, and keep edges with q < 0.05, lift ≥ 1.5 and 4 hits.")],
          [N("5.  Add space edges between devices on one breaker, and train the hour model and the graph transformer on clean days.")],
          [N("6.  Score every reading, alarm above the threshold, then apply the physical rules.")],
          [I("New here: the shuffle repeats the band search, and the learned edges set the attention mask and the missing follower rule.")]]),
 ("t", [B("Hour model. "), N("Counts of each device state c are collected in 48 half hour bins b, smoothed with a circular Gaussian kernel of width 0.5 h and an additive constant α = 0.5, where δ is the circular distance on the 24 h clock and C is the set of states.")]),
 ("e", "e6", 0.86),
 ("t", [B("Missing follower rule. "), N("For a learned edge with follow probability p, an alarm is raised after k ≥ 2 consecutive absences of the follower.")]),
 ("e", "e7"),
 ("t", [B("Graph transformer. "), N("Each token is one device at one time step carrying power, voltage and current, a device embedding, a position embedding and the hour as sine and cosine. Temporal attention runs inside each device over 10 steps. Spatial attention runs across devices through a mask M that admits only devices on one breaker and the learned time edges. The model has width 48, 4 heads and 2 layers.")]),
 ("e", "e8"),
 ("t", [N("Training hides all channels, or one channel, of some devices at the last step and predicts a Gaussian mean μ and variance σ². The anomaly score is the negative log likelihood, normalised per device and per masking pass on clean validation data, and the highest scoring device is the suspect.")]),
 ("e", "e9"),
]
yl = flow(MX, MY, left); yr = flow(MX + 4.8, MY, right)
print("methodology bottoms", round(yl, 2), round(yr, 2), "limit", round(Y[4] + (Emu(T.rows[4].height).inches + Emu(T.rows[5].height).inches), 2))

# ======================= Results =======================
RW = 9.4; ry = Y[0] + 0.62
y = head(XR, ry, "1  Patterns on the measurement board")
im = Image.open(os.path.join(HERE, "fig7_graph.png")); fw = 4.5; fh = fw * im.size[1] / im.size[0]
s.shapes.add_picture(os.path.join(HERE, "fig7_graph.png"), Inches(XR + (RW - fw) / 2), Inches(y), width=Inches(fw)); y += fh + 0.08
y = table([("A, then B", "B followed A", "median delay", "lift", "q"),
           ("charger on, mixer on", "6 of 10", "36.5 s", "3.5", "0.017"),
           ("mixer on, charger off", "6 of 18", "97 s", "4.2", "0.006"),
           ("mixer off, charger on", "6 of 17", "148 s", "2.7", "0.006"),
           ("mixer on, speaker off", "5 of 18", "58 s", "2.8", "0.012")], [3.4, 1.7, 1.7, 1.3, 1.3], XR, y, 12, 0.29) + 0.1
y = tbox(XR, y, RW, [[N("B followed A counts the A events that had a B event within 300 s, lift is that rate divided by the rate after shuffling, and q is the p value adjusted over all pairs. A lift of 3.5 means the mixer starts 3.5 times as often after the charger as chance alone gives. The script switched the mixer on 20 to 54 s after the charger and the recovered median of 36.5 s lies inside that range, so the learner finds a real dependency without being told where to look. The other rows mirror the fixed waits of the script, 20 to 30 s and 90 s. The voltage rise of 0.8 V and 1.0 V on the neighbouring sockets when the mixer switches off agrees with a shared supply, because removing a load raises the voltage of every socket on the circuit.")]], 12.5, after=0) + 0.16

y = head(XR, y, "2  Patterns in a real household")
y = table([("A, then B", "A events", "B followed A", "lift year 1", "lift year 2", "q year 2"),
           ("TVE on, B2E on", "614", "29", "13.06", "9.78", "0.0087"),
           ("TVE on, FGE on", "614", "73", "8.77", "10.78", "0.0087"),
                      ("B2E off, FGE on", "2025", "285", "10.41", "10.75", "0.0087"),
           ("TVE off, OFE on", "614", "18", "18.65", "16.00", "0.0087")], [2.3, 1.2, 1.4, 1.5, 1.5, 1.5], XR, y, 12, 0.29) + 0.1
y = tbox(XR, y, RW, [[N("AMPds2 is a public record of one house in British Columbia with 21 meters read every minute for two years. We reduced it to ON and OFF states in 5 minute slots, left out the whole house meter because it contains every other device, and obtained 128,128 events from 16 devices. Year 1 gave 441 patterns and 348 (79%) appeared again when the learner was run separately on year 2, so most learned structure is a stable property of the household and not chance. A lift of 13 means the south bedroom circuit followed the TV 13 times as often as chance, after 29 of 614 TV switch ons. The strongest patterns sit at the shortest delay the 5 minute slots resolve, so they describe devices that switch almost together and not long chains of habit. TVE is the TV circuit, B2E the south bedroom, FGE the fridge and OFE the home office.")]], 12.5, after=0) + 0.16

y = head(XR, y, "3  Hour of day in the same household")
im = Image.open(os.path.join(HERE, "fig6_habits.png")); fw = 5.2; fh = fw * im.size[1] / im.size[0]
s.shapes.add_picture(os.path.join(HERE, "fig6_habits.png"), Inches(XR), Inches(y), width=Inches(fw))
yt = table([("Hour model", "log likelihood"), ("ignores the hour", "−2.265"), ("fixed day and night", "−2.223"), ("smooth hour kernel", "−2.035")], [2.3, 1.4], XR + 5.4, y + 0.1, 12.5, 0.34)
y = max(y + fh, yt) + 0.08
y = tbox(XR, y, RW, [[N("Each curve is the share of time a device is ON at each hour of year 1. The TV is ON 70% of the time at 22:00 and almost never before 08:00, so the hour is informative for it, while the fridge cycles at about 35% at every hour, so the hour tells almost nothing. The table scores predictors of the joint state of the four devices on year 2 after learning on year 1, and a higher log likelihood is better. A value of −2.035 means the true state received on average exp(−2.035) = 13% probability, against 11% for the fixed split and 10% without the hour. The kernel gains 0.19 per slot over the fixed split because habits change gradually through the evening, where a hard boundary cuts them.")]], 12.5, after=0) + 0.16

y = head(XR, y, "4  Detection")
ya = tbox(XR, y, 4.5, [[B("Generated home, 60 anomalies in 7 days")]], 13, after=0)
yb = tbox(XR + 4.8, y, 4.6, [[B("Measurement board, 8 fault types")]], 13, after=0)
y = ya + 0.02
ta = table([("Method", "flagged of 60", "false alarms per day"), ("Graph transformer", "19", "2"), ("Per device z score", "12", "2"), ("Pattern rule", "5", "0.7"), ("Transformer and rule", "24", "2.7")], [1.9, 1.2, 1.4], XR, y, 12, 0.29, hh=0.5)
tb_ = table([("Method", "faults caught", "F1"), ("Physical rules", "70%", "0.35"), ("Linear predictor", "69%", "0.38"), ("Isolation Forest", "67%", "0.27")], [2.0, 1.4, 1.2], XR + 4.8, y, 12, 0.29, hh=0.5)
y = max(ta, tb_) + 0.1
y = tbox(XR, y, RW, [[N("The generated home has 60 added anomalies, 12 of each of five types. At 2 false alarms per day the transformer flagged 19 and named the right device every time, whereas the z score, which sees each device alone, flagged 12 and named it 6 times. The gain comes from wrong hour use (8 of 12 against 0) and data spikes (11 of 12 against 6), whose readings would be plausible at another time. Frozen voltage and drift change a reading too little for the transformer to see. A missing follower gives no unusual reading, only an absence, so only the pattern rule sees it (5 of 12), and together the methods flag 24 of 60. On the board the three methods catch 67 to 70% of faults, so the rate does not separate them, and only the physical rules also state the cause. The F1 of 0.27 to 0.38 reflects about 22 false alarms per hour, mostly from the mixer switching on its own.")]], 12.5, after=0)
print("results bottom", round(y, 2), "limit", round(Y[3], 2))

# ======================= Conclusions =======================
c = T.cell(3, 1)
for k_, txt_ in enumerate((
 "The experiments show that dependencies between devices can be recovered from power readings alone. The learner found the order we built into the board sessions without being told it, and in a real household most of the patterns learned in one year held in the next, which supports treating them as stable properties of a home that can serve as context for detection.",
 "Time of day is informative in a way that differs from device to device, so a model that smooths across neighbouring hours predicts a household better than a fixed day and night split. This supports scoring every reading against its hour and not against one global threshold.",
 "No single detector covers every anomaly type. The context model finds readings that are plausible at another time, the pattern rule finds missing followers that produce no unusual reading, and the physical rules identify meter faults and state their cause, so the three are complementary and together flag more than any one alone.",
 "Devices on one circuit are coupled through the shared supply, as the voltage rise on the neighbouring sockets when a load stopped shows, so the position of a device on the circuit is a legitimate part of its context.")):
    add(c, [B("• "), N(txt_)], 17.5, after=8)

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
    add(c, [N("[%d] %s" % (k, ref))], 16, after=5)
prs.save(out); print("saved", out)
