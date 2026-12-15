# Pitch and Q&A for the poster

Poster: Context-Aware Anomaly Detection and Device Localisation in Smart Homes using a Neuro-Symbolic Spatio-Temporal Graph Transformer.
Authors: Laksh Jain, A. Sirisha, Aryaman Gajrani, Gaurav Kesari. Department of Information Technology, CBIT.

How to use this file: learn the 30 second version and the 3 minute walkthrough first. Read the numbers sheet twice. Then read the questions. You do not need to memorise answers, you need to know which fact each answer rests on.

---

## 1. The 30 second version

"A smart home reports power for every device. A threshold on one meter cannot tell whether a reading is wrong, because 1.5 kW is normal for a kettle at 7 am and a hazard at 3 am. We learn the context of a home from its own data: which device tends to switch after which, what each device does at each hour, and which devices share a circuit. We then judge every reading against that context, and physical rules say whether the cause is a change in use, a faulty meter or corrupted data. We built a three socket measurement board to get real data and tested the method on that board, on a public two year house record and on a generated home with known anomalies."

## 2. The 3 minute walkthrough (follow the poster left column, then right column)

**Abstract and Introduction (about 40 s).**
The problem is context. A reading is anomalous only relative to the device, the hour and what the neighbours are doing. The aim, written on the poster, is to detect an anomalous reading, name the device, and state the cause. Two things matter in a house. One breaker feeds all sockets of a circuit, and all sockets share one voltage, so a heavy load on one socket lowers the voltage on its neighbours. That is why location in the circuit is part of context.

**Data Acquisition (about 30 s).**
Three PZEM 004T meters, one per socket, read voltage, current and power about every 20 s. An ESP32 uploads to a cloud channel. We ran timed sessions of a charger, a speaker and a mixer and logged every action with its time. Besides our board we used AMPds2, a public record of one house in British Columbia with 16 appliance circuits over two years, and a generated eight device home with 60 added anomalies of five types so that we know exactly where the anomalies are.

**Methodology (about 60 s).**
Say it as a pipeline, one sentence each.
1. Event extraction. A lasting step in power is an event: compare the mean of the next three samples with the mean of the previous three, and call it an event if the difference exceeds three standard deviations and 2 W.
2. Pattern learning. For every ordered pair of events, A then B, count how often B follows A inside a delay band. Test it against a shuffle: shift every B by a random amount within plus or minus 150 s, 2000 times, which keeps how often B happens but destroys its alignment with A. The count relative to the shuffles gives a p value, Benjamini and Hochberg correction over all pairs gives q, and we keep an edge if q is below 0.05, lift is at least 1.5 and there are at least 4 hits.
3. Hour model. For each device state we count how often it occurs in each of 48 half hour bins and smooth the counts with a circular Gaussian of width 0.5 h. A state that has low probability at that hour is surprising.
4. Missing follower rule. If a learned edge says B follows A with probability p and B fails to appear twice in a row, raise an alarm.
5. Graph transformer. Each token is one device at one time step. Temporal attention runs inside a device over 10 steps. Spatial attention runs across devices through a mask that allows devices on one breaker and the learned edges. It hides the last reading of some devices, predicts a Gaussian mean and variance for it, and the anomaly score is the negative log likelihood of what was really measured.
6. Physical rules. Power above 1.05 V I is impossible, so it is a meter fault. A frozen voltage, or a voltage 2 V away from the median of the three meters, is a meter fault. A value outside the physical range is a data path fault. Otherwise, a reading that is unusual in context is a change in use.

**Results (about 60 s).** Go through the four result blocks in order.
1. Board graph. "Each time the charger switched on, the mixer switched on 20 to 54 s later, which is how we built the sessions. The learner recovered this on its own: over 10 sessions the mixer followed the charger 6 times within 300 s, median 36.5 s, lift 3.5. The speaker socket voltage dips about 2 V while the mixer runs and rises when it stops, which is the shared supply."
2. AMPds2 patterns. "From year 1 the learner found 441 patterns. When we ran it again on year 2 alone, 348 of them, 79 percent, appeared again, so most are stable habits, not chance. Example: the south bedroom switched on after 29 of 614 TV switch ons, 13 times more often than random timing."
3. Hour of day. "The TV is on in 70 percent of the 22:00 hours and almost never before 08:00. The fridge is on about 35 percent at every hour, so the hour tells nothing about it. A model with a smooth hour gives the true state 13 percent probability on average, against 11 percent for a day and night split and 10 percent when the hour is ignored. A uniform guess would give 6 percent. Giving more probability to normal behaviour makes unusual states stand out."
4. Detection. "On the generated home with 60 added anomalies, at two false alarms a day, the graph transformer found 19 and a per device z score found 12. The gain is in wrong hour use, 8 of 12 against none. The pattern rule alone finds a missing follower, 5 of 12, and together they flag 24 of 60. On the board faults, the three methods catch 67 to 70 percent, and only the physical rules also state the cause."

