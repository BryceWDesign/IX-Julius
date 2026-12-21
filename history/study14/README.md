# IX-Julius | Study 14
## Learning a second capability | 20 December 2026

**Decision**

Julius learned a second input transformation that used the output of its first transformation in all 16 synthetic suites. On 768 related targets it gave 728 correct answers, made eight errors and withheld 32. Bypassing the first step reduced correct answers to 176. The primary comparison passed. Keep this experimental because the main test supplied the learning order and the chain withheld every answer after a change of task structure.

Two steps let a two-input table represent 38 of 48 target rules that no single edit in the Study 13 catalog could represent. The experiment shows useful composition within a bounded language. A single compiled table reproduced the chain exactly. It provides no evidence that separate calls are necessary after learning, or that Julius invented a computational primitive.

### How the second step works

The host supplies two groups of three tasks, with 28 training and four audit examples per source task. Each task in a group uses the same hidden feature in a different context. Julius sees the training inputs and final labels. It receives no labels for the two hidden features. It searches 331 reversible coordinate changes on the first group, transforms the second group's inputs, and searches again. Source audit rows are excluded from selection.

For example, in seed 141000 the first edit replaces bit 0 with bit 0 XOR (NOT bit 2 AND bit 4). The second replaces bit 1 with bit 1 XOR (the new bit 0 AND bit 3). Indices start at zero. Both changes are reversible. The first operation preserves information needed for the second. The search learns the coordinates and Boolean functions. The two-stage structure and search language come from the host.

The capability stores a digest of the first step. Normal execution stops if that step is removed. A separate experimental bypass runs the second edit directly on the original coordinates to measure dependence. Restoration checks the recorded prerequisite. The compiled control constructs a 64-row input mapping without target labels.

### Main comparison

Sixteen fresh suites reserve 16 input points each, disjoint from all training and audit rows in that suite. Each of three related target tasks receives 16 training and four audit examples. Each arm fits Zero and Vincent once per target task. The combined policy accepts a lone answer and withholds on explicit disagreement. Zero supplied every released chain answer in this sample. Vincent withheld all 768. Requiring both readers to agree would have withheld everything.

| Method | Correct | Wrong | Withheld | Loss |
| --- | ---: | ---: | ---: | ---: |
| Learned chain | 728 | 8 | 32 | 80 |
| Restore first step | 728 | 8 | 32 | 80 |
| Compile both steps | 728 | 8 | 32 | 80 |
| Pool all tasks twice | 728 | 8 | 32 | 80 |
| Mix the two groups | 456 | 8 | 304 | 352 |
| Two searches on second group only | 202 | 6 | 560 | 596 |
| One search on second group only | 191 | 1 | 576 | 582 |
| Bypass first step | 176 | 0 | 592 | 592 |
| Reverse edit order | 169 | 7 | 592 | 634 |
| Substitute unrelated first step | 96 | 0 | 672 | 672 |
| First step alone | 0 | 0 | 768 | 768 |
| Pool all tasks once | 0 | 0 | 768 | 768 |
| Raw inputs | 0 | 0 | 768 | 768 |
| Optimized raw tree | 101 | 43 | 624 | 882 |

Loss charges six per mistake and one per withheld answer. Lower is better. All eight chain errors were on AND tasks. The equal-budget advantage survived dropping any one suite. The two-pass direct search made two fewer errors but withheld 528 more answers. Both learned features were recovered up to complement in all suites. Bypass recovered the second feature in none.

The chain, mixed groups, direct two-pass and single pooled search each scored 29,790 candidate partitions per suite. Direct search revisits the second group. The other three see all six source tasks. Two pooled searches scored 59,580 partitions and tied the chain. These are logical search counts, not measured processor time. None of the comparisons includes a claim of optimality over all possible two-edit programs.

The scorer checks all 64 inputs after learning. It counts how many transformed coordinates can affect each target law and separately verifies single-edit feasibility with explicit two-input tables. On the 38 rules outside the single-edit class, the chain returned 568 correct, eight wrong and 32 withheld. The remaining ten rules were already expressible with one edit. All ten stayed in the totals. This limit applies to a single catalog edit followed by a two-input table.

### Transfer limits and exploratory tests

The separate shift uses raw XOR on the two replaced coordinates. The learned chain withheld all 256 answers. The original inputs yielded 224 correct with 32 withheld. The comparisons below use fresh seeds from the same generator and do not replace this result.

**First follow-up.** A heuristic ordered six shuffled tasks by how often neighboring inputs had different labels. It recovered the intended first group in one of ten suites. With 16 training rows, it gave 191 correct related answers and one wrong compared with 272 correct and zero wrong from shuffling, and 448 correct and zero wrong from the supplied order. A fallback to raw inputs when a simple table fit restored 155 of 160 shifted answers with no errors.

With 32 training rows and the supplied order, Zero answered all 480 related targets correctly. Vincent confirmed 35 of those answers. On 160 shifted targets under that same ordered chain, Vincent supplied all 160 correct answers while Zero withheld every one. Raw inputs also solved all 160. This identifies a setting where Vincent rescued the chain, without establishing a gain over the raw baseline.

**Second follow-up.** Julius searched for an edit fitting the most tasks exactly, selected the three best-fitting tasks, and then trained on the remainder. It recovered the intended grouping in 12 of 12 new suites. It used 44,685 partition scores per suite, 50% more than the supplied order. It still knew the number and size of groups.

| Order or search | Correct | Wrong | Withheld |
| --- | ---: | ---: | ---: |
| Discovered grouping | 560 | 0 | 16 |
| Supplied grouping | 560 | 0 | 16 |
| Pooled twice | 560 | 0 | 16 |
| Shuffled | 320 | 0 | 256 |

All four withheld every one of the 192 shifted targets. These related synthetic tests do not establish autonomous curriculum discovery across arbitrary tasks.

### Reproduce

From the extracted directory, run the offline verification with standard-library Python.

```powershell
python -B verify14.py
```

For fresh inference across all three studies, supply the unchanged source archives. Adjust paths as needed.

```powershell
python -B verify14.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

Offline verification checks manifests, chosen programs, full-domain representability, ablations, scores and tests. Live mode additionally checks the pinned archives and executes trusted parent code. Linux Python 3.12.16 and 3.13.5 produced matching decoded results in reversed execution order. Windows and GitHub Actions remain unverified.

- julius/growth.py implements composition, prerequisite checks and compilation. julius/sequence.py and julius/grouping.py contain the exploratory methods. test_growth.py covers the new behavior.
- PROTOCOL14.md and freeze14.sha256 record the main design. worlds14.py generates tasks. study14.py runs the native fits. score14.py builds summary14.json from live14.gz or reverse14.gz.
- FOLLOWUP14.md and GROUP14.md describe the two subsequent experiments. fresh14.json and group14.json contain their results. The compressed files hold JSON. Local digests provide no external timestamp.
- history/study13 preserves the earlier guide, manifest and live replay log. The Study 13 archive SHA-256 was 3781d8d203c350cb2ea76ac53f81ea43b8108c5cc18128790bb34850f038c31c.

