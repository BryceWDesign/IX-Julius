# GENESIS — bounded autonomous cognitive development

GENESIS is an experimental native Julius capability combining question selection (ORACLE), hypothesis adaptation (HYDRA), and checkpointed cognitive continuity (PHOENIX). AEGIS is a separate host-side validation function. It is not malware, an external LLM, a background service, a self-replicating process, or evidence of general intelligence.

## Heterogeneous spontaneous research

The later research mode extends GENESIS beyond the original six-bit sandbox. It is intentionally a separate checkpoint type; original GENESIS commands, data and benchmarks are preserved. See [ASC.md](ASC.md) for `genesis research run`, endogenous subject generation, research controls and benchmarks.

## Gated cognitive capability expansion

The expansion mode acquires reusable arithmetic and grid programs from authorized curricula and promotes only proposals with measured independent transfer gains and no measured regressions. See [EXPANSION.md](EXPANSION.md). It uses a separate checkpoint type and can supply a pinned read-only library to ASC.

## Run on Windows, Linux or macOS

From the extracted repository directory, using Python 3.12+:

```powershell
python -B -m julius genesis run example-genesis.json genesis.db --steps 24 --per-source 12
python -B -m julius genesis status genesis.db
python -B -m julius genesis trace genesis.db
python -B -m julius genesis run example-genesis.json genesis.db --steps 72 --seconds 60
python -B -m julius genesis predict genesis.db lab-00
python -B -m julius genesis evaluate genesis.db example-genesis.json
```

Keep the database outside the clean release if running the inventory verifier. The same dataset and policy must be used when resuming. Every step is committed in SQLite before the next step. Ctrl+C stops the process; the in-progress transaction is rolled back. Time limits are checked between bounded steps; the last step can finish just after the deadline. No automatic startup or launch on reboot is installed. After all source budgets are exhausted, the engine rests rather than inventing research. Do not modify the DB manually; checksum detects accidental state drift, not an attacker who can rewrite its contents and digest. Use one authorized operator; this is not a multi-user security boundary.

To continue with new data while carrying validated representation weights:

```powershell
python -B genesis_fixture.py --seed 15017 > new-data.json
python -B -m julius genesis run new-data.json genesis-next.db --inherit genesis.db --steps 24
```

The inherited data is a bounded dictionary of hypothesis-family weights plus its source checkpoint anchor. No arbitrary code, instructions or source observations are inherited. The new dataset must differ from the old one. If Windows PowerShell writes UTF-16 with redirection, use `python -B genesis_fixture.py --seed 15017 | Set-Content -Encoding utf8 new-data.json` instead (or use the checked-in fixture).

## Mechanisms

* **Shared cognitive state:** a single controller selects an investigation and a probe from uncertainty and novelty, combines current evidence with a shared strategy prior, identifies refuted families, and records prediction-before-observation events. The mode can switch subjects without user prompts.
* **HYDRA:** uses Julius's existing local/count/grouped representation likelihoods and generates new affine parity and signed-threshold truth-table families from bounded typed grammars. Candidate representations are data, not native executable programs. Family weights can adapt during authorized cognition.
* **ORACLE:** selects an unobserved authorized input from predicted uncertainty, distance from existing evidence and a source fairness penalty. Even high-confidence predictions can be challenged. An independent host supplies the label. There is no internet search or general text comprehension in this experiment.
* **PHOENIX:** stores full evidence, selected questions, hypotheses eliminated, proposed adaptations, validation outcomes, resource counts and deterministic policy identity. Initial commands can be resumed without repeating observations.
* **AEGIS:** strictly separates known, query, validation and holdout partitions. It compares a candidate prior against the prior already in use on a distinct validation partition, requiring lower Brier loss and zero newly introduced confident errors on that partition. A rejected proposal leaves the prior intact. Validation data is used once at closure per source by the controller. AEGIS is separate logic in the same trusted process, not an OS sandbox or cryptographic authorization service.

The source budget is 1–32 queries per source, up to 32 sources; each invocation accepts at most 1,024 steps and 3,600 seconds. Models are bounded six-bit hypotheses. The cache in genesis_models.py reuses identical fit results (a bounded, data-only cache, not the full Digital NOS subsystem). Existing live, chat, neural and parent-engine entry points are unchanged. GENESIS uses the native flexibility representation functions; it does not dispatch Zero, Vincent or the 999-unit network on each step.

## Data contract

A local JSON object with `sources` mapping a short source name to four disjoint, nonempty arrays: `known`, `pool`, `audit`, `holdout`. Each row is a two-element array `[[0,1,0,1,0,1], 1]`. Exact integers 0 or 1 are required. For each source there are at most 64 unique inputs. Pool inputs are visible, pool labels are returned on authorized queries only; audit labels are available only to the validation function and final benchmark control; holdout labels are accessed only by explicit evaluation. The JSON file is trusted local experimental data; the host process has access to all its bytes. This is software-level separation, not a secure blind-evaluation service. No network or external tools are called.

## Reproduce results

```powershell
python -B -m unittest -v genesis_tests
python -B genesis_benchmark.py
```

Five fixed seeds, eight sources per seed, six initial labeled rows per source, twelve queried labels per source, ten reserved validation labels per source, sixteen protected targets per source. The benchmark is deterministic apart from measured time. Tests cover integrity, partition enforcement, prediction-before-observation, resumption, rejection, successful promotion path, explicit inheritance, bounded operation, and holdout invariance. The six modes share a finite synthetic domain and equal query budgets, not equal compute or audit-access budgets.

Initial comparison: GENESIS 601 correct, 0 wrong, 39 withheld out of 640; existing fresh flexibility predictor 505 correct, 18 wrong, 117 withheld; independent expanded family control 605 correct, 0 wrong, 35 withheld. GENESIS had lower mean squared probability error (Brier 0.01047 vs independent 0.01228). GENESIS accepted 26 of 40 proposed strategy changes. When the independent control is given the same extra audit labels as direct training data, it is superior (622 correct, 0 wrong, 18 withheld, Brier 0.00608). This is a material limitation: integration does not yet establish superiority to independent learning at equal total label access. On separately generated sources using identical observations, learned weights yielded 502 correct versus 487 using fixed weights (640 targets, no confident errors for either). See the benchmark JSON for the full results and individual traces.

These synthetic families overlap the model grammars. The seeds are reproducible research fixtures, not an unseen external benchmark. No ARC, open-domain discovery, subjective thought, autonomous source-code rewriting, general reasoning upgrade or AGI claim follows from these results. The control experiment suggests that the representation expansion and informative query selection explain a substantial portion of the improvement. Learned prior transfer is encouraging, but can fail under distribution change. Larger independent tests and open-domain representations are needed. Architecture changes require explicit human review.