**Conclusion (about 20 s).** Dependencies can be recovered from power readings alone, and 79 percent held across years. Time of day informs each device differently. No single detector covers every anomaly type, so the three complement each other. Devices on one circuit are coupled, so position is part of context.

---

## 3. What we actually did, in order (for "walk me through your project")

1. Built the three socket board: three PZEM 004T meters, an ESP32, a ThingSpeak channel, one C16 breaker.
2. Wrote an action log and ran scripted sessions (single devices, sequences, overlaps) so the ground truth for the order of switching is known.
3. Built event extraction from the 20 s power streams. On the board it matched 63 of 78 logged actions, 81 percent.
4. Built the relation learner with a shuffle test and false discovery control, validated on the board sessions, and then on AMPds2.
5. Built the hour of day model, validated on AMPds2 by training on year 1 and testing on year 2.
6. Built the graph transformer and tested it on a generated eight device home in which the anomalies are known.
7. Built the physical rules and the cause assignment, and tested them on 8 fault types with 20 random placements each, added to the board data.
8. Compared against baselines: a per device z score, a linear predictor and an Isolation Forest.
9. Corrected our own mistake along the way: the AMPds2 meter called WHE is the whole house meter, which contains every other device, so we excluded it and reran everything. The reported 441 and 348 are after that correction.

---

## 4. Numbers sheet (keep this by memory)

| What | Value |
|---|---|
| Event extraction on the board | 63 of 78 actions, 81 percent |
| Board pattern, charger on then mixer on | 6 of 10, median 36.5 s, lift 3.5, q 0.017 |
| Voltage rise on neighbouring sockets when the mixer switches off | 0.8 V on the charger socket, 1.0 V on the speaker socket |
| AMPds2 | 1 house, 16 appliance circuits, 2 years, 128,128 events, 5 minute slots |
| AMPds2 patterns | 441 in year 1, 348 (79 percent) again in year 2 |
| Example pattern | south bedroom after TV on: 29 of 614, lift 13.06 in year 1 and 9.78 in year 2 |
| Hour model log likelihood | ignoring the hour −2.265, day and night split −2.223, smooth kernel −2.035 |
| As probabilities | 10 percent, 11 percent, 13 percent, uniform guess 6 percent |
| Generated home | 8 devices, 2 circuits, 26 days, 60 anomalies in the last 7 days, 12 of each of 5 types |
| Five types | wrong hour use, data spike, stuck voltage, slow drift, missing follower |
| Graph transformer | 19 of 60 at 2 false alarms per day, right device 19 times |
| Per device z score | 12 of 60, right device 6 times |
| Pattern rule | 5 of 60 (the missing followers, 5 of 12) at 0.7 other alarms per day |
| Both together | 24 of 60 at about 2.7 false alarms per day |
| Wrong hour use | transformer 8 of 12, z score 0 |
| Spikes | transformer 11 of 12, z score 6 |
| Transformer misses | stuck voltage, drift, missing follower: 0 of 12 each |
| Board faults, 8 types times 20 placements, about 22 false alarms per hour | physical rules 70 percent, F1 0.35; linear predictor 69 percent, 0.38; Isolation Forest 67 percent, 0.27 |
| Model size | width 48, 4 heads, 2 layers, window 10 steps |

---

## 5. The limitations to say before they ask

