# Poster draft (CBIT 8th Research Day)

Every number below is from `docs/DECISION_LOG.md` (finding id in brackets). Tag in braces: {real} measured on the board, {injected} real data with known faults added, {sim} simulated households. Keep the tags on the poster as small footers; they are what make each claim checkable.
95% intervals are Wilson intervals computed from the counts.

---

## TITLE
**Learning what is normal for a plug board: faults, relations and time-of-day context from three power meters**
(Neuro-symbolic: learned relation graph + physics checks.)

## 1. Problem (3 lines)
One extension board, three plugs, one circuit breaker. A strange reading can mean three different things:
(a) the household did something (process change), (b) the meter is wrong (instrument fault), (c) the data path corrupted it.
Goal: flag it, and say which cause fits, or say "undetermined".

## 2. Setup
- 3 PZEM-004T meters, ESP32, ThingSpeak, one reading per ~20 s (V, I, P, S, pf, f, energy). Each plug is a zone.
- Guided session: user performed 78 logged switch actions (charger, speaker, mixer) with timestamps. {real}

## 3. Method (one flow figure, 5 boxes)
1. Clean + align the 3 meters on one grid; mask gaps > 60 s.
2. Physics + statistics detectors (no training): range, Hampel outlier with V/I/P coherence, stuck voltage, P <= V*I, cross-meter voltage vote.
3. Event extraction: steps and window-mean level shifts in P and S; short bursts kept when dP and dS agree (power factor 0.15–1.05).
4. Relation graph: "A is followed by B after about d s" and "A and B overlap", each tested against shuffled nulls with Benjamini–Hochberg correction.
5. Context model: surprise S = -ln P(combination | hour), neighbouring hours share counts (circular Gaussian kernel).

## 4. Results (each with its tag)

### 4a. Event detection {real} [F1]
63 of 78 logged actions found: 81% (95% CI 71–88%). Mixer 33/38 (87%, CI 73–94%), charger 17/18, speaker 15/22 (68%, CI 47–84%).
Fix that mattered: a short up-and-back pulse is kept as a real on/off pair when dP and dS have the same sign. Mixer events found went 19/38 -> 33/38.

### 4b. Why the speaker is hard {real} [F3]
Speaker step is +2.7 W on a 10.2 W idle; sample noise sigma = 1.19 W, so one step is z = 2.3. Averaging 3 samples gives z about 3.9 (a sqrt(3) gain), which recovers part of it.

### 4c. A reading can lie about a real event: burst aliasing {real} [F4]
Mixer ran in short bursts. With duty d = 0.52 and n = 3 samples per run, P(no high sample) = (1-d)^n = 0.11. Observed 2 of 19 = 0.105.
Three windows where energy rose but power read zero are this effect, not a fault.

### 4d. A relation recovered from signals alone {real} [F7]
Charger on -> mixer on, delay 36.5 s (planted 22–54 s), 6 of 6 overlap trials, p <= 0.0005, q = 0.004.
Speaker -> mixer was NOT recovered from signals alone (speaker events too weak); with the log, p = 0.042 (jitter null). Report both.
Protocol artefacts (e.g. mixer off -> charger on about 148 s) come from our scripted rests; they are listed as artefacts, not relations.

### 4e. Fault detection vs baselines {injected} [F19]
At the same false-alarm rate (about 22 per hour on the clean recording): recall bank 0.70, linear predictor 0.69, Isolation Forest 0.67.
Honest reading: equal accuracy. The bank needs no training and names the cause; the baselines do neither. Bank is best on stuck voltage (0.75 vs 0.31 and 0.44).
Isolation Forest cannot score a value beyond its training range above the training maximum, so a 5x current fault can tie the maximum.

### 4f. Why a graph matters {sim} [F20]
Anomaly = a learned follower never arrives. No graph: cannot see it (recall 0). Unfiltered fully connected graph: recall 1.0 but 5.9 false alarms/h. Learned graph: recall 1.0 at 0.02/h.

### 4g. Time-of-day context {sim} [F14–F16]
Same combination (light + fan) is routine at 14:00 (47% of samples) and rare at 03:00 (1.2%). Surprise: 0.74 vs 4.54 nats.
Ignoring the hour: detection AUC 0.52–0.56 (chance). Hour-aware: 0.95–0.98. Kernel beats hard day/night bins only when the schedule is gradual (0.95 vs 0.80).

## 5. Limits (say them; reviewers respect it)
- One board, one afternoon (2 h) of labelled real data; intervals above are wide.
- Context model and graph ablation are simulation studies; not yet validated on a real multi-day household.
- A device class gives the power signature, not the usage habit: a charger runs overnight, a light does not. Habit needs a per-device profile.
- Speaker (about 2.7 W step) is near the meter noise floor.

## 6. Next (2 lines)
Validate the context model on a public multi-day household dataset (iAWE, Delhi, 73 days; AMPds2, 2 years); leave the board running for weeks and count real alarms.

---

## Figures to make (in this order)
1. Pipeline diagram (5 boxes above).
2. Real trace: mixer burst with the logged on/off ticks, showing the aliasing.
3. Bar chart with error bars: event detection per device.
4. Relation plot: delay histogram for charger -> mixer with the null band.
5. Table: bank vs linear vs Isolation Forest at matched alarms.
6. Heat-map: P(combination | hour), with 03:00 vs 14:00 marked.
