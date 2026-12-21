# IX-Julius | Study 29

## Integration and stress audit

The audit exercised the existing runtime from parent inference through persistence, inquiry, consolidation, transfer, cache reuse and withdrawal. It adds executable validation and fault injection. Production algorithms and defaults are unchanged.

### Results

The two pinned parent engines ran on 72 existing cases, 24 each for binary, numeric and grid inputs. Julius dispatched 36 individually and 36 in pairs. All response packets matched fresh20.gz, including probe choices and proposals. Across 456 target decisions the Julius policy returned 316 correct answers, withheld 140 and made zero errors. This is a regression result on known cases. The nine additional isolated experimental trials used recorded packets and left the main jobs intact.

The 24 binary jobs fed linked inquiries. The observations already resolved all 192 targets under the bounded Boolean model, so they required no follow-up. Numeric and grid jobs remain outside binary memory transfer. After withdrawing the binary jobs, the main index contained the expected 48 remaining jobs.

An exploratory follow-up used 12 live constant-zero cases, each with 40 training rows and four audit rows excluding the prefix 11. The pool contained eight inputs with that prefix and four others. The eight protected targets all had that prefix. Three further observations were requested across the 12 jobs. The linked planner answered all 96 targets correctly. This easy law exercises the inquiry path. It provides no evidence of generalization to arbitrary changes.

The follow-up was selected after a smaller training request failed the fixed input contract and a single missing triple was resolved by the initial probes. The primary harness was also corrected to match the runtime's masked requests. Only authorized probe labels reach the parent validation path. The scripts use simulated environment replies for additional questions. No protected target is queried.

Across the 36 linked jobs the uncached, fixed and adaptive controllers returned 324 matching views. All 108 post-withdrawal reads failed with a stale receipt, including warmed caches. These are repeated checks of 36 sources. The original 72 live packets were compared with an existing baseline. The additional 12 live packets were captured for subsequent offline replay.

### Failure injection

Two separate 12-writer races mix the three controllers. Exactly one writer commits each contested reply or archive. Three child processes exit abruptly during an answer, during archive creation and immediately after a committed answer. The first two changes roll back and can be retried. The committed answer survives and its old receipt cannot be reused. This covers local SQLite transactions, without power failure or distributed storage simulation.

### Run locally

Extract the full folder and use Python 3.12 or 3.13 with the standard library.

```powershell
python -B verify29.py
python -B -m unittest -v test_integration29
```

The first command includes the second. For live engine validation with the separately supplied pinned archives use the following from the extracted directory.

```powershell
python -B verify29.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The default workflow replays recorded packets offline. Local checks used Linux. Windows and hosted Actions still require execution. See study29.py, summary29.json, sparse29.py, coverage29.json and sparse29.json. The freeze29.sha256 inventory was created after measurement. The preceding archive digest is 8b57be33a7f0654e6ca95f2793f6da3ec50b8bf5dff286808c4cd45c20d2e5e2. Its guide, workflow, manifest and live retest log are under history/study28. Existing licenses including Apache 2.0 for arc17.zip remain in place.

