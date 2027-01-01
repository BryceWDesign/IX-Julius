# Unified adaptive computation

IX-Julius research objective 5 implements a cooperative local runtime, not a claim of AGI or an unrestricted self-modifying system. The earlier individual commands remain available. The new coordinator actually calls the existing knowledge acquisition, expansion, ASC, symbolic program search and bundled engine inference; it does not replay prerecorded answers.

## Start

Run from the extracted repository with Python 3.12+:

```powershell
python -B -m julius unified init unified.db
python -B -m julius unified run unified.db --steps 32 --seconds 120
python -B -m julius unified status unified.db
python -B -m julius unified workspace unified.db
python -B -m julius unified trace unified.db
python -B -m julius unified results unified.db
python -B -m julius chat --unified-db unified.db
```

Default explicitly selected sources are the bundled knowledge manifest, symbolic expansion curriculum and ASC experiment world. They are synthetic research examples, not internet access. Keep databases and mission files outside the release directory. Run subsequent bounded invocations to resume. The state is committed after each action; a stopped process does not leave a half-written action. No background service is installed.

Custom sources use `--knowledge-manifest path/to/manifest.json --curriculum path/to/curriculum.json --world path/to/world.json` on **both** `init` and every `run` or `evaluate`. The same content identities are required; source text is hash-pinned by the original Corpus loader. Changed sources require explicit creation of a new checkpoint. `--research-limit`, `--per-source`, `--internal-limit`, `--search-budget` and `--policy` are fixed at initialization. `--no-cache` switches off the exact memo for a run, not the reasoning engines.

## Existing research

Optional `init --import-knowledge knowledge.db --import-expansion expansion.db` explicitly reads matching prior checkpoints. Their source/curriculum identities, search budget and lineage are checked, knowledge evidence is checked against the authorized corpus, and revoked sources stay revoked. The imports' exact anchors are recorded and source files remain read-only.

An optional `--import-research asc.db` additionally requires a completed matching expansion checkpoint, exact research world, matching ASC per-source and internal-topic limits, a sufficient research lifetime budget, and a previously pinned identical library. Incompatible or unpinned ASC history is rejected, not retroactively relabeled. Existing separate databases are not silently migrated or deleted.

## Semantic missions

The [universal semantic coordinator](UNIVERSAL.md) supports a receipt-bound local mission with `kind: semantic` and a `question` string. The same front door handles natural-language unified chat. Structured numerical, grid and research mission behavior and deterministic local research remain unchanged.

[Metacognitive evidence review](METACOGNITION.md) compares a completed semantic decision with later authorized evidence. A `review` mission references a previously submitted semantic mission and waits for the completed knowledge corpus and source resolution. The original receipt is immutable. Use `unified reflection` for read-only inspection or explicitly admit drift-based candidates with `unified queue-reviews`.

[Question-directed inquiry](TARGETED-INQUIRY.md) is a separately authorized knowledge-only foreground operation. It selects research questions from submitted missions, acquired taxonomy bridges, provisional/disputed memory and related concepts, then acquires eligible local passages and commits evidence-transition receipts. Use `unified inquiry-plan`, `unified inquire`, `unified inquiry-history` and `unified inquiry-audit` to inspect, perform or verify the bounded operation.

[Source-group hypothesis reasoning](HYPOTHESES.md) supports internally proposed or explicitly submitted typed questions. `unified hypothesis-plan` and `unified queue-hypotheses` inspect and admit the bounded portfolio; existing foreground mission execution evaluates conditional outcomes over acquired evidence without changing it. `unified hypothesis-history` and connected chat `Hypothesis status` are read-only. No new scheduling lane or external executor is required.

[Hypothesis-guided evidence challenge](EVIDENCE-CHALLENGE.md) accepts a completed hypothesis ID and uses exact source-withdrawal contrasts to select observed premises for actual acquisition. `unified challenge-plan CHECKPOINT HYPOTHESIS` previews, `unified challenge CHECKPOINT HYPOTHESIS --steps 4` explicitly authorizes the foreground loop, and `unified challenge-history` / `unified challenge-audit` inspect and replay the evidence receipts. Connected chat `Challenge status` and the workspace expose committed progress. The original mission is preserved.

