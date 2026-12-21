# IX-Julius | Study 13
## Representational reconstruction | 20 December 2026

**Decision**

Julius recovered the shared hidden feature in all 20 synthetic suites, up to complement. On related tasks it answered 845 of 960 targets correctly. Removing the representation reduced that count to 266. Restoring it returned the original predictions exactly. The frozen representation tied a search that reconsidered all prior and current training examples. It failed completely on two changes of task structure. Keep reuse experimental.

The result demonstrates selection and transfer within a supplied finite language. The generator deliberately uses a feature expressible in that language. No new primitive was invented. Zero supplied every released answer in the main transfer comparison. There is no evidence here of an accuracy gain from combining the two parent engines.

### What Julius learned

For each suite the host reserved 16 of 64 six-bit inputs before any tasks were generated. No training or audit row in the suite used those 16 inputs. Three earlier tasks shared an unlabelled feature, each combining it with a different input. Each source task provided 28 training and four audit examples. The unmodified Zero width-two table learner admitted none of the 60 source tasks. Vincent passed its audit on 43. The trigger specifically monitors Zero's difficulty.

After at least two Zero admission failures, Julius can replace one coordinate with that coordinate XOR a Boolean function of two other coordinates. Each change undoes itself when applied twice. The 331 options include identity. Julius searches for a change that makes a two-coordinate table fit each source task. It minimizes the number of tasks with errors, then the total errors. The search uses training labels alone for ranking. The implementation computes the ranking in all suites but enables a change only when the trigger and improvement requirements are met.

In seed 131000, Julius selected coordinate 1 XOR (coordinate 4 AND coordinate 5), using zero-based indices. It kept the other five coordinates unchanged. This made a useful relation available as one input to a learner limited to two inputs per table. No raw input information was lost.

### Main transfer results

After freezing the representation, each new task received 12 training and four audit examples. The 60 related tasks combined the same hidden feature with new contexts using XOR, AND or OR. For each method, Zero and Vincent each fitted once per target task. If just one reader answered, Julius used its answer. Explicit disagreement caused abstention. Strict agreement alone would have withheld all 960 answers.

| Method | Correct | Wrong | Withheld | Loss |
| --- | ---: | ---: | ---: | ---: |
| Frozen source representation | 845 | 3 | 112 | 130 |
| Pooled search over all four cohorts | 845 | 3 | 112 | 130 |
| Current task search only | 521 | 39 | 400 | 634 |
| Raw inputs | 266 | 6 | 688 | 724 |
| Fixed conjunction edit | 184 | 8 | 768 | 816 |
| Unrelated source edit | 154 | 6 | 800 | 836 |
| Optimized raw decision tree | 384 | 64 | 512 | 896 |
| Remove representation | 266 | 6 | 688 | 724 |
| Restore representation | 845 | 3 | 112 | 130 |

The score charges six units per error and one per withheld answer. The main criterion passed overall and with every single suite omitted. Ties with pooled search survived every omission. The sham source came from the next seed in cyclic order. Its selected code coincided with the intended code in one of 20 suites. All suites were retained. Rows share task inputs and are not independent samples.

The 331-map ceiling was common to the searches. Each map has 15 two-coordinate partitions. Across 20 suites and all five transfer tasks per suite, including shifts, prior training evaluated 297,900 logical partition scores once. Current-only search required 496,500, and pooled search required 1,986,000. These counts exclude native fits and can differ from actual executions due to caching. The methods have different access to prior examples. No timing advantage was tested.

### Failure under changed structure

On a raw XOR that needed the original coordinate and a separate task built around a different hidden feature, unconditional reuse withheld all 640 answers. Searching from scratch on those tasks produced 499 correct answers, 13 errors and 128 abstentions. The original representation remains invertible. The failure comes from the bounded readers' difficulty using the new coordinates.

### Fresh follow-up

After observing the shift failure, I tested an optional fallback on ten new suites. It checks whether raw inputs fit the current training set perfectly, then whether the transferred edit fits. If neither does, it searches the current task. It selects once before the audit and has no audit retries. The implementation calculates the full current search scores, so this fallback provides no demonstrated search savings.

| Training rows | Tasks | Method | Correct | Wrong | Withheld |
| ---: | --- | --- | ---: | ---: | ---: |
| 12 | Related | Unconditional reuse | 468 | 12 | 0 |
| 12 | Related | Fallback | 452 | 12 | 16 |
| 12 | Changed | Unconditional reuse | 0 | 0 | 320 |
| 12 | Changed | Fallback | 256 | 0 | 64 |
| 32 | Related | Fallback | 480 | 0 | 0 |
| 32 | Changed | Fallback | 320 | 0 | 0 |

On changed tasks, the fallback tied current-only search at both budgets. With 32 training rows, current-only search also solved every related target. Vincent confirmed 54 of the fallback's 480 related answers and 10 of its 320 changed-task answers. Zero already answered all of them. The follow-up uses the same task generator. It cannot show broad generalization.

### Reproduction

From the extracted directory, run the offline verification with standard-library Python.

```powershell
python -B verify13.py
```

For fresh native execution, supply the unchanged parent archives. Adjust the paths as needed.

```powershell
python -B verify13.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

Offline mode verifies manifests, recomputes each training score with direct cell counts, checks selection and ablations, and reconstructs all scores from archived parent outputs. Live mode additionally checks the pinned parent ZIPs and runs their trusted code. Linux Python 3.12.16 and 3.13.5 produced matching decoded results with reversed execution order. Windows and GitHub Actions remain unverified.

- julius/reconstruct.py contains the reversible transformations, ranking and removal and restoration logic. julius/reuse.py contains the optional fallback. test_reconstruct.py includes an exhaustive bijection check.
- PROTOCOL13.md and freeze13.sha256 record the primary design. worlds13.py generates tasks. study13.py generates live13.gz and reverse13.gz. score13.py produces summary13.json with per-reader results and omitted-seed comparisons.
- FOLLOWUP13.md and followup13.sha256 cover the later check. transfer13.py generates fresh13.gz, revfresh13.gz and fresh13.json. Compressed files contain JSON. Local digests provide no external timestamp.
- history/study12 preserves the previous guide, manifest and fresh replay log. The Study 12 ZIP SHA-256 was dea2911f7f1de432ce4bbb66bc45bea782b724f49e9ce78e3fb0f52d04837028.

