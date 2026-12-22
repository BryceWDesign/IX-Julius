# IX-Julius

**Experimental reasoning runtime for comparing predictions, asking questions and replaying evidence.**

Bryce Lovell · Distribution 1.1.0 · Python 3.12 and 3.13

Julius coordinates IX-Zero and IX-Vincent on bounded binary, numeric and grid tasks. It checks predictions against selected observations, records disagreements and can withhold an answer. On six-bit tasks it can also simulate follow-up questions and transfer observations between inquiries.

The complete pinned Zero and Vincent source distributions are included under vendor/. Julius runs both engines directly from this repository. No separate repository, engine archive, pretrained weights or network access is required for the integrated reasoning paths. Python 3.12 or 3.13 and the standard library are sufficient.

## Try it in PowerShell

Extract the release, open a terminal in the directory containing this README and run

```powershell
python -B -m julius demo
```

The demo creates a temporary SQLite store and uses a synthetic majority rule. Julius starts with 12 labeled examples, asks two questions and correctly answers 12 of 16 protected targets. It transfers all 14 observations into a second inquiry and asks two more questions. It then answers all 16 correctly and returns to rest. The temporary store is deleted on exit. See [expected output](demo30.json).

This is a deterministic demonstration of inquiry and transfer. It uses the same source and targets throughout. A different source can invalidate what Julius learned.

## Hybrid neural experiments

The neural commands start with 999 units in 27 groups of 37. Each unit combines leaky integrate-and-fire dynamics, scalar attention, a SiLU gate and trainable spline connections. The live coordinator keeps its original decision policy. Neural predictions and cross-domain transfer are opt-in experiments.

```powershell
python -B -m julius neural example-bits.json --adapt
python -B -m julius route example-route-numbers.json --source lab-v1
```

| Guide | What to try |
|---|---|
| [Neural model](NEURAL.md) | Fit the readout and splines, specialize projections or evaluate sparse connections |
| [Continual learning](CONTINUAL.md) | Resume from a checkpoint of training observations |
| [Feature discovery](DISCOVERY.md) | Learn paired coordinate response curves |
| [Spline fitting](PLASTIC.md) | Compare trainable and frozen connections |
| [Strategy selection](SELECTION.md) | Compare six local strategies using training folds |
| [Routing and transfer](ROUTING.md) | Skip validation work that cannot affect the winner or import signed directions from another domain |

The router can choose a symbolic method and skip neural fitting. A transfer hint assumes six matching coordinate positions across bit and integer inputs. It cannot discover an arbitrary mapping between domains. Run `python -B routing_audit.py` to compare both paths on synthetic examples.

## Run the checks

```powershell
python -B -m julius verify
```

Run this on a clean copy. Allow several minutes. Verification checks the file inventory, reruns the historical unit and replay gates, exercises the three live domains and persistent runtime through the public CLI, executes the live 72-case integration and 12-case sparse inquiry audits, and runs both included engine unit suites in disposable copies. The [workflow](.github/workflows/validation.yml) configures this full verifier for both Python versions on Ubuntu and Windows. Use --native-only for the live regression alone, --offline for the historical replay gates, or --source-tests for the two included engine unit suites. The hosted matrix is not a claim of a completed hosted run.

## Run both engines live

The original evidence-bound coordinator dispatches the included engine source in fresh isolated worker processes. The engine source inventory is validated against the pinned archive identities before execution. No external downloads or archive arguments are used.

```powershell
python -B -m julius live example-bits.json
python -B -m julius live example-numbers.json
python -B -m julius live example-grids.json
```

Each decision reports the engine proposals, the Julius policy and an optional combination with direct rules. A null prediction means the policy withheld its answer. Inputs contain labeled training, audit and candidate observations, plus unlabeled targets. The host provides the observations and must ensure their quality.

For direct access to the complete included engines (as distinct from Julius's coordinated reasoning interface), run:

```powershell
python -B -m julius engine zero --help
python -B -m julius engine vincent --help
```

The included sources, tests, tools, historical evidence and notices are preserved. Optional parent-only features may require the third-party packages listed in their existing documentation. Direct engine commands are separate from Julius's evidence-validated integrated jobs.

## Keep a local store

```powershell
$db = Join-Path $env:LOCALAPPDATA "IX-Julius.sqlite3"
python -B -m julius runtime $db init
python -B -m julius runtime $db mode exploratory
python -B -m julius simulate $db start first example25.json
python -B -m julius simulate $db show first
```

Initialize once. For this fixture only, the first two measured replies are 1 then 0. Refresh the receipt before each answer.

```powershell
foreach ($bit in 1,0) {
    $q = python -B -m julius simulate $db show first | ConvertFrom-Json
    python -B -m julius simulate $db answer first $q.anchor $q.source $bit
}
python -B -m julius runtime $db status
```

For a live batch, use a separate fresh store (or return to resting before changing modes):

```powershell
$liveDb = Join-Path $env:LOCALAPPDATA "IX-Julius-live.sqlite3"
python -B -m julius runtime $liveDb init
python -B -m julius runtime $liveDb mode interactive
python -B -m julius runtime $liveDb submit firstjob example-bits.json --scope demo --revision v1 --origin host --in-mode interactive
python -B -m julius runtime $liveDb show firstjob
```

Use a new inquiry name for each run. The database is unencrypted. Keep it outside the release directory. The runtime acts on explicit commands. It has no background scheduler or general-purpose chat interface.

| Command after python -B -m julius | Purpose | Guide |
|---|---|---|
| runtime | Modes, budgets, live jobs, recovery and withdrawal | [Operating modes](history/study23/README.md) |
| inquiry | Generate binary questions | [Selectors](history/study24/README.md) |
| simulate | Compare outcomes up to two steps ahead | [Simulation](history/study25/README.md) |
| transfer | Consolidate and reuse observations | [Memory](history/study26/README.md) |
| fixed | Cache verified replays on first use | [Fixed cache](history/study27/README.md) |
| adaptive | Admit repeated histories within an encoded byte budget | [Adaptive cache](history/study28/README.md) |

The historical guides and original scripts are retained as research evidence. Some older live-reproduction commands refer to the original ZIP inputs; use the current entry points above for archive-free execution and verification. Append --help to a command for its arguments.

## Results and limits

The [72-case regression set](fresh20.json) contains 456 targets across three domains. These known synthetic cases test reproducibility. They do not estimate real-world accuracy.

| Policy | Correct | Wrong | Withheld |
|---|---:|---:|---:|
| Zero | 148 | 0 | 308 |
| Vincent | 202 | 0 | 254 |
| Julius | 316 | 0 | 140 |
| Julius with direct rules | 382 | 0 | 74 |

On the [separate 894-target comparison](REPORT20.md), direct rules answered 710 correctly against 615 for Julius, with six errors each. The rules overlap the authored generators. In a [hidden-change test](history/study26/README.md), memory transfer produced 512 wrong answers out of 512 when the source changed only on protected targets. Internal consistency cannot establish whether those unseen labels changed.

The two acceleration paths are optional. Repeated histories can benefit from caching. Rapid changes in the active set favored the fixed cache in the measured workload. Neither path changes the evidence policy. The system remains bounded by supplied rules and representations. Autonomous expansion of computational intelligence and AGI remain open research questions.

See the [integration audit](history/study29/README.md), [release notes](RELEASE.md) and [license](LICENSE). The release terms cover noncommercial research and technical evaluation, subject to the preserved component notices. Commercial use requires separate authorization.
