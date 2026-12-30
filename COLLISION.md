# Contradictions, recovery and causal interventions

Run `python -B -m julius collision demo` for the 22-step reversal example. Run `python -B -m julius collision causal example-causal.json` for a separate simulated intervention. Both are optional. Existing analogy, neural and live commands retain their original behavior.

## Supervise a prediction stream

The host supplies a fixed analogy request and the order of receiving inputs. Each observation is required after a prediction or abstention. Without feedback Julius cannot detect a change. A trusted evaluator must provide the correct label, including while the system is suspended. Keep the SQLite database outside the repository.

```powershell
$db = Join-Path $env:TEMP ("julius-" + [guid]::NewGuid() + ".db")
python -B run23.py $db init --budget 32
python -B run23.py $db mode experimental
$r = python -B -m julius collision start $db lab example-watch.json | ConvertFrom-Json
$r.upcoming
```

For each new observation, repeat the following block. The zero-based index points to the corresponding entry in receiver.inputs. Null answer means abstain. Null upcoming means finished.

```powershell
if ($null -ne $r.upcoming) {
    $label = Read-Host "Observed label for input $($r.upcoming.index)"
    $r = python -B -m julius collision observe $db lab $r.receipt $label | ConvertFrom-Json
    $r.upcoming
}
```

Recover with `$r = python -B -m julius collision show $db lab | ConvertFrom-Json`. Start and each observation cost one experimental unit. Reserve one plus the number of inputs. Show is read-only. Stale receipts and duplicate starts are rejected. Use unique stream names in a trusted store. The store replays saved inputs and feedback on access. Do not reuse it with changed prediction code.

In Python, construct julius.collision.Monitor(request), call next() before revealing a label, then observe(integer_label). The replay command accepts a JSON file with request and feedback fields. Replay uses only feedback already revealed for each step. The trace intentionally includes retrospective observations and candidate details. Do not expose future feedback when testing online use.

### Recovery policy

A wrong issued answer suspends the current rule immediately. The trace also records which original components disagreed with the observation. This localizes conflicting outputs without assuming which component caused a physical change. The monitor tries the original, local and transferred estimates, their inversions and flips conditional on one sensed bit. It picks the first rule fitting four consecutive observations, including the triggering error if still in the window. Four later labels must match without any abstention by the candidate. Only then can it issue answers again. A failed check rejects the proposal. A later failure after promotion triggers rollback to suspension. No correction changes historical answers, writes neural weights or alters the donor.

## Causal model

The separate intervention planner takes binary roots and deterministic equations in topological order. Each equation lists a node, one to five parents and a binary truth table indexed by the listed parents with the first parent most significant. The planner simulates forcing zero, one or two authorized nodes. A forced node replaces its equation. Descendants are recomputed. Directly forcing a goal is prohibited. The result lists all smallest successful interventions preserving protected baseline values plus a trace of the attempts through that size. An empty solutions list means none within the bound. A single empty action means the goal already holds.

In the example either power or backup starts the pump. Only backup leaves the heater unchanged. The planner operates entirely in the supplied model. It does not learn causal graphs from correlations or operate real devices. Its conclusions depend on the equations, stated goals and protections.

## Evidence and failures

Run `python -B collision_audit.py` for fresh cases and add `--start 43100` for the earlier analogy seeds. Redirect outputs outside this tree. Each scenario uses 40 seeds, six domain directions and 22 ordered predictions per stream. Seeds repeat across directions and scenarios. Frozen predictions and support data are identical across policies. Reactive follows the latest observed error polarity on answered base points. Suspend stops forever after the first error. Verified uses the four-plus-four rule. The original policy receives no updates. Covered and withheld observations are revealed after each step to the monitor regardless of its choice. These additional labels make this a recovery experiment, not a new score for the earlier static benchmark.

Correct / wrong / withheld for 5,280 predictions per scenario, seeds 44100 to 44139.

| Scenario | Original | Reactive | Suspend | Verified |
|---|---|---|---|---|
| Stable | 4473 / 18 / 789 | 4467 / 24 / 789 | 4461 / 6 / 813 | 4461 / 6 / 813 |
| Full reversal | 18 / 4473 / 789 | 4228 / 263 / 789 | 0 / 239 / 5041 | 2455 / 239 / 2586 |
| First 11 reversed | 2245 / 2246 / 789 | 4007 / 484 / 789 | 4 / 236 / 5040 | 1045 / 415 / 3820 |
| Last 12 reversed | 2039 / 2452 / 789 | 4228 / 263 / 789 | 2021 / 239 / 3020 | 2709 / 239 / 2332 |
| Four random flips | 3701 / 790 / 789 | 3092 / 1399 / 789 | 881 / 228 / 4171 | 984 / 286 / 4010 |
| Random labels | 2313 / 2178 / 789 | 2206 / 2285 / 789 | 136 / 238 / 4906 | 169 / 280 / 4831 |
| Feature-conditioned flip | 2509 / 1982 / 789 | 2414 / 2077 / 789 | 470 / 232 / 4578 | 2097 / 238 / 2945 |

On the earlier reversal inputs the original combined system made 4,644 errors. Verified recovery made 240 errors, returned 2,755 correct answers and withheld 2,285. Reactive returned 4,409 correct with 240 errors. Verification costs substantial coverage. The feature condition uses an available sensor, so it tests selection within the repair family. Random outcomes can still pass four checks by chance. There is no claim of reliable repair under arbitrary drift.

Run `python -B causal_audit.py` to compare against a separate recursive simulator that enumerates assignments using gate operators. Across 1,000 generated circuits including 28,800 checked attempts, both searches agreed on every minimal solution set. Of these models 555 needed one intervention, 112 needed two and 333 had no solution within the cap. In 561 models at least one goal-achieving action set violated a protection. This establishes agreement for the generated models only.