Volunteering these makes you credible, and it removes the questions that hurt.
- The board has three sockets and one house of use, so it proves the method works on real meters, not that it generalises across homes.
- The generated home is generated on purpose so that the anomaly positions are known. Public data of real anomalies with labels in homes does not exist at this scale. The board and AMPds2 results are measured, not generated.
- AMPds2 has no labelled anomalies, so on it we measure pattern stability and how well time of day predicts state, not detection rates.
- The graph transformer is one of three detectors and its gain over the z score is concentrated in anomalies that are plausible values at the wrong time.
- The 5 minute slots of AMPds2 set the shortest delay we can measure.
- The board false alarm rate is high, about 22 per hour, mostly from the mixer switching on by itself, so F1 is low for all three methods.

---

## 6. Questions a researcher is likely to ask, with answers

### About the idea and novelty

**Q. What is new here?**
A. Three things together. Dependencies between appliances are learned from the home's own data with a proper statistical test, not assumed. The hour of day is modelled per device with a smoothed kernel. And the alarm carries a cause, which separates a change in use from a faulty meter or corrupted data. Each piece has prior work, for example appliance load monitoring by Hart and temporal data mining for anomalies by Jakkula and Cook, and our contribution is combining them with a shuffle based validation and a shared circuit view.

**Q. Why neuro-symbolic? What is the neural part and what is the symbolic part?**
A. Neural: the graph transformer, which learns to predict a reading from the device's history, its neighbours and the hour. Symbolic: the learned pattern graph with its statistical test, the missing follower rule and the physical rules such as power cannot exceed 1.05 V I. The symbolic part is interpretable and gives the cause, and the neural part handles the continuous context.

**Q. Why spatio-temporal?**
A. Temporal because attention runs across the last 10 steps of each device and the patterns have delays. Spatial because devices on one breaker share a supply and attend to each other, and so do devices joined by learned edges.

**Q. Where is the graph?**
A. The graph is the set of devices as nodes with two kinds of edge. Time edges are the learned patterns, for example mixer follows charger. Space edges join devices that share a breaker. The graph transformer uses these edges as its attention mask.

**Q. Is this just a standard transformer?**
A. No. Attention is restricted by a mask built from the learned graph, tokens are devices at time steps with a device embedding and the hour, and the training task is to hide a reading and predict its distribution, with the score taken from the likelihood.

### About the method

**Q. How do you know a learned pattern is not a coincidence?**
A. We shift every B event by a random amount within plus or minus 150 s, 2000 times, and recount. This keeps how often B happens and how bursty it is but breaks its alignment with A. The p value is the fraction of shuffles that give a count at least as large as the real one. Because the best delay band is chosen after looking at the data, the band search is repeated inside every shuffle, which avoids an optimistic p value.

**Q. Why correct for multiple testing?**
A. We test every ordered pair of event types, which is hundreds of pairs for 16 devices. At a level of 0.05, several dozen would pass by chance alone. Benjamini and Hochberg controls the expected share of false edges among those we keep.

**Q. What are lift, q and hits?**
A. Lift is the real count divided by the average shuffled count. A lift of 3.5 means the mixer follows the charger 3.5 times as often as random timing gives. q is the p value after correction for the number of pairs. Hits is how many times B really followed A, and we require at least 4 so that a pattern is not built on one or two events.

**Q. Why plus or minus 150 s?**
A. It is a design choice. The shift must be large enough that a shifted B no longer lines up with its A, and small enough that the rate of B at that time of day stays about the same. We did not tune it to a result and we did not run a sensitivity sweep, so say that if asked.

**Q. How do you extract events?**
A. At each sample we compare the mean power of the next three samples with the mean of the previous three. A step is declared when the difference exceeds three standard deviations of the difference and a 2 W floor. A short pulse such as a mixer burst is paired into one ON and one OFF event when the real power change and the apparent power change share a sign and their ratio lies between 0.15 and 1.05.

**Q. How does the hour model work?**
A. For each device state we count occurrences in 48 half hour bins, then smooth with a circular Gaussian of width 0.5 h so that 23:45 and 00:15 share information. A small constant is added so that no state has zero probability. The surprise of a state at an hour is minus the log of its probability.

**Q. What exactly is the transformer score?**
A. The model outputs a mean and a variance for the hidden reading. The score is half of the log of 2π times the variance plus the squared error over the variance. A kettle at 1480 W at 7 am scores about 7. The same reading at 3 am scores about 1200 because the model expects a near zero reading and a small variance. We normalise scores per device so that a noisy device does not dominate.

