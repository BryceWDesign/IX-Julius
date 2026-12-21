# IX-Julius | Study 16
## Learning a shared Boolean operation | 20 December 2026

Julius recovered a hidden four-input feature in 16 of 16 main suites. The learned feature let Zero's two-input table express all 32 target laws in principle. Zero actually accepted 31 fits. A separate evaluator read those 31 saved tables and checked each against its law on every one of the 64 possible inputs. All matched.

Keep this extension experimental. The evidence supports a useful learned operation within a host-defined grammar. It leaves open the larger questions of autonomous computational expansion and AGI. 

### What changed

Three source tasks each give 28 training examples and four audit examples. Each combines the same hidden bit with a different unknown input using XOR. Julius first tries the Study 15 direct selector. If it fails, Julius tests all 216 assignments of inputs to tasks, reverses the XORs and searches for a consistent table on up to four input columns. It requires observations for every cell, a single distinct function among complete candidates and a perfect source audit. The feature itself has no training labels. The host supplies the grouping, operators, bounds, training labels and audit labels. The trigger can miss useful alternatives.

Julius fixes the operation before Zero sees the target examples. Zero receives the six original bits plus a three-bit slot containing the learned feature and two zeros. Vincent receives the original six bits. Each target provides 20 training and four audit examples. The same 16 input points are withheld from every source and target in a suite. Scores count predictions across two tasks per seed. These are paired observations, not 512 independent worlds.

### What the previous readout cannot express

Every reversible change permutes the 64 inputs. For any two distinct output coordinates, each bit pair occurs 16 times. A total binary table on those coordinates can produce only 0, 16, 32, 48 or 64 ones. Fewer coordinates obey the same restriction. If the hidden four-bit table has k positive entries, its AND and OR with independent inputs have 2k and 32 + 2k positives respectively. Here k is 5, 7, 9 or 11. None of the 32 target counts is divisible by 16.

This proof applies to a complete two-bit readout after a reversible six-bit transformation of any depth. It does not constrain arbitrary trees, wider tables or the entire parent systems. A 64-entry lookup table can reproduce the learned operation exactly.

### Primary results

Combined voting accepts a lone answer and withholds on disagreement. Errors cost six units and abstentions cost one.

| Method with Vincent | Correct | Wrong | Withheld | Loss |
|---|---:|---:|---:|---:|
| Learned operation | 489 | 0 | 23 | 23 |
| Direct table given the same feature | 489 | 0 | 23 | 23 |
| Raw inputs | 19 | 7 | 486 | 528 |
| Study 15 direct selector | 19 | 7 | 486 | 528 |
| Unrelated feature from next seed | 19 | 7 | 486 | 528 |
| Optimized raw tree | 203 | 51 | 258 | 564 |
| Target-only projection up to five inputs | 50 | 13 | 449 | 527 |

The gain survived dropping each seed in turn against the five specified controls. Removal reproduced the previous selector. Restoration and compiled lookup reproduced the extension. A direct table given the feature tied Julius, so the gain is attributable to the information supplied by the feature. Zero with the feature alone answered 496 correctly and withheld 16. Vincent alone gave 19 correct and seven wrong answers. Disagreement suppressed seven correct Zero answers. This experiment gives no evidence for a voting advantage.

Across the main suites, Julius checked 15,888 legacy paths, 3,456 context assignments and 896 projections. Zero checked 1,440 target candidates with the feature versus 672 for the legacy approach. The direct same-feature control checked 718 subsets. These counts measure different kinds of work. The raw baselines have no source-derived feature and compute budgets differ.

All 16 familiar suites retained existing operations and solved 512 of 512 regular targets. On an unrelated XOR target these retained transformations withheld all 256 answers. Novel suites solved 256 of 256 on that shift. Unrelated sources and a flipped source audit each prevented all 16 admissions. In both cases Vincent still made seven errors. Declining a feature does not ensure safe predictions.

### Follow-up on ten fresh seeds

Each pair of procedures saw identical targets. Recovery counts require exact agreement on all 64 feature values. Each outcome triple lists correct, wrong and withheld out of 320. The broader procedure always searches and permits a different operator and context per task. This changes both the grammar and the trigger.

| Source format | Original recovery | Original outcomes | Broader recovery | Broader outcomes |
|---|---:|---:|---:|---:|
| XOR only | 9/10 | 283 / 5 / 32 | 8/10 | 267 / 5 / 48 |
| XOR, OR, AND | 0/10 | 14 / 2 / 304 | 3/10 | 110 / 2 / 208 |
| AND, OR, AND | 0/10 | 14 / 2 / 304 | 0/10 | 14 / 2 / 304 |
| Mixed with 12 training rows per source | 0/10 | 44 / 4 / 272 | 0/10 | 14 / 2 / 304 |

The broader grammar helped on mixed sources but reduced XOR recovery. Neither procedure solved the gated-only or sparse feature problem. Inverting just the withheld labels makes every previously correct binary prediction wrong while leaving all evidence unchanged. This counterfactual shows why even a perfect audit cannot rule out hidden exceptions.

### Reproduction

From the extracted directory, run the offline check with Python 3.12 or 3.13.

```powershell
python -B verify16.py
```

For fresh native inference, supply the two trusted parent archives separately. Their pinned digests are checked before execution.

```powershell
python -B verify16.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The offline check verifies manifests, reruns induction and scoring, compares decoded forward and reverse records, checks the 31 tables and runs 167 tests. The main reverse file stores jobs in reverse order. The scorer restores forward order before comparison. The follow-up writer already normalizes order. Linux Python 3.12.16 and 3.13.5 matched. Windows and GitHub Actions remain untested.

- PROTOCOL16.md and FOLLOWUP16.md describe the separate designs. Local hashes provide integrity checks without external timestamps.
- julius/operation.py and julius/mixed.py implement the two learners. worlds16.py generates the suites. study16.py calls the parent engines. score16.py and fresh16.py generate summary16.json and fresh16.json. The four compressed records retain individual results.
- history/study15 contains the previous guide, manifest and retest log. The Study 15 archive SHA-256 was 185db687cceaba8c579c9fb4fc9e4eaf3eb0afae125b5d0867827e126eaa7b36.

