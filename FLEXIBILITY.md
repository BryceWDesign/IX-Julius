# Changing strategies across tasks

Run `python -B -m julius flex demo`. Each task has a fresh output table. At task 7 the hidden grouping of input coordinates changes. The demo reports the initial and final strategy, where observations refuted a leading strategy, and performance on 52 unseen points. It supplies no change signal to the learner.

## Using the learner

A task is a fixed deterministic six-bit device. Use a separate stream for each collection of potentially related tasks. Task boundaries are supplied by the host. The learner never receives evaluation labels. Input is a nonempty JSON array of distinct [input, label] pairs with integer bits. Try a single task, then two tasks in a persistent store.

```powershell
python -B -m julius flex fit example-flex.json
$db = Join-Path $env:TEMP ("julius-" + [guid]::NewGuid() + ".db")
python -B run23.py $db init --budget 24
python -B run23.py $db mode consolidation
python -B -m julius flex learn $db devices first example-flex.json
python -B -m julius flex learn $db devices second example-flex-next.json
python -B -m julius flex show $db devices
```

For a completed exploration named lab with source A, use that exploration's existing database instead. From rest, run `python -B run23.py $db mode consolidation`, then `python -B -m julius flex import $db devices lab A`. Only observed pairs enter training. Provisional and checked predictions are excluded. A fresh database has no such record. Further imports of the same reference into that stream are rejected.

Each successful learn or import uses one consolidation unit. Each stream accepts at most 256 task IDs. A new ID for the same raw observations can still overweight them. The SQLite store retains IDs, import fingerprints and strategy weights. The response contains the trace and predictions, so save it outside the project if needed. Use the local database only with trusted inputs. Anchors detect stale updates and accidental corruption. They do not authenticate the user.

In Python, call `episode(rows)` in julius.flexibility. Pass the returned next_prior and next_gate as the next call's prior and gate. For a persistent store use Learner.learn with the current control anchor. The result.answers array uses binary order 000000 to 111111. Null indicates abstention. Known rows reproduce their labels. Score only unseen rows.

## Method

The learner compares 12 representations. Two use the earlier 4,524 local and 948 count rules. The other ten divide six coordinates into two unordered triples. For each division, the representation is the number of active bits in each triple. The learner constructs a new output table indexed by these counts for each task. It can use any of 65,536 tables per division without enumerating them.

For either finite library, training evidence is the fraction of compatible rules. For a division, conflicting labels in one cell eliminate the division. Otherwise evidence is 2 raised to the negative number of occupied cells. Unseen cells are equally likely to give either label. Multiplying evidence by prior weights and normalizing gives the representation mixture. The trace recomputes this from each prefix with the same starting prior, recording predictions before reading the next label.

Each task starts with 85% of the previous memory model's posterior and 15% of the initial distribution. The initial distribution splits mass equally among local, count and all grouped tables combined. A second comparison weights that memory model, a fresh fit and independent random labels by their current evidence. The next comparison retains 94% of this posterior and 6% of its starting weights (45%, 45%, 10%). This permits a previously refuted strategy to return on another task. No previous label table is carried forward.

The displayed strategy is the largest individual representation weight unless the noise component meets or exceeds it, in which case it is null. Predictions combine all components. Output 1 at or above 0.90, 0 at or below 0.10, and abstain otherwise. These are model probabilities under specified assumptions, not calibrated error guarantees. The settings are fixed research choices. The separate explore command still uses its three confirmation probes. Flex performs no additional queries and its answers do not carry those checks.

## Paired experiments

Run `python -B flexibility_audit.py` and redirect output outside the release tree. Each JSON line includes training and held-out pairs, weights and predictions for six policies. Development used seeds 42500 through 42539. The reported run uses 42600 through 42639. Each condition has 40 streams of 12 tasks with 12 observations and 52 unobserved inputs per task. All methods receive identical observations. No test feedback is carried forward.

Results below give correct / wrong / withheld out of 24,960 unseen labels per condition. Reset uses the same learner but discards both kinds of memory between tasks. Ungated carries representation weights alone. The raw output also includes the previous library's provisional unanimity, a single prior leader locked for that task and the cold representation mixture without a noise model.

| Condition | Reset | Ungated | Adaptive |
|---|---|---|---|
| Repeated grouping | 6899 / 531 / 17530 | 13638 / 63 / 11259 | 13153 / 58 / 11749 |
| Group changes at task 7 | 6884 / 429 / 17647 | 12943 / 223 / 11794 | 12378 / 201 / 12381 |
| Random grouping per task | 6676 / 506 / 17778 | 10088 / 1187 / 13685 | 8053 / 646 / 16261 |
| Three-input tables | 9079 / 117 / 15764 | 12418 / 94 / 12448 | 11866 / 79 / 13015 |
| Counts over 4 to 6 inputs | 12714 / 46 / 12200 | 17952 / 62 / 6946 | 17468 / 60 / 7432 |
| Unfamiliar weighted comparison | 5119 / 1365 / 18476 | 8022 / 2711 / 14227 | 3952 / 1046 / 19962 |
| Random labels | 2266 / 2215 / 20479 | 4577 / 4604 / 15779 | 347 / 346 / 24267 |

History can hurt. On the first changed task, adaptive produced 642 correct and 131 wrong against reset's 540 correct and 29 wrong. On the next task the respective figures were 1054 / 12 and 570 / 33. The adaptive learner made no errors on tasks 9 through 12 in that condition but withheld many predictions. Shuffled groups still produced more errors than reset. Random labels remained at chance among answered cases. On the unfamiliar comparison it withheld about 80% and got 1046 of 4998 attempts wrong. The earlier library also made zero errors on native and count cases at lower coverage.

These experiments test adaptation within a finite family on synthetic inputs. There is no automatic detection of task boundaries, arbitrary representation invention, natural-language understanding or demonstration of general intelligence. The main coordinator, neural population and bundled engines are unchanged.
