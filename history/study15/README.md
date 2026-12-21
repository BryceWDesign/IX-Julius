# IX-Julius | Study 15
## Choosing when to extend a representation | 20 December 2026

**Decision**

The selector passed the ordered comparison. Without a depth label it chose zero, one, two or three reversible edits. It answered 1,344 of 1,536 held-out targets correctly, withheld 192 and made no errors. Shuffling the same tasks reduced correct answers to 1,029 and introduced seven errors. Keep the selector experimental. A separate test showed that relying on an irrelevant source can be worse than using raw inputs.

The host still defines the six-bit language, the catalog of 331 choices per search, groups of three related training tasks, and a three-edit maximum. Julius decides which available operations to combine. The experiment does not establish invention of new primitives, unbounded expansion or AGI.

### What changed

A selector maintains up to six programs, each a short sequence of reversible changes to input bits. For each new episode, it scores remembered programs and tries the original coordinates and all single edits. If none perfectly fits the three training tasks, it can search from a remembered program or develop a new one. After up to three searches, it falls back to raw inputs if no exact fit was found. A fallback does not erase useful history.

The selector sees three sets of 28 examples. It does not receive a task name, episode number, desired depth, target training examples or evaluation labels. Each path is scored using the best two-coordinate table for each source task. A receipt records the previous state, source digest, search decisions, chosen edits and resulting memory. The native readers then fit on 20 target training examples with four audit points. No retry follows an audit. Zero and Vincent use the same representation. Either can answer alone. A disagreement withholds the answer.

### Main experiment

Each of 12 fresh suites has eight episodes. A fixed set of 16 input points per suite stays outside every training and audit cohort. The tasks are synthetic and share inputs across episodes. Ordered and shuffled results use the same underlying problems with separate memory. Each loss charges six units per error and one per withheld answer.

| Ordered strategy | Correct | Wrong | Withheld | Loss | Path scores |
| --- | ---: | ---: | ---: | ---: | ---: |
| Adaptive memory | 1,344 | 0 | 192 | 192 | 45,870 |
| Last program only | 1,245 | 3 | 288 | 306 | 55,680 |
| Direct search without memory | 893 | 9 | 634 | 688 | 63,552 |
| Reuse without extension | 893 | 9 | 634 | 688 | 31,884 |
| Single edit search | 893 | 9 | 634 | 688 | 31,776 |
| Raw input table | 695 | 15 | 826 | 916 | 0 |
| Optimized raw tree | 983 | 86 | 467 | 983 | 0 |

The raw controls do not search representations. Their native fitting work is excluded from this column. Each path score represents 45 table partition checks. All selectors have a common ceiling of 999 path scores per episode. Direct search uses up to 993, with no memory checks. The adaptive peak was 996. Logical work includes repeated checks even when cached. No CPU speedup is claimed. Compiling each selected program into a 64-row table reproduced every native result, so the edits need not remain separate at runtime.

The ordered loss advantage survived removing any one seed. Direct search and the one-edit control produced identical totals because direct search failed to find any exact deeper programs. The best-first search explores a small fraction of possible compositions. These results do not demonstrate that a better direct algorithm would fail.

| Ordered episode | Action across 12 suites | Correct | Withheld |
| --- | --- | ---: | ---: |
| Raw starting task | 12 raw | 192 | 0 |
| First feature | 12 new | 192 | 0 |
| Second feature | 12 extensions | 192 | 0 |
| Third feature | 6 extensions, 6 fallbacks | 96 | 96 |
| Unrelated feature | 12 new | 192 | 0 |
| Return to second | 12 reuses | 192 | 0 |
| Return to third | 6 reuses, 6 fallbacks | 96 | 96 |
| Raw reset | 12 raw | 192 | 0 |

The intended hidden feature appeared among transformed coordinates, up to complement, in 84 of 96 ordered episodes and 59 of 96 shuffled episodes. Only two shuffled episodes used a three-step program. The shuffled selector still beat direct search by 146 loss units. Its margin over one-entry memory was 34 and reached a tie when a particular seed was omitted.

Zero supplied all 1,344 correct adaptive answers in the ordered sample. In shuffled order, Zero provided 992 correct answers. Vincent added 37 correct and seven incorrect answers. There were no overlapping releases. Requiring both readers to agree would have withheld every answer in both runs.

### Fresh follow-up

After seeing the depth-three failures, I tested a different priority rule on ten fresh suites. It first tries the most recently successful distinct prefixes. Both the new rule and its memory-free control are capped at exactly 993 path scores per episode. Neither scores the memory separately. The new rule chose a three-edit path on all 20 ordered third-feature episodes. Ordered search used 43,030 path scores versus 52,960 for its direct control and 36,576 for the original adaptive selector.

| Condition | Method | Correct | Wrong | Withheld | Loss |
| --- | --- | ---: | ---: | ---: | ---: |
| Ordered | Recent prefixes | 1,248 | 0 | 32 | 32 |
| Ordered | Original selector | 1,152 | 0 | 128 | 128 |
| Ordered | Direct search | 683 | 5 | 592 | 622 |
| Shuffled | Recent prefixes | 928 | 0 | 352 | 352 |
| Shuffled | Original selector | 880 | 0 | 400 | 400 |
| Shuffled | Direct search | 683 | 5 | 592 | 622 |
| Mismatched | Recent prefixes | 257 | 5 | 1,018 | 1,048 |
| Mismatched | Original selector | 353 | 5 | 922 | 952 |
| Mismatched | Direct search | 532 | 5 | 743 | 773 |
| Mismatched | Raw inputs | 564 | 5 | 711 | 741 |

In the mismatch condition the selector receives the original source tasks while the native fitter receives the next episode's target task, wrapping around at the end. All targets still appear once. This deliberately breaks the assumption that source features are relevant.

### Exploratory compatibility check

The optional screen uses 20 current target training examples to choose between raw inputs and the recent program. It adds up to 30 table checks and changes the information available to the selector. Replaying archived fits, it matched the raw result on mismatches with 564 correct, five wrong and 711 withheld. On ordered tasks, it lost 53 correct answers and introduced five errors compared with unscreened recent prefixes. On shuffled tasks it lost 37 correct and introduced five errors. This check was designed after seeing the same sample. It remains disabled by default.

### Reproduction

From this directory, run offline verification using standard-library Python.

```powershell
python -B verify15.py
```

For live refitting, supply the unchanged source archives. Adjust paths as needed.

```powershell
python -B verify15.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

Verification checks the manifests, causal replay, exact fits of accepted programs, search accounting, compiled equivalence, scores and unit tests. Native mode also checks the pinned ZIPs and executes trusted parent sources. Linux Python 3.12.16 and 3.13.5 produced matching decoded records with reversed job and policy execution order. Windows and GitHub Actions remain unverified.

- julius/adapt.py implements the selector. worlds15.py generates tasks. study15.py and score15.py produce the main evidence in live15.gz, reverse15.gz and summary15.json.
- julius/recency.py and fresh15.py implement the fresh study. fresh15.gz and revfresh15.gz contain the detailed evidence. fresh15.json contains its scores.
- julius/screen.py and screen15.py implement the exploratory replay in screen15.json. PROTOCOL15.md, FOLLOWUP15.md and SCREEN15.md separate the three designs. Local digests are not external timestamps.
- history/study14 preserves the previous guide, inventory and live replay log. Study 14 archive SHA-256 was f591c32e6524e6ab6c730223770d8a7a07ef79362d949836de7fd85744a6511f.