**Q. How are the cause rules decided? Where do 1.05 and 2 V come from?**
A. Real power cannot exceed apparent power, which is V I, so a reading above that is physically impossible and points to the meter. The extra 5 percent is a margin for measurement tolerance, which gives 1.05. A voltage 2 V away from the median of the three meters on one circuit, or one that does not change for 6 samples, is not physical on a shared supply. These are engineering thresholds and we did not tune them on the test results.

**Q. Why does a voltage drop on neighbouring sockets matter?**
A. All sockets on a circuit share one supply voltage, so V = V0 − R times the sum of the currents. A heavy load on one socket lowers V on the others. In our data the speaker socket voltage dropped about 2 V while the mixer ran, and rose by 0.8 V and 1.0 V on the charger and speaker sockets when the mixer stopped. This is what makes position on the circuit part of the context.

### About the data and evaluation

**Q. Is the generated home realistic? Why not use real anomalies?**
A. It is a benchmark with known anomalies, which a real home cannot give us, because nobody labels anomalies in a real house. We state it plainly on the poster. The claims that rest on real data are the board results and the AMPds2 stability and hour results. The generated home answers one question only: does the model find anomalies that we know are there, better than a simple per device baseline.

**Q. How did you train and test? Is there leakage?**
A. Each dataset has its own model, trained and tested inside that dataset, and nothing is merged. For the generated home we trained on 16 days, validated on 3 days and tested on the last 7 days, where the anomalies are. For AMPds2 we learned on year 1 and tested on year 2. For the hour model we scored the true joint state of four devices on year 2 after learning on year 1. Scores are normalised on clean validation data only.

**Q. Why do you not combine AMPds2 with your own data? Your notebook converts it to Indian conditions.**
A. Habits are per home, so a merged model would learn an average home that matches nobody. The notebook only rescales voltage to 230 V by the factor 230 over the mean voltage, and leaves current and power unchanged, so power no longer equals V times I and our physical rules would break. We kept the datasets separate.

**Q. 19 of 60 is only 32 percent. Is that good?**
A. At a budget of 2 false alarms per day, yes it beats the baseline at 12 of 60, but it is not a complete detector. The anomaly types it cannot see, stuck voltage, drift and missing followers, are caught by the physical rules and the pattern rule, and the three together flag more than any one. We do not claim a high absolute detection rate.

**Q. Is the z score baseline fair?**
A. It is deliberately simple and it sees each device alone. The question it answers is whether context from neighbours and the hour adds anything. A stronger baseline such as an Isolation Forest was run on the board faults, where all methods catch 67 to 70 percent. We have not run a stronger baseline on the generated home.

**Q. Why are the board detection rates all about the same?**
A. Because the three methods catch the same obvious faults and miss the same subtle ones, and all have about 22 false alarms per hour, mostly from the mixer switching on by itself. The difference is that only the physical rules also state the cause.

**Q. What is F1 and why is it low?**
A. F1 combines the share of alarms that are real faults and the share of faults caught. It is low because about 22 false alarms per hour dominate the real faults.

**Q. Are the differences significant? Where are the confidence intervals?**
A. For the hour model we computed intervals over test days, and the difference between the smooth kernel and the other two is clearly outside them. For the generated home the transformer against z score gap, 19 against 12 out of 60, is from one test set, and differences of one to three detections between ablation variants are within noise, so we do not claim them.

**Q. Your timestamps: how do you align the logs with the meter data?**
A. The cloud channel timestamps lag the action log by tens of seconds, so we do not draw logged times on the figure. The pattern learner uses event times from the meter streams only, so the offset cancels when both events come from meters.

**Q. Why 5 minute slots for AMPds2?**
A. AMPds2 is sampled every minute and has noisy states, and 5 minute slots give a stable ON and OFF state per device. The cost is that the shortest measurable delay becomes 5 minutes, which is why the strongest patterns appear at that limit.

**Q. What did you do with the whole house meter in AMPds2?**
A. It is an aggregate that contains every other device, so it would appear related to all of them. We excluded it and reran everything, and the reported numbers are after this correction.

### About the transformer (expect pressure here)

**Q. The title says graph transformer, but is it the main contribution?**
A. It is one component. The strongest findings are the learned and validated patterns and the hour model, and the cause rules. The transformer combines the context into one score and catches readings that are plausible at another time. We tested it on the generated home for detection and on AMPds2 for prediction, and the gain is modest, and we say so.

