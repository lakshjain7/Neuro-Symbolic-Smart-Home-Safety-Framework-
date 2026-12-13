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
add(c, [N("Anomaly detection in smart homes means recognising when a device behaves differently from what is normal for that device, at that hour, given what the other devices are doing. A threshold on a single meter cannot do this, because a reading that is ordinary at one time is anomalous at another. We propose a neuro-symbolic approach in which patterns of how devices switch in time and share one supply in space are learned as a graph. A time-of-day model and a graph transformer then score each reading against that context, and physical rules assign the likely cause. The system raises an alarm, states whether the cause is a change in use, a faulty meter or corrupted data, and points to the device involved. It is built on a three-socket measurement board and evaluated on a public two-year household dataset and on a larger generated home.")], 26, after=4)

# ---- Introduction
c = T.cell(1, 0)
add(c, [B("The problem. "), N("A smart home streams power readings from many devices, and the task is to detect anomalies in them. An anomaly is a reading or a pattern of activity that departs from what is normal for a device at that hour, given what its neighbours are doing. Context decides the outcome: 1.5 kW is normal for a kettle at 7 am and a hazard for a stove ring at 3 am. Safety follows from detection, but detection is the task.")], 20, after=4)
add(c, [B("Why the cause matters. "), N("A reading can be anomalous because the household changed what it does or because the measurement is wrong, and the measurement can be wrong at the meter or on the way to the cloud. A single meter cannot separate these, so a detector should also say which one applies.")], 20, after=4)
add(c, [B("Why a shared circuit matters. "), N("In a house, the distribution board (the fuse box) holds one circuit breaker per circuit. That breaker is the only switch that cuts power to every socket on the circuit, and it cannot single one out. All sockets share one voltage, so a heavy load on one socket lowers the voltage on its neighbours. Where a device sits therefore changes what the other devices read.")], 20, after=4)
add(c, [B("Our approach: patterns first, then detection. "), N("We first learn two kinds of pattern as a graph, namely that one device tends to switch a fixed time after another and that devices on one circuit disturb each other’s voltage. We then score every reading against its context, which consists of the device’s own history, its neighbours along graph edges and the hour of day, and apply physical rules to name the cause.")], 20, after=4)

# ---- Data acquisition: measurement board photo + data sources
c = T.cell(2, 0)
add(c, [N("Three PZEM-004T meters, one per socket, record voltage, current and power about every 20 s. An ESP32 microcontroller uploads each reading to a cloud channel. Timed sessions switch a charger, a speaker and a mixer on and off, and every action is logged with its time.")], 18, after=2)
da_y = Y[2] + 1.55
pic("fig_testbed.png", XL, da_y, 2.8)
cap = s.shapes.add_textbox(Inches(XL), Inches(da_y + 3.4), Inches(3.0), Inches(0.5)); cap.text_frame.word_wrap = True
runs(cap.text_frame.paragraphs[0], [("Fig. 1 Measurement board with three sockets on one C16 breaker.", False, True)], 12)
gt = s.shapes.add_table(5, 3, Inches(XL + 3.2), Inches(da_y + 0.05), Inches(6.2), Inches(3.6)).table
rows_ = [("Source", "Content", "Used for"),
         ("Board data (real)", "3 sockets on 1 circuit, voltage, current, power, frequency and energy per socket, 78 logged switching actions", "event extraction, pattern learning, voltage coupling"),
         ("AMPds2 (real, public)", "1 house, 21 meters, 1-min readings, 2 years", "pattern learning, hour-of-day model"),
         ("Generated home (synthetic)", "8 devices on 2 circuits, 26 days at 1-min, 60 anomalies of 5 types added to the last 7 days", "graph transformer, pattern rule"),
         ("Fault set", "8 fault types, 20 random placements each, added to the board data", "physical rules, Isolation Forest")]
for ri, row in enumerate(rows_):
    gt.rows[ri].height = Inches(0.4 if ri == 0 else 0.8)
    for ci, v in enumerate(row):
        cell = gt.cell(ri, ci); cell.text_frame.text = ""; cell.margin_top = cell.margin_bottom = Inches(0.03)
        runs(cell.text_frame.paragraphs[0], [(v, ri == 0 or ci == 0, False)], 13)
for ci, w_ in enumerate([1.5, 2.8, 1.9]): gt.columns[ci].width = Inches(w_)

# ---- Methodology: algorithms, concepts, specifications
box = s.shapes.add_textbox(Inches(XL - 0.1), Inches(Y[4] + 0.65), Inches(9.6), Inches(6.1)); tfm = box.text_frame; tfm.word_wrap = True
def mpar(parts, sz, first=False, before=3):
    par = tfm.paragraphs[0] if first else tfm.add_paragraph(); par.space_before = Pt(before); par.space_after = Pt(0); runs(par, parts, sz); return par
