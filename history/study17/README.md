# IX-Julius | Study 17
## Evaluating disagreement and shared errors

**Decision. Keep the existing voting default.** Screening each reader with additional examples helped on the synthetic benchmark. It cost more than prior voting on the grid benchmark. The replacement criterion required a win on both. The new methods remain available in julius/referee.py.

### Evaluation boundaries

The original Study 16 induction procedure and native adapters are unchanged. The new task generator imports no solver code. Training and audit points exclude every calibration and test point. Both native readers predict all 24 query points before scoring. Only the first eight labels can influence arbitration. The final 16 determine the outcome. A second cost implementation checks the results. The same project designed the synthetic tasks, grid conversion and scoring. This is an internal evaluation with a separately implemented generator and some externally authored data. No outside evaluator certified it.

Every target fit receives 20 training and four audit labels. Baseline voting keeps a lone answer, accepts agreement and withholds on conflict. A reader qualifies when it answers at least two of eight extra calibration examples and makes no errors there. Conflict resolution uses the sole qualified reader on a disagreement. Screening applies that qualification to every answer. Compare against each reader with and without calibration, fixed priorities and a direct table given the inferred operation. A wrong answer costs six and a withheld answer costs one. Counts below are predictions, with multiple correlated results per seed or grid.

### Synthetic evaluation

| Method | Correct | Wrong | Withheld | Loss |
|---|---:|---:|---:|---:|
| Previous voting | 1,919 | 269 | 2,164 | 3,778 |
| Resolve conflicts only | 1,923 | 269 | 2,160 | 3,774 |
| Screen both | 1,856 | 0 | 2,496 | 2,496 |
| Zero alone with Study 16 selection | 1,827 | 269 | 2,256 | 3,870 |
| Vincent alone | 202 | 4 | 4,146 | 4,170 |
| Screened Zero | 1,760 | 0 | 2,592 | 2,592 |
| Screened Vincent | 190 | 0 | 4,162 | 4,162 |
| Screened direct table | 1,760 | 0 | 2,592 | 2,592 |

Only four disagreements occurred. Zero won all four. Giving Zero unconditional priority matched conflict resolution here. Screening beat screened Zero by 96 correct answers, with a minimum loss advantage of 15 after dropping any one seed. It withheld 57.4% of all synthetic predictions. The apparent reduction in errors depends heavily on the alias family, where two inputs agree during training and audit but differ during calibration and testing. This family accounts for 256 of 269 previous voting mistakes. Excluding it leaves a loss of 2,242 for previous voting and 2,240 for screening.

| Source family | Exact learned features / 16 | Screened correct | Screened withheld |
|---|---:|---:|---:|
| Majority threshold | 15 | 429 | 339 |
| Conditional switch | 15 | 477 | 291 |
| Exactly two of four | 10 | 333 | 435 |
| AND and OR gates | 0 | 44 | 724 |
| Sparse threshold | 10 | 317 | 451 |
| Aliased inputs | 16 | 256 | 256 |

All 66 admitted features matched the underlying function on the complete six-bit domain. Gated sources remained unsolved by the feature learner. Several families share the same threshold function, and the alias targets test raw inputs independently of that function. These are 96 related suites across 16 seeds. Each has three source tasks with 28 training examples each (12 in sparse) and four audit labels each. The operation is selected before target fitting.

### Public grid diagnostic

| Method | Correct | Wrong | Withheld | Loss |
|---|---:|---:|---:|---:|
| Copy input center | 694 | 122 | 0 | 732 |
| Previous voting or Zero | 403 | 13 | 400 | 478 |
| Screened voting or screened Zero | 358 | 10 | 448 | 508 |
| Vincent | 0 | 0 | 816 | 816 |

The task predicts whether one output cell is nonzero. The input consists of six binary occupancy bits at center, north, south, west, east and southeast. Outside the grid counts as zero. First occurrences represent each pattern. The test reserves 16 different patterns per qualifying grid, preferring patterns absent in demonstrations, and excludes them from the 32 labeled demonstration patterns. Eligibility requires equal input and output dimensions within each pair. Of 400 public evaluation tasks, 51 qualified. No synthetic sources or derived operations were used here.

In 37 qualifying tasks at least one pattern in the demonstrations had conflicting output labels. Color, position and global structure are lost. The cheap center baseline gave the most correct answers and many more errors. Screening gave up 45 correct predictions to prevent three errors. Neither new rule qualified for promotion. This is a derived local diagnostic, not a count of solved ARC puzzles.

The unchanged arc17.zip comes from the pinned IX-Vincent research archive. It contains the public ARC-AGI evaluation data by François Chollet, upstream commit 399030444e0ab0cc8b4e199870fb20b863846f34, and its own Apache 2.0 LICENSE. See https://github.com/fchollet/ARC-AGI for the original project.

### Can two readers agree and still be wrong?

In the primary synthetic test all 106 shared answers were correct. The inverted-label stress test changes every final answer without changing observable examples. Its costs are included under inverted_loss in summary17.json.

A separate structured diagnostic uses 32 fresh seeds. After permuting six coordinates, the base law is XOR of the first two. The alternative law flips it only when the third and fourth bits match and the fifth and sixth bits match. This hides exactly 16 points per seed. The two worlds give identical visible evidence. Both runs use the same saved predictions for the paired worlds.

- With 20 training examples Vincent failed every audit. Screened voting answered all 512 using Zero. All were correct under the base law and all wrong under the changed law. Pairwise input coverage admitted all 512. Three-way coverage admitted 468.
- The exploratory repeat used all 48 visible inputs per seed, split into 36 training, four audit and eight calibration examples. Every query passed three-way coverage. Zero and Vincent agreed on 192 answers, all incorrect in the changed world. Screened voting still answered all 512.

No procedure seeing only this evidence can distinguish the paired laws with certainty. Agreement, additional examples from the same region and low-order coverage cannot establish independent validation. These constructed counterexamples measure a failure mode, not its real-world frequency.

### Reproduce

Run from the extracted folder with Python 3.12 or 3.13.

```powershell
python -B verify17.py
```

For a fresh run of both native engines, provide the trusted, pinned ZIPs separately.

```powershell
python -B verify17.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The offline verifier checks manifests, regenerates the evaluation cases, repeats feature selection and arbitration, recomputes outcomes from stored predictions and runs 178 tests. The native mode additionally repeats the three inference runs. Forward and reverse execution matched after decoding on Linux Python 3.12.16 and 3.13.5. Windows and GitHub Actions remain unverified.

PROTOCOL17.md, FOLLOWUP17.md and DENSE17.md distinguish the main design from the two diagnostics. Local hashes provide integrity checks without an independent timestamp. summary17.json includes per-unit losses, policy comparisons and leave-one-out margins. blind17.json and dense17.json contain the paired-law outcomes. Detailed records are stored in the corresponding gzip files. history/study16 retains the previous README, inventory and fresh retest log. The Study 16 ZIP digest was ea4cc51998a18b936703837940a24f36352ffc88a45f9ed51a47c120666c13b8.

