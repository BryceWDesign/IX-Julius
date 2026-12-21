# IX-Julius | Study 23
## Six persistent operating modes

Julius now stores its operating mode, revision counter, spending and limits in a local SQLite database. A new store starts in **resting**. The operating mode determines which work can begin. The phase of a particular job remains pending, complete or withdrawn. Waking Julius does not restart unfinished jobs.

| Mode | Action | Budget unit |
|---|---|---|
| Interactive | Run a single main job and return conditional answers | One inference attempt |
| Exploratory | Identify an input that covers previously unseen feature combinations | One ranking pass |
| Experimental | Run a trial in isolation or compare its two policies against supplied answers | One attempt or one review |
| Consolidation | Replay completed main records and rebuild their index | One scan |
| Accelerated | Dispatch one job or two independent jobs in parallel, publishing new results together | One attempt per job |
| Resting | Inspect status, read existing results, withdraw work or grant more budget | No inference |

This is a command-driven local runtime. The user chooses an active mode. There is no background agent, natural-language chat layer or automatic scheduling. Exploration proposes a question from a supplied pool. It does not yet generate its own task families or search the internet.

### Start on Windows

Extract the ZIP and run PowerShell inside its folder with Python 3.12 or 3.13. The offline verifier uses only the standard library.

```powershell
python -B verify23.py
$db = Join-Path $env:LOCALAPPDATA "IX-Julius-23.sqlite3"
python -B run23.py $db init
python -B run23.py $db status
```

Run init once. Reuse the same path after restarting. The new store has a separate format so the Study 22 runner cannot bypass the mode checks. Keep any previous database and read it with run22.py. There is no in-place migration. Data is unencrypted. Keep the database outside the repository.

### Walk through all six modes

For live inference put the original trusted Zero and Vincent archives one folder above the extracted directory. The same pinned versions are required as in Study 20. Use fresh job IDs when changing evidence.

```powershell
$zero = "..\IX-Zero-main(3).zip"
$vincent = "..\IX-Vincent-main.zip"
python -B run23.py $db mode interactive
python -B run23.py $db submit demo example-bits.json $zero $vincent --in-mode interactive --scope demo --revision v1 --origin example
python -B run23.py $db mode resting
python -B run23.py $db show demo
```

The answer arrays report the retained Julius vote and optional combined rule. A null position is withheld. The [Study 20 guide](../../history/study20/README.md) describes the request fields and solver constraints.

```powershell
python -B run23.py $db mode exploratory
python -B run23.py $db explore example-numbers.json
python -B run23.py $db mode resting
```

Only inputs from the training, audit and pool sections reach the selector. It ranks candidates by counts of unseen one-, two- and three-feature combinations, in that priority order. If no candidate closes a gap, the runtime returns null and rests. Gap counts measure novelty under these features, not truth or scientific value.

```powershell
python -B run23.py $db mode experimental
python -B run23.py $db submit demo example-bits.json $zero $vincent --in-mode experimental --scope demo --revision v1 --origin example
$trial = python -B run23.py $db show demo --trial | ConvertFrom-Json
python -B run23.py $db judge demo $trial.anchor example-bits-answers.json
python -B run23.py $db mode resting
```

The trial and main demo have distinct identities. Judge requires a completed trial and its current anchor. It charges six per error and one per withheld answer. It stores the last review, including scores and a digest of the supplied labels. It does not train on the answers, alter the trial or promote a policy. Withdrawing that trial clears the associated last review.

```powershell
python -B run23.py $db mode consolidation
python -B run23.py $db consolidate
python -B run23.py $db mode resting
python -B run23.py $db mode accelerated
python -B run23.py $db submit num example-numbers.json $zero $vincent --in-mode accelerated --scope demo --revision v1 --origin example --pair grid example-grids.json
python -B run23.py $db mode resting
python -B run23.py $db status
```

Consolidation indexes completed main jobs by ID, current anchor and non-withheld Julius answers. It replays the evidence graph before indexing. It does not turn a prediction into a fact. A main publication or withdrawal invalidates the index. Run consolidation again after the accelerated pair to include the new jobs.

### Transitions, budgets and recovery

- Pass through resting between distinct active modes. Re-selecting the current mode is harmless. A committed switch changes the epoch, preventing a delayed reservation from dispatching even after waking into the same mode.
- Each active mode starts with 32 units by default. Set a different common allowance with init --budget. Mode changes never replenish it. Grant additional units explicitly while resting, for example `python -B run23.py $db grant experimental 8`. A successful action that uses the last unit returns the runtime to rest. An interrupted or failed dispatch retains its charge and may require an explicit switch to rest.
- New work is charged before dispatch. Duplicate job submissions with identical configurations reuse the existing record. Per-job attempt limits default to two and survive mode changes. A failed new pair leaves both reservations pending and publishes neither answer. Previously completed jobs are unaffected.
- To resume a pending main job, enter interactive mode, get the job's current anchor using show, then use `python -B run23.py $db retry demo $job.anchor $zero $vincent --in-mode interactive`, where $job contains the parsed show result. Retry a trial in experimental mode using its trial anchor. Recovery starts inference again. It cannot resume a worker halfway through a computation.
- The controller holds a write transaction while workers run. A rest request waits for that transaction or may fail after the 30-second database lock timeout. Rest does not kill a running worker. If the control receipt has changed, check status and repeat the requested transition. Submissions into a committed resting state cannot dispatch inference.
- To cancel a pending job or retire a result, use withdraw with the ID, current job anchor and reason. Add --trial for experimental records. As in Study 22, independently retained receipts are needed to detect an older database copy. Local consistency checks do not authenticate an untrusted host.

### What was verified

The transition study exercised all 36 ordered pairs. Sixteen were allowed, including six self-transitions. Twenty direct changes between different active modes were refused. A child process exited during a reserved job. The retry restored the expected answer with its second attempt after a rest and wake cycle.

The archived study used 72 batches and 456 positions in each workspace. The trial review reproduced 316 correct Julius answers and 382 correct combined answers, with zero errors and the rest withheld. There were 66 policy differences. Consolidation retained 72 main jobs and 316 issued Julius answers. The same fixtures were used in Study 20. This measures isolation and reproducibility, not new reasoning gains.

Six paired live comparisons used three example jobs in all pairings twice, alternating execution order. Sequential execution took 2.829 seconds in total and paired execution took 2.168 seconds, about 23.4% less elapsed time on this machine. Every pair matched the reference outputs. The timer includes reservation, dispatch and publication, but excludes archive extraction and initial store setup. Parallel runs also use fewer transactions. This small measurement cannot predict speedups on other hardware or for one task. Adaptive optimization remains scheduled for Studies 27–28.

### Reproduce and continue

```powershell
python -B verify23.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The optional live command checks both execution modes against earlier saved outputs. The offline command checks historical evidence, unit tests, recovery, budgets and transitions. See PROTOCOL23.md, FOLLOWUP23.md, summary23.json, timing23.json and replay23.log. Timing is descriptive and is excluded from the acceptance criteria. The prior archive digest was 8fb85357bc708f79b19133a42551d425b79c80d8c158f3ea89c320225bd6337b. The Study 22 guide, manifest, workflow and live retest are in history/study22.

The workflow targets Ubuntu and Windows on Python 3.12 and 3.13. Only Linux has been tested here. The ZIP contains no live databases or parent code archives. The inherited arc17.zip retains its Apache 2.0 license.

