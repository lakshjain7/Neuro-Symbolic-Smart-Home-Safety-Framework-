# Decision log: decisions, findings, mistakes

Source of truth for this project's working state. Read it first after any context loss.
Every result carries a data-source tag: **[real]** = measured on the PZEM rig,
**[real+log]** = real signal with event times taken from the operator log,
**[composed]** = semi-synthetic (real device templates, planted relations), **[injected]** = real recording with injected faults.

## 0. Standing rules from the user (do not forget)

- **Do not push to GitHub without an explicit "push" for that change.** The repo must stay clean with project files. Pushed so far with approval: cc8951e (guided runner + session scripts, pushed before the rule was given), 93e5941 (extractor pulse fix), a0e1a57 (jitter null).
- Explain every new idea **from first principles**: the concept, why the rule applies, the intuition, and the alternatives that were considered and rejected.
- Mathematics in **LaTeX**, display equations as single rendered blocks, subscripts and superscripts aligned. Worked numeric example next to each formula.
- Report outcomes faithfully, including failures. The user has said they will decide poster wording later. Position held: results are tagged by data source; poster text will not present [composed] or [injected] results as measured.
- Commit only when `pytest` exits 0. Commit message ends with the two attribution lines (Co-Authored-By, Claude-Session).
- Use `gh api` only for GitHub (GraphQL and the GitHub MCP are unavailable). Never put the user's email or personal details in external requests.
- Cloud shell cannot reach ThingSpeak. Data comes from the `laksh_iot` MCP tools, or from CSVs the user puts in Google Drive (`download_file_content` saves them to disk under `tool-results/`; copy into a fresh directory, run Python with `-I`).

## 1. Project facts

- Rig: one 3-socket board, one circuit, C16 MCB, one main switch, no per-plug switches. Three PZEM-004T meters -> ESP32 -> ThingSpeak channels 3569797 / 3569798 / 3569800 (pzem1/2/3), timezone Asia/Kolkata. ThingSpeak CSV export is in UTC (`+00:00`). Fields: field1 V, field2 I, field3 P, field4 S, field5 Q, field6 pf, field7 f, field8 energy (Wh, integer).
- Plug map in session data of 2026-12-12: **1 = phone charger, 2 = speaker, 3 = mixer**.
- Poster: CBIT 8th Research Day, 2026-12-15/16. User wants everything by Monday 2026-12-14.
- Sampling: median 20 s, irregular 17-37 s. Meter quirks: current reads 0 below about 0.02 A, 0.4-0.6 W offset at 0 A, V resolution 0.1 V. Shared supply: starting the mixer lowers V on all meters by about 1-1.5 V (about 1.1 ohm).
- Device signatures [real]: mixer speed 1 about 226 W, pf 0.76; speed 2 about 415 W, pf 0.94; start-up surge up to 305 W. Charger 5-12 W, pf 0.55-0.60, tapering. Speaker about 10.2 W idle, 13-15 W while playing, music dynamics.
- Mixer is operated in bursts (user: about 10-15 s on, 5-12 s off). Duty from energy counter: d = 0.52 (median).

## 2. Decisions (with alternatives)

