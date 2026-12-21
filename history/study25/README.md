# IX-Julius | Study 25

## Internal simulation and experiment selection

Julius can simulate both possible replies to a proposed binary question and plan a different follow-up for each. It asks one question, waits for an observation and replans. This feature is experimental and opt-in. Study 24 behavior is unchanged.

The planner answered 23 more protected targets correctly than directed inquiry for four extra questions on supported tasks. It also increased errors versus balanced splitting on every stress family. It failed the predeclared promotion rule.

## Try the local demo in PowerShell

From the extracted directory, use Python 3.12 or 3.13. Only the standard library is needed. Use a fresh database for the demo.

```powershell
$db = Join-Path $env:LOCALAPPDATA "IX-Julius-25.sqlite3"
python -B run23.py $db init
python -B run23.py $db mode exploratory
python -B run25.py $db start demo example25.json
```

For the first question 111101 a reply of 0 would lead to 001011. A reply of 1 leads to 000100. Only the supplied demonstration uses the following scripted replies. With a real source, provide its measured answer each time.

```powershell
foreach ($bit in 1,0) {
    $q = python -B run25.py $db show demo | ConvertFrom-Json
    $q.decision.prompt
    python -B run25.py $db answer demo $q.anchor demo-v1 $bit
}
python -B run23.py $db status
```

Expect 12 correct, four withheld, two questions and a return to resting mode. The SQLite store retains the current decision, including its hypothetical branches, separately from known rows and real replies. Only issued questions consume exploratory allowance. The host is responsible for truthful observations. A version string cannot detect an undisclosed source change.

Use a unique key per inquiry. The request accepts six-bit inputs and integer labels 0 or 1. Replace known and targets together with a job ID under the job field to use a completed binary job in a Study 23 store. An optional forbidden list excludes additional inputs. Keep the three input sets disjoint. The inquiry limit ranges from 1 to 16 with default 4. Search looks ahead at most two steps, bounded by both budgets. The experiment assumes exact observations. Use run24.py for older inquiry methods.

## Paired study

32 fresh seeds per family, 12 initial labels and 16 held-out targets per world. At most two real questions were allowed. The four supported families are three-bit XOR, majority, switch and table. Each arm faced the same 2,048 targets. Lower loss4 is better. It charges 24 per error, four per withheld target and one per question.

| Strategy | Correct | Wrong | Withheld | Questions | Loss4 |
|---|---:|---:|---:|---:|---:|
| No inquiry | 1,115 | 0 | 933 | 0 | 3,732 |
| Balanced split | 1,735 | 0 | 313 | 205 | 1,457 |
| Directed | 1,854 | 0 | 194 | 199 | 975 |
| One-step cost | 1,841 | 0 | 207 | 199 | 1,027 |
| Fixed plan | 1,848 | 0 | 200 | 207 | 1,007 |
| Adaptive plan | 1,877 | 0 | 171 | 203 | 887 |

The fixed plan commits to zero, one or two questions. The adaptive plan can stop or change its second question based on the first reply. Its cost advantage survived removing any one seed across the supported families. Search took 12,244 distinct leaf evaluations summed across adaptive planning calls versus 2,957 for one-step cost. The score excludes computation. These counts do not measure elapsed time.

### Where it failed

| Stress case, 512 targets each | Balanced wrong | Adaptive wrong | Adaptive correct | Adaptive withheld |
|---|---:|---:|---:|---:|
| Four-bit parity | 58 | 60 | 32 | 420 |
| Hidden target inversion | 492 | 501 | 0 | 11 |
| One flipped initial label | 55 | 59 | 146 | 307 |

The planner assumes equal weight for each compatible function among 4,524 distinct functions using at most three of six bits. It only answers when all remaining models agree. In the hidden case the legal observations match ordinary XOR exactly, so those models agree on the wrong answer. More coverage then produces more errors. This result concerns a bounded grammar and simulated environments. Autonomous expansion of computational intelligence and AGI remain open questions.

### Audit and continuity

Run `python -B verify25.py` for the offline suite. To include live parent runs, supply the two pinned ZIPs as additional arguments, Zero then Vincent. Parent archives are separate. The workflow targets Linux and Windows. Local testing used Linux.

PROTOCOL25.md and freeze25.sha256 record the comparison design and implementation before scoring. summary25.json includes family totals and margins against controls, first over all seeds and then after the worst single deletion. traces25.gz and reverse25.gz contain canonical JSON after decompression. Simulation cost and expected question numerators use the model count as denominator. The verifier checks trace identity, visible decisions on paired hidden worlds, the process restart demo and the inherited checks.

Study 24 archive SHA-256 was bac6d8f138b6ffef3a20868d4da0de1a308046d62a6c059c6e4950fb02d9a8be. Its guide, workflow, inventory and live parent retest log are in history/study24. Existing licenses remain in place including Apache 2.0 for arc17.zip.