MS = 15
mpar([B("Event extraction. "), N("A switching event is a lasting level shift in power. For sample i, D_i is the mean of the next three power samples minus the mean of the previous three. A step is declared when |D_i| exceeds the larger of three noise standard deviations and 2 W, and windows that span a gap longer than 60 s are skipped. A short pulse becomes an ON and an OFF event when the changes in real and apparent power share a sign and their ratio lies between 0.15 and 1.05.")], MS, first=True)
mpar([B("Pattern learning. "), N("For every ordered pair of event types A and B, the learner counts the A events that are followed by a B event inside a delay band, scanning delays from 15 s to 300 s. The null distribution moves every B time by a uniform shift of up to 150 s, which keeps the rate and burstiness of B but removes its alignment with A. The best band is the test statistic, and the same band selection is repeated inside each of 2,000 shuffles, so choosing the delay after seeing the data does not inflate significance. The p value is (1 + number of shuffles at least as extreme) / 2001, and Benjamini–Hochberg correction gives q. An edge is kept when q < 0.05, lift ≥ 1.5 and at least 4 hits, where lift is the follow rate divided by the follow rate under the null.")], MS)
mpar([B("Graph. "), N("Devices are nodes. Time edges are the learned patterns, and space edges join devices on one circuit, whose supply voltage obeys V = V0 − R ΣI.")], MS)
mpar([B("Scoring. "), N("A pattern rule raises an alarm after two consecutive absences of a learned follower, with surprise −k ln(1 − p) for follow probability p. A time-of-day model estimates the probability of each combination of device states at each hour using a circular Gaussian kernel over 48 half-hour bins. The graph transformer has model width 48, 4 attention heads, 2 layers and a window of 10 steps. It applies temporal attention within each device and spatial attention across the devices that the graph connects, and it receives the hour as input. Training hides the readings of one device at the last step and predicts their Gaussian mean and variance, so the anomaly score is −ln P of what was measured, and the device with the highest score is the suspect. Isolation Forest is trained on each device’s voltage, current, power, their first differences and a rolling spread, and scores readings without context.")], MS)
mpar([B("Cause. "), N("Power above 1.05 V I, a voltage frozen for six samples, or a voltage more than 2 V from the median of the three meters indicates a meter fault. A value outside the physical range indicates corruption on the data path. All alarms go into one table with time, device, type and cause.")], MS)
mpar([B("Distinct features. "), N("Patterns are learned before detection and decide which devices may attend to each other. One surprise score, −ln P, covers habit, hour and neighbours, and every alarm carries a cause label.")], MS)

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

txt(ry, 0.4, [[B("1  Patterns on the measurement board")]], 20)
pic("fig7_graph.png", XR + 1.4, ry + 0.4, 6.4)
y = ry + 3.1
table([("A, then B", "B followed A", "median delay", "lift", "q", "explanation"),
       ("charger on, mixer on", "6 of 10", "36.5 s", "3.5", "0.017", "built into the session: 20 to 54 s wait"),
       ("mixer on, charger off", "6 of 18", "97 s", "4.2", "0.006", "timing fixed by the script"),
       ("mixer off, charger on", "6 of 17", "148 s", "2.7", "0.006", "timing fixed by the script"),
       ("mixer on, speaker off", "5 of 18", "58 s", "2.8", "0.012", "timing fixed by the script")], [2.6, 1.3, 1.3, 0.7, 0.8, 2.7], y, 12, 0.29)
