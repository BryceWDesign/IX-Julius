# IX-Julius | Study 08
## Unified memory and knowledge representation | 20 December 2026

**Decision**

Keep shared memory available for experiments. The new graph preserved evidence identity and withdrew dependent forecasts correctly. Using both rounds of evidence reduced errors, but the extra abstentions cost more than the errors avoided under the frozen scoring rule. No default policy or parent source changed.

### What Julius can now do

Zero and Vincent can read the same replayable observations. Each fact has a host-assigned source, problem scope, version, domain, input and value. A repeat of that fact has the same identifier. A prediction must cite live evidence or earlier predictions. Agreement between two readers of one fact contributes one root. Forty-six distinct facts from the host still represent one source.

An observation that refutes a forecast retires that forecast and its descendants. Conflicting observations quarantine the input until a new version. Withdrawal preserves unrelated branches. A snapshot requires the expected context and a separately retained history digest. The digest detects changes relative to that reference. The host remains responsible for truthful observations, authentic source identities and declaring version changes.

The implementation is single-writer and limited to 512 events per context. The graph accepts bit, number and grid records. Only six-bit tasks exercised both parent engines live. The common graph tracks the 40 training rows, four audit rows and up to two probes. Zero's separate three-bit source calibration is bound into the context and its tool identities are logged separately. Changes there require rebuilding the context. All predictions conservatively cite the entire shared batch. The graph does not establish which individual inputs caused a prediction.

### Main result

Twelve fresh seeds and four layouts produced 48 tasks. Each ran under four possible worlds with eight final targets, for 1,536 decisions per policy. The worlds reuse tasks. The first probe used Vincent's coverage recommendation and the second used distance weighting on the remaining pool. Zero monitored each retained observation. Vincent used those observations in its audit. Julius released an answer only when both agreed. The host selected the matching native branch from every possible probe response before scoring against target labels.

| Evidence used at the second round | Probe labels purchased | Correct | Wrong | Withheld | Loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keep the first observation only | 192 | 657 | 127 | 752 | 1,562 |
| Ask again at the first point | 384 | 657 | 127 | 752 | 1,610 |
| Retain both observations | 384 | 569 | 111 | 856 | 1,618 |
| Ask at a different point and forget the first | 384 | 764 | 160 | 612 | 1,668 |

Loss charges six units per error, one per abstention and 0.25 per probe. Computation is excluded. Relative to repeating the first probe, shared memory avoided 16 errors worth 96 units and withheld 104 more answers. Its loss was eight units higher. It beat both equal-budget controls in only one of twelve leave-one-seed-out comparisons and tied the better control twice.

The difference came from two conditions. On regional changes, shared memory saved 64 units compared with repeating. When probes changed harmlessly outside the targets, it lost 72 units. The other two conditions tied. At an error price above 6.5 the aggregate comparison with repeating would favor sharing. This arithmetic sensitivity does not alter the original criterion.

### Failure and recovery

- When all previously stable probe and target labels reversed, keeping only the cached observation yielded 232 wrong answers out of 384. Fresh monitoring withheld all 384.
- When an inverted rule returned to normal, retaining the old observation kept all 384 answers blocked. A declared version change allowed 276 correct answers with 108 withheld and zero errors. The second-only control achieved the same result. The test supplied the version change externally.
- The scorer uses the second-only branch as the reset comparison. A separate live check rebuilt both readers in a new context for all 96 reset scenarios and verified identical predictions. It also checked rejection of old snapshots and identifiers.
- Across 384 possible response branches, the withdrawal check retired all 2,632 recorded predictions, including 740 joint predictions. Each branch also received an injected conflict and a replay check. These are structural checks across possible responses, separate from the scored target totals.

### Reproduce

Run the offline verifier from this directory with standard-library Python.

```powershell
python -B verify8.py
```

Supply the two original parent ZIPs to re-run native inference and version resets. Adjust paths as needed.

```powershell
python -B verify8.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The runner verifies both pinned source archives before importing trusted code. The subprocess is not a security sandbox. Python 3.12.16 and 3.13.5 on Linux produced identical decoded records, with reversed task order on 3.13. Windows and GitHub Actions remain unverified.

The offline verifier checks the current and previous manifests, reconstructs the graph using archived native outputs, checks all scores and runs the test suite. Fresh execution additionally checks the engine outputs and first probe selection.

- julius/memory.py implements evidence and replay. julius/shared.py binds both readers to the graph.
- PROTOCOL8.md and freeze8.sha256 record the design and the initial indexing fix. These local digests provide no external timestamp.
- study8.py generates live8.gz and reverse8.gz. reset8.py generates reset8.gz and resetrev8.gz. These files contain compressed JSON. score8.py rebuilds summary8.json. Its active_roots field counts distinct retained facts per episode summed across episodes, excluding Zero's separate source calibration.
- history/study7 contains the previous README, manifest and native regression log. Study 07 ZIP SHA-256 was 47177485f2cde04ffa35f54136ab8321e89f15ae1a198f9bff8fbfe7a4e17cb7.

