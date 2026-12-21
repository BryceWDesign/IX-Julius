# IX-Julius | Study 18
## Choosing observations to challenge shared predictions

**Decision. Keep active inquiry experimental.** With four observations, Julius answered 1,004 of 1,152 predictions correctly in the three supported worlds and withheld 148. The random and three-coordinate coverage policies each answered 288 correctly and withheld 864. All three used the same hypothesis set. Under a fourth law outside that set, targeted inquiry made 217 errors. The promotion criterion failed. This checkpoint leaves the voting default unchanged.

### What Julius does

The host supplies six-bit examples, a pool of inputs it can label and a separate list of scored inputs. Julius fits a unique two-coordinate XOR to the visible data. If no unique base exists, initialization raises a contract error. It considers 901 possible exception masks including the empty set. A nonempty mask requires two parity constraints on disjoint pairs and optionally one literal on a remaining coordinate. Only masks consistent with visible examples survive.

At each step the split policy chooses the available input that most evenly divides surviving explanations by predicted value. The host returns one label. Julius eliminates incompatible explanations and repeats, using at most four labels. If the surviving explanations unanimously imply a correction, Julius flips a screened native prediction matching the base. It withholds when the models disagree, none survive, or the parents give no matching answer. The direct control applies the same correction to the inferred base without calling either parent. It reproduced every joint prediction in both studies. There is no evidence of a parent combination advantage here.

### Main evaluation

Each of 32 fresh seeds defines four worlds indistinguishable on 40 visible examples. Zero and Vincent receive 28 training examples and four audit examples. Study 17 screening uses eight more. The native readers predict the entire hidden region before any inquiry. Twelve hidden inputs are scored and never probed. Open pools contain eight ordinary unseen points and four points from the hidden region. Blocked pools contain only the eight ordinary points. The learner receives neither membership flags nor the true law. Probe answers come from a trusted synthetic evaluator. The host deliberately gives the learner an informative training distribution and a restricted family of explanations.

| Hidden law | Previous screened errors | Split correct | Split wrong | Split withheld | Seeds detecting change |
|---|---:|---:|---:|---:|---:|
| Unchanged | 0 | 340 | 0 | 44 | 0/32 |
| Flip entire region | 384 | 340 | 0 | 44 | 32/32 |
| Flip one literal-defined half | 194 | 324 | 0 | 60 | 29/32 |
| Flip parity-defined half | 199 | 155 | 217 | 12 | 21/32 |

The readers initially agreed on 26 of the 384 positions per world. In the full flip world all 26 shared responses were wrong. Active inquiry left zero wrong answers there. In the parity world it made errors on 18 shared positions versus 17 before inquiry. Detecting a change does not guarantee the right correction.

| Probe budget | Split correct | Random correct | Three-coordinate coverage correct |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 213 | 60 | 54 |
| 2 | 692 | 114 | 105 |
| 3 | 1,004 | 171 | 171 |
| 4 | 1,004 | 288 | 288 |

The budget table covers the three supported laws. Zero probes refers to the new consensus rule, which initially withholds all answers. Errors cost six units and abstentions cost one. The four-probe loss advantage of 716 over each sampling control stayed at least 680 after removing any seed. On parity, the split policy lost 1,314 versus 555 for either control. In blocked mode every policy withheld all 1,536 predictions across the four worlds. These are correlated outcomes across paired worlds. Each random baseline uses one seeded order per suite.

### Exploratory follow-up

After seeing the parity failure, I extended the model to 2,461 distinct masks. It allows any truth table over the two remaining coordinates within a region. I repeated the study on 32 new seeds and added a different exception tied to a constrained coordinate. Each entry below gives correct / wrong / withheld out of 384, after four probes.

| World | Original split | Broader split | Broader random | Broader four-coordinate coverage |
|---|---:|---:|---:|---:|
| Unchanged | 352 / 0 / 32 | 84 / 0 / 300 | 7 / 0 / 377 | 70 / 0 / 314 |
| Entire region | 352 / 0 / 32 | 252 / 0 / 132 | 69 / 0 / 315 | 203 / 0 / 181 |
| Literal half | 336 / 0 / 48 | 207 / 0 / 177 | 56 / 0 / 328 | 168 / 0 / 216 |
| Parity half | 147 / 201 / 36 | 181 / 0 / 203 | 35 / 0 / 349 | 135 / 0 / 249 |
| Constrained coordinate | 116 / 172 / 96 | 139 / 134 / 111 | 36 / 35 / 313 | 115 / 108 / 161 |

The broader model removed parity errors at a substantial cost in ordinary coverage. The new exception still fooled it. Both grammars are human-specified. Julius chooses observations and updates beliefs autonomously within those assumptions. This work leaves general self-validation, autonomous computational expansion and AGI open.

### Reproduction

From the extracted directory, run the offline verifier.

```powershell
python -B verify18.py
```

To repeat native inference, supply the pinned trusted parent archives separately.

```powershell
python -B verify18.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The verifier checks manifests, reverse-order records, observation traces, input boundaries, paired decisions before evidence diverges, summaries and 189 tests. Native mode also reruns the main and exploratory studies. Linux Python 3.12.16 and 3.13.5 matched on decoded records. Windows and GitHub Actions remain untested.

- PROTOCOL18.md and FOLLOWUP18.md separate the primary design from the later experiment. Local hashes establish file consistency without external timestamps.
- worlds18.py provides the evaluator. julius/investigate.py implements the inquiry procedure. native18.py calls the parent readers. score18.py reconstructs the traces and scores. fresh18.py implements the broader study.
- summary18.json contains all budgets. traces18.gz contains decisions. fresh18.json and fresh18.gz retain exploratory outcomes and traces. The previous README, inventory and retest are in history/study17. Study 17 ZIP SHA-256 was 4685e7cf196dd3f2e7b4a0523ec98dfaa3313a7fd7062c5f03dc6d727073c629.
- The inherited arc17.zip contains François Chollet's public ARC evaluation data with its own Apache 2.0 license. Study 18 uses synthetic inputs only.