txt(y + 1.6, 1.4, [[N("Each row counts how often the second device switched within 300 s of the first. Lift is the observed follow rate divided by the follow rate after shuffling, and q is the p value adjusted over all pairs tested. In the first row the script switched the mixer on 20 to 54 s after the charger, and the learner recovered a median of 36.5 s. The other rows follow from timing the script fixed, a 20 to 30 s wait between mixer off and charger off and a 90 s rest at the end of each run, so they belong to the protocol and are not usage habits.")]], 13)
y = ry + 5.75
txt(y, 0.4, [[B("2  Patterns in a real household")]], 20)
txt(y + 0.4, 1.9, [[N("AMPds2 is a public record of one house in British Columbia, with 21 electricity meters at one-minute resolution over two years. We reduced it to ON and OFF states in five-minute slots and left out the whole-house meter, because that meter contains every other device. The 16 remaining devices produced 128,128 switching events. The learner found 441 time edges in year 1, and 348 of them (79%) were found again when the learner was run independently on year 2. For example, after 29 of the 614 times the TV and entertainment circuit switched on, the south bedroom circuit switched on at the learned delay. That is 13 times the chance rate in year 1 and about 10 times in year 2. The strongest edges have a median delay of 5 minutes, which is the shortest delay the five-minute slots can resolve, so they describe devices that switch together.")]], 14)
y = ry + 7.95
txt(y, 0.4, [[B("3  Hour of day in the same household")]], 20)
pic("fig6_habits.png", XR + 0.9, y + 0.4, 7.4)
txt(y + 2.3, 1.4, [[N("Each curve is the share of time a device is ON at each hour of the first year. The TV is on 70% of the time at 22:00 and almost never before 08:00, while the fridge cycles at about 35% around the clock. A model of the joint ON and OFF state of four devices, learned on year 1 and scored on year 2, reaches a mean log-likelihood of −2.03 per slot with a smooth hour kernel. Ignoring the hour gives −2.27 and a fixed day and night split gives −2.22. Since e^−2.03 = 0.13, the true state receives about 13% probability on average, against 11% for the fixed split.")]], 13)
y = ry + 11.6
txt(y, 0.4, [[B("4  Detection")]], 20)
txt(y + 0.4, 1.8, [[N("On the generated home of eight devices we added 60 anomalies to the last 7 days of a 26-day record, 12 each of wrong-hour use, data spikes, frozen voltage, drifting power readings and missing followers, and allowed 2 false alarms per day. The graph transformer flagged 19 and named the right device in all 19, whereas a per-device z-score flagged 12 and named the right device 6 times. A rule that alarms after two missed follows on a learned edge flagged 5 of the 12 missing followers at 0.7 other alarms per day, which the transformer does not detect, and the two together flag 24 of 60. On the measurement board with 8 fault types at 20 random placements each, the Isolation Forest catches 67% of the faults, a linear predictor 69% and the physical rules 70%, at about 22 false alarms per hour, and only the physical rules also state a cause.")]], 13)

# ---- Conclusions (rows 3-4 merged at right)
c = T.cell(3, 1)
add(c, [B("• "), N("On the measurement board, the designed pattern that the mixer switches on a median of 36.5 s after the charger was recovered from the data, and the voltage on neighbouring sockets rose by 0.8 V and 1.0 V when the mixer switched off.")], 26, after=10)
add(c, [B("• "), N("In a real household, 441 time edges were learned from year 1 of AMPds2 and 348 of them reappeared in year 2, with a median delay of 5 minutes.")], 26, after=10)
add(c, [B("• "), N("A smooth hour-of-day model predicts the next year of the same household better than a fixed day and night split, with a log-likelihood of −2.03 against −2.22 per five-minute slot.")], 26, after=10)

# ---- References (IEEE style)
c = T.cell(5, 1)
REFS = (
"F. T. Liu, K. M. Ting and Z.-H. Zhou, “Isolation forest,” in Proc. 8th IEEE Int. Conf. Data Mining, Pisa, Italy, 2008, pp. 413–422.",
"Y. Benjamini and Y. Hochberg, “Controlling the false discovery rate: a practical and powerful approach to multiple testing,” J. R. Stat. Soc. B, vol. 57, no. 1, pp. 289–300, 1995.",
"S. Makonin, B. Ellert, I. V. Bajić and F. Popowich, “Electricity, water, and natural gas consumption of a residential house in Canada from 2012 to 2014,” Sci. Data, vol. 3, art. 160037, 2016.",
"A. Vaswani et al., “Attention is all you need,” in Proc. Adv. Neural Inf. Process. Syst. 30, 2017, pp. 5998–6008.",
"T. N. Kipf and M. Welling, “Semi-supervised classification with graph convolutional networks,” in Proc. Int. Conf. Learn. Represent., 2017.",
"V. P. Dwivedi and X. Bresson, “A generalization of transformer networks to graphs,” in AAAI Workshop on Deep Learning on Graphs, 2021.",
"J. Devlin, M.-W. Chang, K. Lee and K. Toutanova, “BERT: pre-training of deep bidirectional transformers for language understanding,” in Proc. NAACL-HLT, 2019, pp. 4171–4186.",
"V. Chandola, A. Banerjee and V. Kumar, “Anomaly detection: a survey,” ACM Comput. Surv., vol. 41, no. 3, art. 15, 2009.",
"G. W. Hart, “Nonintrusive appliance load monitoring,” Proc. IEEE, vol. 80, no. 12, pp. 1870–1891, 1992.",
"N. Batra et al., “NILMTK: an open source toolkit for non-intrusive load monitoring,” in Proc. 5th Int. Conf. Future Energy Syst. (e-Energy), 2014, pp. 265–276.")
for k, ref in enumerate(REFS, 1):
    add(c, [N("[%d] %s" % (k, ref))], 17, after=3)
prs.save(out); print("saved", out)