**Q. Did the graph edges help the transformer?**
A. In the generated home, differences between with and without graph edges were one to three detections out of 60, which is noise, so we do not claim the edges help. On AMPds2 the learned graph connected 88 of 120 device pairs, so the mask was almost dense, and the learned edges gave no gain over letting all devices attend. If asked, say this directly and say that a sparser, larger home is where the mask should matter.

**Q. Did you run the transformer on real data?**
A. Yes, on AMPds2 as a state predictor: hide the newest state of some devices and predict whether each is ON. Over 105,000 test slots, it gave a mean log likelihood of −0.1024 against −0.1097 for the best simple baseline, about 7 percent better, from a single run with no interval. It is not on the poster. It predicts states and does not detect anomalies, since AMPds2 has no anomaly labels.

**Q. Why do you not use the transformer on the board data?**
A. Three sockets and a few thousand samples are too little to train it. On the board we use the pattern learner and the physical rules.

### About limits and next steps

**Q. Will it work in another home or with more devices?**
A. The method is learned per home from its own data, so it does not carry over a trained model. The pair test grows with the square of the number of devices, which is fine for a house of tens of devices. We have tested one real house for 16 circuits and our own board for 3 sockets, so we cannot claim more.

**Q. How long does the system need to learn a home?**
A. On our board the charger then mixer pattern was found from 10 sessions. On AMPds2 we used a full year. We have not measured the minimum data needed and we say that as future work.

**Q. Is it real time?**
A. The scoring of one reading is a forward pass of a small model, and the pattern learning is done offline on past data. The meters report every 20 s, so a response within that interval is realistic. We have not deployed it live.

**Q. What about privacy?**
A. The data is power readings of devices, which can reveal habits. In a deployment, the learning and scoring should run locally on the home gateway so the readings do not leave the house. Our prototype uses a cloud channel only to collect the data.

**Q. What would you do next?**
A. Collect more days and more homes with the board, label real faults, evaluate on iAWE or other Indian household data, run more seeds and intervals for the transformer, and test the physical rules and the missing follower rule together in one pipeline. We would also try a stronger baseline on the generated home.

**Q. Any patents or prior systems doing this?**
A. We searched and found no patent claiming learned appliance relations with time of day context together. That was based on search snippets only, so we do not claim novelty in a legal sense.

---

## 7. Hard questions with safe answers

| If they say | Say |
|---|---|
| "Your result is from synthetic data." | "The detection comparison on the generated home is, and it is labelled that way on the poster. The board results and the AMPds2 results are measured. We used generated anomalies because real labelled anomalies do not exist at this scale." |
| "19 of 60 is low." | "Yes. The point is that at the same false alarm budget it beats the per device baseline, and the other detectors cover the types it cannot see." |
| "Your sample is tiny." | "For the board, yes, 10 sessions and 3 sockets. That is why the 79 percent replication on a real house over two years matters." |
| "Why is your F1 so low?" | "About 22 false alarms per hour, mostly the mixer switching on by itself. We report it as it is. Only the physical rules also state the cause." |
| "Did you tune on the test set?" | "No. Thresholds such as 1.05 and 2 V come from the physics, and scores are normalised on clean validation data." |
| "Why transformer at all?" | "To combine own history, neighbours and hour into one probabilistic score. Its measured benefit is modest and concentrated in wrong hour use and spikes." |
| "Is this publishable?" | "It is a working prototype with real measurements. The next step is more homes and labelled faults before a paper." |

If you do not know the answer, say: "We did not test that. Our data shows X, and that would be the next experiment." Never invent a number.

---

## 8. Delivery tips

- Stand beside the poster and point to the figure when you speak. Start at the graph with the three sessions, because it is real data and it is the easiest thing to understand.
- Say one example before each definition. Kettle at 7 am against 3 am. Charger on then mixer on after about 36 s.
- Keep the five anomaly types and the 19 against 12 comparison ready, since that is the first thing people ask.
- If someone asks for a number that is not on the poster, use the numbers sheet in section 4.
- Time yourself: 30 seconds for a passer by, 3 minutes for an interested one, and the Q&A for a researcher.
