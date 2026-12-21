# IX-Julius | Study 19
## Challenging proposed corrections before acceptance

**Decision. Retain the existing defaults.** Julius can now freeze a proposal, seek a counterexample and withdraw the batch when a check contradicts it. One targeted check prevented 613 errors but also removed 491 correct answers. The primary method failed the promotion criterion. The strongest follow-up score came from updating a competing model with the final observation.

### Primary study

The evaluator creates eight paired six-bit worlds for each of 48 new seeds. The visible data share an XOR law. Two hidden parity constraints define a region of 16 inputs. Within that region the answer may stay unchanged, always flip, or flip according to a literal, parity, a constrained coordinate, the XOR of two constrained coordinates, a three-bit conjunction or an irregular six-point set. These cases deliberately stress assumptions. Frequencies are experimental choices.

Zero and Vincent receive 28 training examples and four audit examples. Study 17 screening uses eight calibration examples. Native predictions are frozen before inquiry. The open pool contains eight unused ordinary inputs and eight from the hidden region in shuffled order. The remaining eight hidden points are reserved for scoring. A blocked run offers only ordinary inputs. The host provides the labels of requested probes. No scored point can be selected.

After three Study 18 split observations, Julius freezes predictions where its surviving rules agree. An independent set of candidate rules in the same program considers whole regions, literals and two-coordinate parity restrictions. Each rival gets weight equal to the number of answered target positions where it disputes the proposed result. Julius selects the check that would contradict the greatest total rival weight if its forecast were confirmed. A single contradiction withdraws the entire batch. Uncertain forecasts cannot veto. Validation labels filter rivals for subsequent check selection while the original proposal stays fixed.

Each error costs six, each withheld prediction costs one and correct answers cost zero. Lower loss is better. Counts use 3,072 paired predictions per method. Three-probe drafts are a reference. All other active methods receive the indicated total budget, including probes after a veto.

| Method | Probes | Correct | Wrong | Withheld | Loss |
|---|---:|---:|---:|---:|---:|
| Frozen draft | 3 | 2,026 | 934 | 112 | 5,716 |
| Uniform random check | 4 | 1,951 | 841 | 280 | 5,326 |
| Random within inferred region | 4 | 1,632 | 496 | 944 | 3,920 |
| Continue original search | 4 | 1,951 | 841 | 280 | 5,326 |
| Targeted challenge | 4 | 1,535 | 321 | 1,216 | 3,142 |
| Direct rival consensus | 4 | 1,192 | 186 | 1,694 | 2,810 |
| Always withhold | 0 | 0 | 0 | 3,072 | 3,072 |
| Uniform random checks | 6 | 1,752 | 624 | 696 | 4,440 |
| Random within inferred region | 6 | 1,336 | 104 | 1,632 | 2,256 |
| Continue original search | 6 | 1,752 | 624 | 696 | 4,440 |
| Targeted challenge | 6 | 1,379 | 133 | 1,560 | 2,358 |
| Direct rival consensus | 6 | 2,714 | 326 | 32 | 1,988 |

The four-probe challenge beat both random policies even after omitting any one seed. It lost to direct rival consensus by 332 loss units and to withholding everything by 70. The six-probe challenge lost to region-restricted random checks. Removing the two parents and using the inferred base directly reproduced the targeted predictions. Blocked trials withheld all 3,072 predictions under both challenge budgets.

### Follow-up on 48 fresh seeds

After the primary run, I tested whether the direct rival approach could benefit from a reserved check. Three original probes and two rival splits establish a five-probe forecast. The sixth check seeks an unused point in the inferred region where surviving rivals agree. The confirmation policy withholds the batch if no such point exists or if the observation contradicts the forecast. A matched control refits on that same input. A separate control continues rival splitting instead. Each variant has its own observation allowance.

| Method | Correct | Wrong | Withheld | Loss |
|---|---:|---:|---:|---:|
| Five-probe draft | 2,236 | 283 | 553 | 2,251 |
| Uniform sixth check | 2,199 | 273 | 600 | 2,238 |
| Continue rival splitting | 2,711 | 329 | 32 | 2,006 |
| Reserved regional check | 2,015 | 125 | 932 | 1,682 |
| Refit on the same sixth input | 2,083 | 129 | 860 | 1,634 |

Of 384 batches, 320 passed the regional check, 48 contradicted it and 16 lacked a usable check. The reserved policy removed 158 wrong and 221 correct answers from the draft. Refitting restored 68 correct answers at the cost of four extra errors. The native-gated confirmation and direct confirmation tied. All 125 remaining confirmation errors came from two laws, 66 from rare conjunctions and 59 from irregular changes. No general guarantee of independent validation follows from a clean check.

### Verification

From the extracted folder run the offline verification with Python 3.12 or 3.13.

```powershell
python -B verify19.py
```

To repeat native inference supply the two pinned parent archives separately.

```powershell
python -B verify19.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The verifier checks manifests, decoded reverse-order records, decision replays, probe budgets, target exclusion, frozen outputs, matched observation histories and 200 tests. Fresh native runs reproduced both studies. Linux Python 3.12.16 and 3.13.5 matched. Windows and GitHub Actions remain unverified.

- PROTOCOL19.md and FOLLOWUP19.md distinguish the primary design from the exploratory study. Local digests establish file consistency without external timestamps.
- julius/challenger.py contains the proposal and validation logic. worlds19.py supplies the tasks. native19.py and score19.py generate primary evidence. fresh19.py contains the exploratory procedures.
- summary19.json and fresh19.json contain outcomes by law. Compressed records preserve native outputs and traces. history/study18 contains the prior guide, manifest and retest log. The Study 18 archive digest was 713056e6fefa8a8246b1a844fb56da3f6b79cb1fb9e72bc2ac23720f00a5e191.
- The inherited arc17.zip contains François Chollet's public ARC evaluation data and its Apache 2.0 license. No ARC scores were generated this study.