[Adaptive evidence investigation](ADAPTIVE-INVESTIGATION.md) adds a bounded foreground controller over contrast and evidence-frontier coverage. `unified investigation-plan CHECKPOINT HYPOTHESIS` previews the next choice; `unified investigate CHECKPOINT HYPOTHESIS --steps 4` dispatches explicitly authorized native observations, then recomputes the two routes. `unified investigation-history` and `unified investigation-audit` expose committed receipts and exact host replay; connected chat `Investigation status` is read-only. It does not treat invariance as completeness.

[Selective hybrid population](POPULATION.md) adds an explicitly submitted `population` mission for binary classification. The existing foreground scheduler dispatches the learned group recruitment and sparse readout alongside both bundled engines; committed results expose the actual counts and gated decisions. Inspect `unified population-history`, fully replay a completed mission with `unified population-audit CHECKPOINT ID`, or read `Population status` in connected chat.

## Mission queue

The queue accepts a JSON array of at most 64 lifetime missions. Every request is validated before a batch is committed. For example, save this as `missions.json`:

```json
[
  {"id":"taxonomy","kind":"knowledge","question":"Is Asterfin a skycraft?"},
  {"id":"numeric","kind":"synthesis","domain":"numeric",
   "train":[[[1,2],3], [[2,5],7], [[4,0],4], [[8,1],9]],
   "targets":[[8,6],[4,7]]},
  {"id":"research","kind":"research","source":"scalar-affine","targets":[[12],[17]]}
]
```

```powershell
python -B -m julius unified submit unified.db missions.json
python -B -m julius unified run unified.db --steps 128 --seconds 120 --until-missions
python -B -m julius unified results unified.db
```

- **knowledge**: run the existing source-aware query when the authorized active corpus is exhausted, so later contradictory evidence is not silently ignored. Unknown and disputed are valid outcomes.
- **synthesis**: run native/adaptive symbolic program search after the expansion curriculum completes. Numeric and grid training labels are required; targets are unlabeled. Predictions retain consensus/abstention and representative program. The mission cannot promote a program or alter the library.
- **research**: answer from an audit-approved ASC discovery for a named external or already-generated internal subject. No approved model means withholding. A result from an internal simulated subject stays explicitly model-relative. Output is a model prediction, not independently verified fact.
- **integrated**: provide a `request` object with exactly the existing `live` request fields (see `example-bits.json`, `example-numbers.json`, `example-grids.json`). For example, a wrapper object is `{"id":"combined","kind":"integrated","request":...}`. The coordinator uses the real Zero/Vincent/direct bundled inference boundary and its separate validation partitions. Targets have no supplied labels, and conflicting engine conclusions are not overridden. This is an explicit typed dispatch, not a shell or code-execution mission.

`--until-missions` stops when all submitted missions are resolved (including withheld outcomes); otherwise the scheduler continues bounded autonomous work. With no pending missions, standalone research can still run without conversational prompts. Input labels and separate host verification partitions retain their prior roles. Never treat an unsupported result as a solved task.

## Prospective mission regulation

An explicit `run --regulated` invocation prioritizes mission routes within the remaining authorized action allowance. `unified regulation CHECKPOINT --steps N` and connected chat `Regulation status` preview the same prospective policy without execution. See [REGULATION.md](REGULATION.md) for the bounds, stop conditions, replay and tradeoffs. Unregulated runs preserve the ordinary scheduler. The bounds do not predict correctness or elapsed time.

## Executive portfolio planning

An explicit `run --planned` invocation compares the shared prerequisite bundles for the full pending queue; repeat `--priority ID` to specify ordered mission priorities. Preview with `unified plan CHECKPOINT --steps N` or connected chat `Executive plan`. See [EXECUTIVE.md](EXECUTIVE.md) for objective ordering, dependency closure, uncertain routes, and replay. This is distinct from the earlier single-mission regulation policy.

## Coordination and Digital NOS

The scheduler selects one eligible lane per action: knowledge passage, expansion round, ASC research step, or mission resolution. Fixed round-robin is the control. Adaptive scheduling ranks current pending-mission dependencies, a bounded integer moving reward on observed progress, and aging. A continuously eligible lane that has waited six actions receives priority over ordinary ranking (ties between aged lanes can add a few actions). Reward is operational progress, not evidence of correctness. A lane action has variable CPU cost; a round is not equivalent in time to a passage.

