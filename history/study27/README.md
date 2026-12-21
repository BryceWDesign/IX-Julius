# IX-Julius | Study 27

## Digital NOS, first performance study

Julius can reduce redundant questions in adaptive planning and reuse verified episode replays within a running controller. These changes are optional. Run the existing Study 26 interface for occasional history reads. Use the new batch command when several transfers share the same original episodes.

### Local measurements

Median elapsed milliseconds across nine paired rounds on Linux. Each row reports a complete workload. Speedup divides the original median by the optimized median.

| Python | Workload | Original ms | Optimized ms | Speedup |
|---|---|---:|---:|---:|
| 3.12.16 | 224 distinct planning requests | 81.72 | 70.09 | 1.17× |
| 3.13.5 | 224 distinct planning requests | 113.19 | 83.41 | 1.36× |
| 3.12.16 | One fresh controller inspection | 2.33 | 2.87 | 0.81× |
| 3.13.5 | One fresh controller inspection | 2.70 | 2.82 | 0.96× |
| 3.12.16 | 32 inspections sharing history | 75.12 | 20.96 | 3.58× |
| 3.13.5 | 32 inspections sharing history | 92.62 | 22.60 | 4.10× |

The batch alternates two inquiries sharing one original episode. The first lookup misses and the remaining 31 hit. With caching disabled, the same enhanced controller needed 80.50 and 95.68 ms respectively. The one-inspection path was slower in both runs. The planning benchmark starts with the Boolean model library initialized. Timings exclude interpreter startup, CLI printing and fixture creation. They include SQLite reopening on every inspection. Machine load and history diversity can change the results. No whole-system speedup was measured.

### Try it locally

From the extracted directory use Python 3.12 or 3.13. All commands below use the standard library.

```powershell
python -B study27.py
python -B study27.py --time
python -B verify27.py
```

For a temporary example database in PowerShell, use a new path. The fixture creates two transfers backed by the same completed inquiry.

```powershell
$db = Join-Path $env:TEMP (([guid]::NewGuid().ToString()) + '.db')
python -B -c "from study27 import setup; import sys; setup(sys.argv[1])" $db
python -B run27.py $db batch new second new
```

Expect three views, two cache hits and one miss. Batch reads use separate transactions and can observe intervening changes. Each CLI invocation starts empty. For continued use in Python create one julius.nos.AcceleratedMemory instance per local store. Its stats() method reports hits, misses, capacity and current entry count. clear() drops cached entries and resets statistics. Capacity defaults to 32 episodes, accepts 0 to 128 and counts entries rather than bytes. The controller holds observation data in process memory until eviction, clearing or disposal.

The archive, start, show and answer commands follow the Study 26 guide in history/study26/README.md. New transfer decisions use the reduced planner. Standalone callers can use julius.nos.plan with the Study 25 signature. The original entry points and stored formats remain intact.

### What changed and what stayed the same

Profiling the consolidation tests identified repeated planning and follow-up evaluation. Two candidate inputs can divide surviving explanations into exactly the same groups, even with the replies reversed. The adaptive planner evaluates the first such input in domain order. Each child has the same possible future splits, so this preserves the original tie break. Fixed plans and zero-depth requests use the original implementation.

The 3,584 comparisons cover 224 generated worlds, two exclusion settings, four horizon and strategy settings and two evidence orders. They include the unchanged fallback paths. All output fields matched, including votes, costs, hypothetical follow-ups and leaf counts. Unit tests also compare persisted receipts after replies.

A controller caches successful replay results under the complete canonical episode body. Cached rows are immutable. The controller still checks stored receipts, linked job status, archive contents and current observations. It does not cache final forecasts. The store remains a trusted local database. The same hidden target inversion that defeated Study 26 can still defeat this implementation. Faster execution does not establish better reasoning, autonomous expansion of computational intelligence or AGI.

### Reproduction and lineage

PROTOCOL27.md and freeze27.sha256 record the comparison design and code before timing. See timing312.json and timing313.json for all nine samples and summary27.json for deterministic results. The verifier checks behavior without imposing unstable timing thresholds. It also reruns inherited checks. Supply the two pinned parent ZIPs in Zero then Vincent order for live parent comparisons. GitHub Actions targets Linux and Windows. Local testing used Linux.

Study 26 archive SHA-256 was 91c39fb250aaea8fcf653f0904cd3fb31b8913dc3cb03eeeac0df2383437e290. Its guide, inventory, workflow and live parent retest are in history/study26. Existing licenses remain intact including Apache 2.0 for arc17.zip.