| # | Decision | Why | Rejected alternatives |
|---|---|---|---|
| D1 | Drop the AMPds-trained model; physics + statistics detectors, learned relation graph | AMPds does not transfer; 3 nodes and a few hundred events overfit any deep net | GCN+GRU as the main model (kept only as an ablation) |
| D2 | Events from steps in P and S=V*I, floor-aware thresholds, relative filter 20% | current field reads 0 below 0.02 A; phone-charge wobble | thresholds on P alone; reactive power (reads 0 when I reads 0) |
| D3 | Relation null = circular shift, best band re-selected inside every shuffle, BH per family | selecting the band after seeing data would inflate significance | fixed single window; no multiplicity correction |
| D4 | **Jitter null** (move each event by U(-J,J), J=150 s) as an option for scripted/periodic recordings | rotate-null floor p about band/period (about 0.2) when the protocol repeats every about 310 s | stay with rotate only; block bootstrap |
| D5 | **Coherent pulse rule** in the extractor: real if dP,dS same sign and 0.15 <= dP/dS <= 1.05 | 60 s run = 2-3 samples; old "up then straight back" rule discarded real runs | drop all short pulses; lower the threshold only |
| D6 | **Level-shift detector** (window means, m=3, threshold max(k sigma_D, 2 W)) | single-difference z=2.3 for the speaker; window means z about 3.9 | CUSUM, Welch t, PELT change-point (heavier, more parameters, no gain at 3 samples) |
| D7 | **Burst merging**: off then on of similar size within 45 s (= 2 sampling intervals) is one run | pauses of 5-12 s show as at most one low sample | HMM duty model (too heavy); ignore (leaves false events) |
| D8 | Operator logging by guided runner (`nsg.guided`), Enter = timestamp | pasted lines would all get one timestamp | free typing in `actionlog` |
| D9 | Context/time-of-day model and device-class stand-ins: build and test first, decide poster wording later (user's call) | user wants to know if it works | none yet |

## 3. Findings

- F1 [real] Event extraction vs log, 2026-12-12 13:10-15:20, 78 logged actions: old extractor 49/78 (63%); with D5 63/78 (81%); charger 17/18, mixer 33/38 (87%), speaker 13/22.
- F2 [real] Mixer events after D7: 34/38 logged found with 35 detected (was 43 detected). Unlogged "extra" events were the mixer's own bursts.
- F3 [real] Speaker step is +2.7 W mean on 10.2 W idle; sample-to-sample sigma_dP = 1.19 W, so single-step z = 2.3 (detector needs 5 sigma and 2 W). Window means: z about 3.9. Real music dynamics make speaker power drop back to about 10.5 W inside a run, so speaker "on/off" is not a clean binary state.
- F4 [real] Aliasing from bursts: P(no high sample in a run) = (1-d)^n = 0.11, observed 2/19 = 0.105. The three "energy up, power zero" windows (13:45, 13:50, 14:51) are explained by it. Earlier label "undetermined data-path fault" is retracted.
- F5 [real+log] speaker:on -> mixer:on (session B, 8 trials, true delays 65-123 s, mean 91 s). Rotate null p = 0.25 (q 0.41). Jitter null p = 0.042 (J=150) / 0.018 (J=200); delay estimate 115 s.
- F6 [real] **Signal-only** (no log), speaker:on -> mixer:on: not recovered (hits 2-3 of 8-12) because speaker events are unreliable (F3).
- F7 [real] **Signal-only** charger:on -> mixer:on with mixer bursts merged: overlap trials, 6/6 hits, delay 36.5 s (planted delays 22-54 s, median 41 s), p <= 0.0005, q = 0.004. Whole recording: 6/10 hits, p = 0.003, q = 0.006. Overlap (parallel) charger/mixer: ratio 1.78, p = 0.03 over the overlap trials; 1.20, p = 0.08 over the whole recording (not significant).
- F8 [real] Edges like mixer:off -> charger:on (about 148 s) and mixer:on -> charger:on (about 196 s) are **protocol artifacts** of the scripted rests, not relations.
- F9 [real] Natural fault in the data: the first pzem1 sample of 2026-12-10 09:42:17 reads 74,066,472 W (corrupted value, probably from an ESP32 restart). Board was offline Dec 8 19:26 -> Dec 10 09:44 (cause unknown). Common gap Dec 10 10:43:41-10:44:58 = operator power cut (only `main_on` was logged).
- F10 [real] Synthetic check, repeating protocol with 12 trials, 20 seeds: jitter null recovers a planted delay 100% with 5% false positives; rotate null recovers 85%.
- F11 [composed] Relation recovery vs recording length (planted charger->speaker 120 s +/- 15 s, p 0.8): 6 h 0%, 12 h 42%, 24 h 92%, 48 h 100%. Null runs: 0 false sequence edges in 48.
- F12 [injected] Detector bank on injected faults (earlier work): stats+physics recall 0.67, precision 0.97, F1 0.78; voltage faults about 100%, drift and noise on power/current alone about 0%.
- F14 [composed] Time-context model (nsg/context.py), 3 simulated zones, anomaly = light+fan at night, 14 test days x 10 seeds. Threshold-free AUC, step schedule (switch exactly at 07/22): global 0.52-0.56, hard day/night bins 0.97-0.98, kernel(bw 0.5-1 h) 0.95-0.98, oracle with true probabilities 0.99. So context is essential (global is chance) but the kernel does NOT beat hard bins when the schedule really is a step at the bin edge.
- F15 [composed] Smooth (logistic) schedule with edges not at the hard-bin cut: deep night (00-04) AUC kernel 0.95-0.96 vs hard bins 0.80-0.82 vs global 0.39. Interpolation pays off only when boundaries are gradual or unknown. The 22:00-23:30 test row is not a valid anomaly test (light is truly on about half the time there); the kernel's 0.55 is the correct answer and the hard bins' 0.80 came from wrongly calling it night.
- F16 [composed] Leave-one-day-out bandwidth choice on 28 days: log-lik best at 1 h (-1.578), -1.583 at 0.5 h, -1.586 at 2 h, worse beyond. Fixed-quantile (0.999) alarms are poor: at 28 days kernel(0.5) detects 41% with 1.2 false alarms/day, because the injected combination is only about 1.4% likely at night (light 2% x fan 70%); rank-based AUC is the fair comparison, an operating threshold still has to be chosen. Few training days hurt: with 3 days, 26 false alarms/day.
- F17 [real] Device classes on the real session events: charger (12 W, pf 0.59) and speaker (4.6 W) -> smps_small, mixer (226 W, pf 0.74) -> motor; 45/45 ON steps classified consistently, none disagree.
- F18 [real states + composed model] Stand-in test: real charger->'light-like' zone, mixer->'fan-like' zone, replayed into the simulated-household model. Charger+mixer both ON (12 of 116 minutes): S = 1.19 at the real hour (13-15 h), 4.83 when the same states are replayed at 03:00 (threshold 3.86, flagged). Caveat: a class carries the power signature, not the usage habit. Mapping a charger to 'light-like' also makes a charger on at night look anomalous (other states: S 2.9 by day, 4.1 at night; 76% of replayed minutes flagged), which is wrong if chargers run overnight. Stand-ins therefore need a habit prior per role, not just a class. Demo of the mechanism only; 2 h of real data cannot validate a daily pattern.
- F19 [real recording + injected faults] Baselines vs our detector bank (nsg/baselines.py; 2.03 h busy session window, 20 s grid, 8 faults x 20 seeds, baselines fitted on the clean recording). Clean-recording alarms are high for every method because real load switching (mixer every 10 s) also trips them: bank 23.2/h. **Matched at the same clean alarm rate (about 21-23/h)**: recall bank 0.70, linear predictor 0.69, isolation forest 0.67; F1 0.35 / 0.38 / 0.27. So the bank is NOT better overall. Differences of 0.03 are inside noise (same recording, overlapping fault positions). Where it does differ: stuck voltage recall bank 0.75 vs 0.31 (linear) and 0.44 (iforest); the baselines win on drift/noise/field_corrupt (0.70-1.00 vs 0.62-0.92). Unmatched, the linear predictor gives recall 0.79 at 62 alarms/h and iforest at its default 0.995 quantile gives recall 0.14, because Isolation Forest cannot extrapolate: a value beyond the training range scores no higher than the most extreme training point (test_baselines: a 5x current fault slipped under the 99.5% threshold). Poster claim must be: comparable detection, plus the bank gives a cause label and needs no training; do not claim higher accuracy.
- F20 [composed] Graph ablation (nsg/graphcheck.py): anomaly = broken relation (the charger->speaker follower deleted after 3 consecutive charger events); rule = alarm after 2 misses in a row on an edge, because one miss has probability 1-p (0.18 for p 0.82) and k misses (1-p)^k. 10 seeds x 24 h, planted edge prob 0.95, train and test are different seeds. no graph: recall 0.00 (cannot see it); fully connected, all 30 pairs unweighted: recall 1.00 at 5.89 false alarms/h; fully connected with raw hit rate >= 0.5: recall 1.00 at 0.07/h; learned (q<0.05, jitter null): recall 1.00 at 0.02/h. Learned edges on seed 0: pzem1:on->pzem3:on (p 0.82) plus one spurious low-probability edge pzem2:off->pzem3:off (p 0.09), harmless because a miss on a p=0.09 edge carries little surprise. Reading: the graph is what makes this anomaly class detectable at all; the significance test is what keeps the false alarm rate low; a probability cut-off on a fully connected graph gets nearly the same result, so the claim is 'structure selection removes 300x false alarms vs an unweighted dense graph', not 'learned beats thresholded dense'. Spatial (supply-sag) edge not yet in this ablation.
- F21 [real, signals only] Full relation table on the real session (jitter null, q<0.05, lift>=1.5, hits>=4): charger:on->mixer:on 6/10 36.5 s q .017 (intended, session C); mixer:on->charger:off 6/18 97 s; mixer:off->charger:on 6/17 148 s; mixer:on->charger:on 6/18 196 s; mixer:on->speaker:off 5/18 58 s; mixer:off->charger:off 5/17 39 s (q .006-.036). Checked against prototype/sessions B and C: 5 of 6 are fingerprints of the scripted rests/waits, not household behaviour. The learner cannot tell intended from incidental structure. Composed 24 h x 5 seeds, planted charger_a->speaker 120 s: found 5/5, mean delay 117 s, 1 false edge in 5 (q 0.024-0.048, close to the 0.05 bar). Script: prototype/demo_patterns.py; output: docs/poster/pattern_demo_output.txt.
- F22 [composed] Context model alarm rule, 10 seeds, 28 training days, 14 test days, 6 injected 30-min light+fan windows (01-05h), threshold q99: min_run 3 -> 90% detected, 4.0 flagged samples/day; 4 -> 88%, 3.2; 6 -> 86%, 1.9; min_run longer than the anomaly (8) -> 9%. A single seed had shown 1 of 4: do not read one seed. Corrects the earlier statement that the operating point was poor.
- F13 [real] The speaker `on` logged at 15:11:35 in the held-out block is not a true switch event: the speaker had been left on (user note at 15:11:30).

## 4. Mistakes (so they are not repeated)

- M1 Wrote `python3` for a Windows machine; the user's `python` is the one with pandas.
- M2 Pushed session scripts to GitHub before the user said to keep the repo clean. Not repeated.
- M3 Said mixer recall went "from 42% to 87%"; correct figures are 19/38 (50%) to 33/38 (87%).
- M4 Labelled mixer speeds from the first mixer runs wrongly (said about 205 W was the 2nd knob position). From the logged runs: speed 1 about 226 W, speed 2 about 415 W.
- M5 Called three runs "undetermined data-path fault"; they were burst aliasing (F4).
- M6 Test written with only 24 samples per series: robust sigma from MAD was inflated by the step itself. Fixed by using 80 samples. Lesson: robust sigma needs about 50 or more samples.
- M8 Committed and pushed 5ee9930 with two failing tests: my shell chain did not stop on a failed pytest. Bug was real: graphcheck converted timestamps with astype('int64')/1e9, which assumes nanoseconds; this pandas stores microseconds for some data. Fixed with total_seconds(); F20 numbers re-run and unchanged. Rule: gate every commit on pytest exit 0 (`pytest && git commit`).
- M9 Poster v1 had no algorithm and no pattern tables; the user saw results without the work. Reported only 2 of 5 script artefacts earlier (F8); the full count is 5 (F21). Poster now carries the three algorithms and the real relation table with an origin column.
- M10 Poster v2 led with event recall and hedged wording. User feedback: the audience cares about the algorithms and what they find, not how many scripted actions were located; every metric must be explained in context; avoid the word 'simulated' (use 'synthetic benchmark'). Poster v3 restructure: results are organised by algorithm, each with a 'Reading it' line; the extraction check is one caption line; duration of the recording is not stated, but counts (n) stay next to every rate and the limits line says validated on one board.
- M7 Earlier in the project: misread 3 meters as 9; blamed a shared gap on the data path when the user had cut the main; first voltage vote blamed healthy meters (fixed by using the median of all three).

## 5. Open items

- Time-context model: tested on simulated data (F14-F16) and as a stand-in demo on real events (F17-F18). Still open: operating-threshold choice, a per-role habit prior, validation on a multi-day real recording.
- Baselines done (F19). Graph ablation done for temporal edges (F20); supply-sag spatial edge still to add.
- Cause attribution table beyond the first-cause field: partial.
- README still has unsupported claims (92%, 94.3%, 88.7%, A3TGCN2, "6 anomaly classes"); `docs/RESEARCH_PLAN.md` still describes the older design; draft `prototype/configs/default_registry.yaml`, `registry.py`, `scenario.py` assume 1 s sampling.
- Session D (main-switch cuts, extension-box zone test) not yet run.
- User questions pending: does the mixer cut out on its own (thermal protection) or is it only the user's bursts; is the speaker always powered when plugged.

## 6. Pre-registered test: hour-aware surprise on AMPds2 (written BEFORE running)

- Data: AMPds2, 1-minute, 1,051,200 rows per device, reduced by prototype/tools/ampds_to_states.py to 5-minute ON/OFF states. Local time = America/Vancouver.
- Zones (fixed now, not chosen by results): B2E, TVE, OFE, FGE (4 zones, 16 combinations).
- Split: chronological. Train = first 12 months, test = last 12 months. Bandwidth chosen only inside the training year (last 3 training months as validation) from {0.25, 0.5, 1, 2, 3, 4, 6} h.
- Models: context-free (one bin), hard bins (06:00-22:00 vs rest), kernel (chosen bandwidth). alpha = 0.5.
- Metric 1: mean held-out log-likelihood per sample (higher is better); 95% interval by bootstrap over test days (block = one day).
- Metric 2: anomaly AUC. Anomaly = TVE, OFE and B2E all ON for 30 min between 01:00 and 05:00, injected into test days (one per day); AUC of surprise, anomalous vs all other samples.
- Success criterion stated in advance: kernel and hard bins both beat context-free on metric 1 with intervals that exclude zero. Kernel vs hard bins is reported either way; no claim that kernel wins unless its interval excludes zero.

### Result of the pre-registered AMPds2 test (real data, one Canadian house, train year 1 / test year 2)

- Metric 1, mean held-out log-likelihood per 5-min sample [real]: context-free -2.265 [-2.292, -2.238]; hard bins 06-22 -2.223 [-2.249, -2.196]; kernel 0.5 h -2.035 [-2.063, -2.008]. Differences: hard bins - context-free +0.043 [+0.036, +0.048]; kernel - context-free +0.230 [+0.216, +0.242]; kernel - hard bins +0.188 [+0.177, +0.196]. Success criterion (both hour-aware models beat context-free, interval excludes 0) MET. Bandwidth chosen on validation inside year 1: 0.5 h (0.25 h close).
- Metric 2, anomaly AUC (TV+office+bedroom ON 30 min at 01:00-04:30): context-free 0.968, hard bins 0.954, kernel 1.000 (all intervals narrow). Ceiling effect: P(TV on) at 03:00 is 0.00 in training, so this anomaly is easy for any model. Informative part: hard bins score BELOW context-free because their 22:00-06:00 bin pools evening hours when the TV is on 49% of the time at 21:00. Do not quote 1.000 without this.
- Device classes on 21 real devices: signature rule right on about 8 of 13 identifiable devices (names from memory of AMPds2, not yet checked against its documentation); wrong on furnace fan, heat pump (both labelled resistive), TV and wall oven (labelled motor). B2E (85 W, pf 0.98) fell in a gap of the rule (50-100 W at pf >= 0.97); fixed (resistive from 50 W), test added; class is not an input to metrics 1 and 2. Conclusion: a signature class is not a usage habit; per-device profiles are required.
- Poster v4 replaces the synthetic context figure with the AMPds2 habit heat-map and these numbers.

## AMPds2 relation replication (run 2026-12-13) [real, AMPds2, 17 devices, 5-min states, device codes]
- Script: `prototype/demo_ampds_relations.py` (jitter null ±30 min, 300 shuffles, min 30 source events, BH q<0.05, lift>=1.5).
- Min lag 5 min, window 2 h: 543 year-1 edges, 435 (80%) replicate in year 2. All delays 5-16 min; the 15 strongest all involve WHE (4,981 up events). p is at its floor (1/301), so q ties; ranking among them is not informative.
- Min lag 20 min: 0 edges. Caveat: the ±30 min jitter null overlaps these delays and may remove power, so this is not proof that no long sequences exist.
- Not verified: the physical cause of the WHE coupling (could be a real load interaction or 5-min binning of near-simultaneous events). Poster says "short-range coupling" only.
- Spatial edge on our board [real, 2026-12-12]: voltage on plugs 1/2 after mixer OFF +0.8 V (n=17) / +1.0 V (n=15); after mixer ON -0.3 V (n=19) / -0.27 V (n=20, within noise). Asymmetry unexplained.
- No graph transformer exists in the code; title on poster drops the word. Decision for supervisor.

## Graph transformer on a synthetic home (2026-12-13) [synthetic benchmark]
- Code: `nsg/synth_home.py`, `nsg/gtransformer.py`, `demo_graph_transformer.py`. 8 devices, 2 circuits, 26 days at 1 min; 60 injected anomalies (12 per kind) in the last 7 days; 2 false alarms/day budget calibrated on clean validation. One data seed, one model seed (n=60, so differences of 1-3 are noise).
- Learned edges: 3/3 planted + 1 false (speaker->kettle).
- Primary (MAD normalisation, chosen before seeing test results): z-score 12/60 (device 6); full 19/60 (19); no spatial 20 (19); no graph 17 (17); no hour 18 (17). Wrong-hour 0/8/9/7/5 of 12; spike 6/11/10/10/12.
- Second normalisation (99.5th percentile) was added AFTER seeing run-1 test results; reported in `graph_transformer_output.txt`: full 23/60, others 19-20. Not used as the headline.
- Honest findings: spatial attention and graph mask show no measurable gain; hour helps wrong-hour use; frozen voltage (<1 V change), power drift and missing follower are not detected (diagnostic: drift segments exceed validation 99.5th in 7/12 cases but not the global alarm threshold; missing follower scores ~0.1 of it).
- Title restored to the user's original (with "Transformer"); poster states it was tested on synthetic data only.

## Poster v8 (2026-12-13): detection-first framing, testbed photo, data-sources table
- Problem statement now: anomaly detection in smart homes (context-dependent), safety as consequence. Poster is an explanation, not a comparison study: ablation tables removed; Isolation Forest restored as one sentence.
- Pattern role stated as detection input: missing-follower rule result (benchmark recordings composed from measured device levels, 10 x 24 h: learned graph 100% at 0.02 false alarms/h; all pairs 100% at 5.89/h).
- Data-sources table labels the benchmark home as "synthetic" (kept: it is the accurate label and the table is where a reader looks for provenance). Apologetic/limits paragraph removed at the user's request; numbers are stated with their denominators.
- Testbed photo added (docs/poster/fig_testbed.png, annotated).

## 2026-12-13 Poster v9, AMPds2 correction, pattern-rule benchmark
- **Correction.** AMPds2 meter "WHE" is the whole-house meter (type Source in the notebook config), not a water heater. It contains every other device, so the earlier 543/435 relation counts and the "water heater centre" claim were artefacts and are withdrawn.
- **Rerun without WHE** (16 devices, 128,128 events, min lag 5 min): 441 year-1 edges, 348 (79%) reappear in an independent year-2 run. Top edges have median delay 5 min (one slot), lift 9–22. Example TVE:up to B2E:up, 29 of 614, lift 13.06 (year 1) and 9.78 (year 2). The result for lags of 20 min or more was only run with WHE included and is not claimed.
- **Pattern rule benchmark** (synthetic home, 7 test days): k_min = 2 catches 5/12 missing followers at 0.7 other alarms/day; k_min = 1 catches 6/12 at 1.7/day. The transformer catches 0/12. Together about 24/60 at about 2.7 false alarms/day.
- **References** verified by web search (OpenAlex lookup server unreachable): Liu 2008, Benjamini–Hochberg 1995, Makonin 2016, Vaswani 2017, Kipf–Welling 2017, Dwivedi–Bresson 2021, Devlin 2019, Chandola 2009, Hart 1992, Batra 2014. No in-text citations on the poster by user request.
- **Poster v9**: no brackets, no in-text citations, full-sentence technical text, Conclusions reduced to three result bullets, Detection section added.

## 2026-12-13 Poster v10
- Authors: Laksh Jain, Srisa Mam, Aryaman Gajrani, Call of Kesri (as dictated, spelling to confirm).
- Hyphens and dashes removed from all poster text except the user's own project title. Page ranges in references are written "pp. 413 to 422".
- Results rebuilt as tables: board patterns (explanation column removed, numeric script waits given in the text), AMPds2 example edges, hour model log likelihoods, detection tables.
- Methodology rewritten with typeset equations (docs/poster/make_equations.py) and Algorithm 1.
- References changed to what the method uses: Liu 2008, Benjamini and Hochberg 1995, Amarasingham et al. 2012 (jitter null), Makonin 2016, Vaswani 2017, Dwivedi and Bresson 2021, Nix and Weigend 1994 (Gaussian mean and variance output), Hart 1992, Chandola 2009. BERT, Kipf and Welling, NILMTK dropped (not used).
- Generated home wording left as it was at the user's request, pending review by the supervisor.

## 2026-12-14 Graph transformer on real AMPds2 states
- Task: hide the newest ON/OFF state of random devices (25%) and predict P(ON) from own 1 h history, other devices and the hour. Train year 1 (3 epochs, 40k samples each), test year 2 (all slots, same hidden slots for every method). 16 devices, WHE excluded. Learned year 1 edges connect 88 of 120 device pairs, so the edge mask is nearly dense.
- Mean log likelihood per hidden slot (all / changed slots): hour only -0.344 / -0.894; own previous state -0.1145 / -2.145; previous state and hour -0.1097 / -2.005; transformer own history -0.1055 / -1.923; transformer learned edges -0.1036 / -1.903; transformer all devices -0.1024 / -1.897. n changed = 15941.
- Reading: other devices and the hour add a small gain over own history (about 0.003 per slot, 0.03 per changed slot). Single seed, no interval. Learned edges give no gain over all devices.
- Header: department set to Information Technology and title block centred over the body.

## 2026-12-14 Poster v11: interpretation, conclusions, references
- Results paragraphs now say what each number means (lift, q, log likelihood as probability, why each detector wins or misses).
- Conclusions rewritten as inferences from the experiments (recoverable dependencies, hour informative per device, complementary detectors, circuit coupling) with no number lists. The AMPds2 transformer result (docs/poster/ampds_transformer_output.txt) is not on the poster yet.
- References limited to what the work uses, with more energy specific entries: Hart 1992, Himeur et al. 2021 (Applied Energy 287, 116601, verified), Jakkula and Cook 2008 (Methods Inf. Med. 47(1) 70 to 75, verified), Makonin 2016, Liu 2008, Benjamini and Hochberg 1995, Amarasingham 2012, Nix and Weigend 1994, Vaswani 2017, Dwivedi and Bresson 2021. Chandola survey dropped as generic.

## 2026-12-14 poster v13: 24 x 36 in, readable Results
- The organisers' size is 2 ft x 3 ft. The 22.84 x 32.68 in template is rescaled at the end of build_poster.py (x by 1.051, y by 1.102, fonts by 1.051, pictures keep their aspect ratio).
- Results rewritten as bulleted blocks with column definitions (A events, B followed A, lift, lift year 1/2, q year 2), device codes replaced by names, the whole house meter no longer mentioned, the resolution limit set on its own line, and the hour of day section now states its purpose and what 13% / 11% / 10% mean (uniform guess over 16 states is 6%).
- Added an Aim paragraph to the Introduction, removed the asterisks from two headings, removed the "New here" line from Algorithm 1. Conclusions set to 15.5 pt to give Results room.

## 2026-12-14 poster v14: Results rewritten in plain sentences
- Each Results bullet now defines its own terms without repeating them (B followed A, lift, q, lift year 1 and 2), gives denominators, and names the five added anomaly types (wrong hour, spike, stuck voltage, drift, missing follower). No bracketed numbers remain.
- Added a black separator line between Results and Conclusion, and renamed the heading to Conclusion.
- Row 3 of the template table must stay above zero height, otherwise the renderer pushes the Methodology block down. Results text is 11.5 pt before the 1.05 rescale.

## 2026-12-14 poster v15: larger print sizes, less content
- Printed sizes (build size x 1.05): Results text 15.5 pt (was 12), tables 14.7 pt, Methodology 14.7 pt (was 12.6), Conclusion 17.3 pt, References 16.8 pt.
- Cut: Results text about halved; AMPds2 table reduced to 3 rows and q year 2 column removed; the count equation (e3) and the pulse ratio text trimmed; missing follower rule moved to the left Methodology column.

## 2026-12-14 poster v16: 18 pt minimum body text
- Build sizes x 1.05 give printed sizes: Results, Methodology, Conclusion 18.1 pt, tables 17.3 pt, References 17.3 pt, Introduction 18.9 pt, Abstract 27 pt.
- Cut to fit: Results tables reduced to 2 rows (board, AMPds2), q columns removed, hour figure shows the TV and the fridge only, Detection text halved, Methodology reduced to the equations and one or two sentences each, Data Acquisition table reduced to 2 columns (15.8 pt), the two figures redrawn with larger labels.

## 2026-12-14 poster v17: real PZEM trace figure
- Added docs/poster/fig8_trace.png (make_trace_figure.py): measured power of the charger and mixer sockets and the speaker socket voltage, 12 Dec 2026 14:47 to 14:58 IST, three charger then mixer sessions. Replaces the schematic graph figure (fig7) and the board table in Results section 1; the numbers (6 of 10, 36.5 s, lift 3.5) are now in the text.
- Logged action times are not drawn on the trace because the ThingSpeak timestamps lag the action log by tens of seconds.

## 2026-12-14 poster v18
- Results section 1 text now explains the PZEM graph (order of steps, voltage dip) and keeps the learned numbers in a separate bullet, instead of repeating the removed table's explanation.
- Methodology text raised to 18.5 pt build size (19.4 pt printed).