Expansion completes its original independent transfer and regression gates before ASC begins. The validated library is then pinned once to the research state and every source record. This preserves the original ASC audit meaning and avoids silently mutating discovered representations. Later missions use the same approved library. Knowledge continues independently, and answers cite exact source evidence.

Digital NOS scopes an exact memo to a unified runtime or connected chat server. It keys on full canonical search input, ordered observations, schema type, library contents, search mode and budget. Expensive earlier fits may be reused for multiple distinct unlabeled prediction targets. Returned structures are copied; the cache is bounded by 64 entries and 2 MB of serialized key/result bytes by default (not Python RSS), with least-recently-used eviction. The underlying original search and candidate order are unchanged; all validation and target evaluation still execute. Cache is nonpersistent and cold after process restart. Counters record logical candidate and fit-row work separately from actual computation. ASC retains its existing specialized representation caches; the shared memo accelerates the expansion/synthesis search path, not all Julius algorithms.

Each committed action has lane, scheduling decision, before/after component anchor, result/progress data and exact computation counter delta. Mission receipts bind request, source snapshot, result and completion action. This is local integrity checking, not a digital signature or a claim of protection from an attacker who can rewrite the database and all receipts.

The local chat reads knowledge, capability and research/mission evidence from **one** committed unified snapshot. `Unified status`, `Research: <source>` and `Mission: <id>` allow inspection. `Metacognitive status` and `Review: <semantic mission id>` inspect the evidence review projection without altering earlier results. `Inquiry status` inspects the committed targeted acquisition history without executing anything. Ordinary supported English questions and taught numeric patterns can use the same snapshot and a shared exact memo during that server process. The [shared cognitive workspace](COGNITION.md) additionally provides a versioned read-only control frame and provenance-linked state view through the CLI or `Cognitive workspace` in chat. The scheduler consumes that same immutable decision input; checkpoint loading verifies control receipt arithmetic and counter continuity. Conversation memory remains in its separate local SQLite database; chat does not initiate research, write the unified checkpoint, or silently promote learned hypotheses.

## Empirical evaluation

```powershell
python -B -m unittest -v unified_tests
python -B unified_benchmark.py --out unified-benchmark.json
python -B -m julius unified evaluate unified.db
python -B -m julius verify --native-only
```

The paired synthetic benchmark compares fixed/adaptive scheduling and cache on/off at identical inputs and full completion. It records actual outputs, timing, action-to-completion, logical vs executed search work and failure/withheld outcomes. The generated developer-designed workloads intentionally use supported domains; this is not an independent AGI evaluation. Schedule efficiency can regress for a different mission mix. Repeated-task savings are not a guarantee of whole-system speedup.

## Limits

- Hard lifetime limits: 4,096 coordinator actions, 64 missions, inherited corpus/curriculum/search and research limits; each invocation checks action and wall-clock budget **between** atomic actions. A long expansion round or integrated dispatch may complete after the requested time. The original engine-worker timeouts still apply.
- An unknown or inconsistent result is withheld or disputed; an audit-approved hypothesis is not guaranteed true outside its tested scope.
- The deterministic unified ASC/knowledge acquisition runtime remains explicitly local. The separate native chat semantic fallback can query public HTTPS sources (see SEMANTIC.md). No unrestricted internet harvesting, self-replication, security bypass, arbitrary execution, uncontrolled resource escalation or executable self-modification.
- Adaptive scheduling is a deterministic operational policy, not a learned general-purpose meta-controller. The runtime does not merge every neural, planning, dialogue and historical research subsystem into one differentiable model. Those interfaces remain available and existing standalone behavior is preserved. Generalized understanding and independent AGI validation are separate objectives.

## Association missions

See [ASSOCIATION.md](ASSOCIATION.md) for the association mission schema, evidence rules, logical-action decay and read-only CLI/chat controls. A mission waits for completed knowledge acquisition and commits bounded activation together with its existing mission receipt. No new scheduling lane is required.
