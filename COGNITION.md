# Shared cognitive workspace

IX-Julius exposes one versioned, bounded cognitive workspace over its existing
transactional native runtime. The executive scheduler and observers use the same
immutable control frame. This is an architectural foundation: it does not claim
general intelligence, subjective experience, or a learned executive controller.

## Operation

From the repository root, using Python 3.12 or 3.13:

```powershell
python -B -m julius unified init ../research.db
python -B -m julius unified workspace ../research.db
python -B -m julius unified run ../research.db --steps 10 --seconds 120
python -B -m julius unified workspace ../research.db
python -B -m julius chat --unified-db ../research.db
```

In connected chat, enter `Cognitive workspace`. The reply identifies the exact
checkpoint and workspace anchors and reports committed progress, selected focus,
knowledge/capability status, external and model-relative research, mission
dependencies and remaining action allowance. Reading does not execute work.
The CLI emits the structured view; the chat describes that same view. Existing
`unified status`, `trace`, `results` and `evaluate` commands are unchanged.

## Authority and state contract

- The existing `unified_state` SQLite record is the single committed authority.
  A workspace is a deterministic projection of one validated checkpoint, not a
  second database, an independent cache of claims, or retrospectively generated
  activity. Existing checkpoint schema and receipt formats are unchanged.
- `julius.cognitive_workspace.ControlFrame` records the eligible lane order,
  mission-demand counts, observed-progress reward, age and policy cursor. It is
  immutable. The executive chooses and updates its counters using that frame.
  The fixed and adaptive policies retain the earlier decision and receipt
  semantics. Rewards measure operational progress, not truth or competence.
- Checkpoint loading replays the recorded control inputs, verifies each
  selected lane and receipt arithmetic, then compares the recomputed
  age/reward/cursor with stored counters. Historical eligible sets and demand
  are inputs from the recorded receipt, not independently reconstructed world
  observations. This detects inconsistencies but is not cryptographic
  authentication against a writer who can replace the entire history.
- `project(state)` requires a validated unified state (use
  `unified_store.read_state` or `UnifiedStore.load`). Its format is
  `julius-cognitive-workspace-v1`. `validate(state, view)` recomputes the whole
  projection, so a stale or altered view cannot pass just by rehashing itself.
  The projection is detached and can be altered by the caller without
  modifying the checkpoint.
- Focus is a prospective executive selection, not a claim that an action has
  occurred. Only a subsequent explicitly authorized foreground run may commit
  an action. Nothing in a view grants dispatch rights, expands budgets, creates
  a source, promotes a hypothesis, or allows resistance to owner shutdown.
- The view includes metadata for at most the existing 64 lifetime missions
  and the latest 16 committed action references. It excludes mission question
  text, inputs, labels, outputs and source passages; complete authorized
  records remain available through the existing interfaces. Source, event,
  library, mission receipt and checkpoint fingerprints are integrity bindings,
  not external attestations or secrets.
- A workspace anchor identifies the canonical projection excluding that
  anchor itself. The checkpoint anchor identifies the full canonical state.
  Submission can change both anchors without increasing the action count.
  External discoveries and model-relative simulation discoveries are separate
  categories. A completed mission can have an unknown or withheld result.

## Architecture and research boundaries

The executive frame and shared view form a common native interface for future
work on associative working memory, semantic/event representations, executive
attention and functional anticipatory regulation. A future mutable working
memory must use typed evidence and explicit lifecycle transitions, commit with
the same authority, retain provenance/conflicts, and distinguish observation,
hypothesis, simulation and externally validated conclusion. Untrusted language
must not become an execution directive.

Subsequent evaluation can compare always-active and selective cognitive
recruitment, test learned cross-domain associations and alternative
interpretations, and experimentally scale the optional neural population.
Recruitment must have a budgeted, auditable admission/eviction policy; internal
signals must regulate uncertainty and strategy without overriding authorization
or shutdown. No new repositories, external language-model dependency, neural
population increase, simulated emotion, or new autonomous background service
is introduced here. Conversation memory remains separate and connected chat is
read-only for the unified checkpoint. Current language and generalization
limitations remain unresolved.

## Selective hybrid recruitment

[Population missions](POPULATION.md) explicitly instantiate a bounded native hybrid bank and recruit task-relevant groups using training-only observations. The same mission lane commits the frozen predictions, original bundled outputs and conservative admission receipt. The workspace exposes recorded population and activation counts, not continuously executing neurons.

## Validation

```powershell
python -B -m unittest -v cognitive_workspace_tests unified_tests
python -B -m julius verify
```

The tests check the prior executive policy over 2,048 generated control frames
and use actual unified runtime actions for projection/dispatch agreement,
mission dependencies and receipt binding, distinction between external and
model-relative discoveries, read-only CLI/chat interoperability, stale and
altered view rejection, fixed-policy replay and atomic action rollback.
These are architectural and software verification tests, not AGI benchmarks.

## Associative working memory

The [association runtime](ASSOCIATION.md) adds an optional bounded activation map to the same committed authority. Explicit foreground association missions retrieve supported typed links and reinforce them atomically with their receipts. When applicable the workspace exposes its anchor and capacity; the CLI and connected chat read the same checkpoint without mutation. This does not replace the separate conversational memory or change the executive policy.

## Grounded scenario comprehension

The [scenario evaluator](SCENARIO.md) adds bounded competing interpretations of user-supplied facts and events through the existing semantic entry point. It retains separate conversation-local context and does not treat scenario assumptions as corroborated global knowledge or reinforce associative claims. Receipt-bound semantic mission outputs receive scenario-specific proof replay.
