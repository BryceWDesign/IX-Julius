# GENESIS — autonomous spontaneous cognition

IX-Julius research objective 1: bounded open-ended spontaneous cognition. This is an implementation and evaluation, not an AGI claim.

## Research objectives

1. Open-ended spontaneous cognition (this update).
2. [Autonomous knowledge acquisition](KNOWLEDGE.md) (implemented bounded local acquisition; separate checkpoint).
3. [Autonomous cognitive expansion](EXPANSION.md) (bounded gated symbolic capability library; optional pinned import).
4. [Native conversational intelligence](DIALOGUE.md) (bounded persistent multi-turn reasoning, phrase learning and read-only source/capability integration).
5. [Unified adaptive computation](UNIFIED.md) (cooperative scheduling, atomic checkpoints, validated capability handoffs, mission routing and bounded Digital NOS reuse).
6. [Independent AGI capability verification](ASSESSMENT.md) (input-separated assessment, frozen baseline, controls, raw results and explicit limitations).
7. [Generalized understanding](UNDERSTANDING.md) (bounded typed induction, compositional spatial/relational/numeric reasoning, semantic dialogue and receipt-bound transfer; human-level generality remains unproven).

The seven objectives are research goals, not achieved-capability declarations. This update does not claim to complete arbitrary generalized understanding.

## Start, pause, resume and inspect

From the extracted repository, Python 3.12+:

```powershell
python -B -m julius genesis research run asc.db --steps 24
python -B -m julius genesis research status asc.db
python -B -m julius genesis research run asc.db --steps 256 --seconds 120
python -B -m julius genesis research discoveries asc.db
python -B -m julius genesis research trace asc.db
python -B -m julius genesis research evaluate asc.db
```

The default corpus is example-asc.json. It supplies observations but no assigned questions or prediction targets to the learner. Source selection, probe selection, model formation and endogenous topic creation are computed from current evidence. Status is paused when an invocation budget expires, resting when all available research subjects close. Ctrl+C rolls back the unfinished transaction; completed actions are retained. No service, hidden startup, remote execution, internet access or executable self-modification is installed. Time is checked between bounded steps; the last action may finish just after the limit. Use an ASC checkpoint distinct from the older six-bit GENESIS checkpoint. Store databases outside the repository for clean manifest verification.

Run with a custom authorized corpus:

```powershell
python -B -m julius genesis research run my-research.db --corpus my-corpus.json --steps 100 --per-source 8 --internal-limit 8
```

A corpus can be enlarged without resetting the investigation. Create a JSON corpus containing every original source unchanged plus additional uniquely named sources, then:

```powershell
python -B -m julius genesis research run my-research.db --corpus expanded-corpus.json --append --steps 100
```

Subsequent invocations use the expanded corpus without `--append`. Every original source's content hash, including its withheld data, must match. Prior discoveries and observations are retained. No automatic acquisition of unknown data is implied. A user or trusted host must authorize each corpus extension.

For an explicit read-only import of retained capabilities from an expansion checkpoint, add `--capabilities abilities.db` when initializing a new ASC checkpoint. Its original grammar retains priority; the validated data-program library supplies a bounded alternative if the original representation cannot fit. See [expansion](EXPANSION.md).

## What actually happens

### 1. Self-directed attention

Across all open subjects, the planner ranks permitted probes by competing hypotheses' output disagreement and novelty, with a source-attention penalty. It can switch domains and return later. The question is based on an actual candidate input, not a prerecorded dialogue. When a numeric or grid representation is exhausted the planner closes it as unresolved without spending redundant labels. Categorical induction can acquire repeated evidence and continues until its budget. The controller records deliberative, investigative, reflective and resting operational states. These are functional labels, not claims of subjective thought.

### 2. Typed hypothesis formation and reframing

- **Numerical:** synthesizes bounded data-only arithmetic trees over 1–3 integer arguments. The grammar has variables, constants -3 through 3, negation, absolute value, addition, subtraction, multiplication, minimum and maximum. It includes up to two composed operators and uses incremental version-space elimination. When the arithmetic grammar is exhausted on at least six unique unary observations, an exact rational Newton-form polynomial of degree at most four is tried. It must agree with every observed row; fractional predictions are withheld because the experimental outcome type is integral. This is an alternate representation, not generated executable software.
- **Grid:** synthesizes one- and two-operation programs from rotations, reflection, transposition, color replacement and swap. The initial observed/input palette bounds possible color substitutions. Grid dimensions can change. Unsupported geometry or local cell rules can exhaust the grammar.
- **Categorical:** uses Julius's existing native Model (concept induction), including evidence-backed categorical and integer-order signatures. Rules require repeated observations and abstain for missing cells or disagreement.

The model ensemble abstains unless all surviving programs agree on the output. Program vote fraction is **not a calibrated probability of truth**. A single frozen candidate is selected using training evidence only, then evaluated independently on its reserved audit partition. All audit outcomes must be correct and at least two distinct outcomes must be present for a discovery to be authorized as a simulation parent. Constant outcomes therefore do not receive promotion by this gate. Audit labels are not merged into training. A held-out failure remains possible even after a perfect audit.

### 3. Internally generated new subjects

An audited model can initiate either of two kinds of previously unassigned research:

- **Composition:** pair compatible audited representations, including earlier internally discovered models, and ask what new transformation results from applying one after the other. Empirical signatures on separate generated inputs reject compositions that match known model behavior on those inputs. This is not a proof of semantic inequivalence. The host generates fresh synthetic examples of the composition and the normal learner must infer the child rule from its exposed observations. Unlearnable children remain unresolved.
- **Property inquiry:** generate a categorical investigation of a validated numerical or grid model. Inspect model-relative behavior and rank prospective output properties by observed variation. Predict, for example, an output sign, parity, change in occupancy or a change in grid shape from input features. The exact subject and property are chosen from model behavior; they are not assigned in the original corpus. The internal dataset has separate known, pool, audit and holdout partitions. Unique sample identifiers distinguish inputs but have no repeated support and cannot serve as native concept-rule axes. Similar existing property inquiries are suppressed by a finite semantic-signature check.

A lineage records the validated parent model(s), derivation depth, generated subject, observations and review. New subjects compete with existing investigations. Internally generated observations are **model-relative simulations**, not empirical observations of the external world. A model-derived conjecture cannot validate its own real-world truth by simulating itself.

### 4. Continuity and authority

The same explicit checkpoint retains the evolving agenda and exact evidence across invocations. The bound host supplies labels only for allowed pool inputs. Audit/holdout inputs and labels are not returned to the selection loop; audit returns aggregate checks only. The trusted Python process has access to the corpus bytes: this is partition discipline, not a separate process security sandbox. Checksums detect accidental corruption; they are not proof against an operator who can rewrite the DB and digest.

Limits: at most 16 external sources, 16 generated internal subjects, depth 3, 32 queries per source, 1,024 lifetime actions, 3,600 seconds per invocation, 8 MB checkpoint, 2 MB corpus, 96 unique inputs per source. These caps are intentional. The engine stops or rests, never resists shutdown. It can expand an authorized corpus only through a deliberate append command. These finite limits and fixed representations mean that this is **not unlimited free-form thinking**.

## Data contract

A JSON object `{"sources": {"name": {"kind": "numeric", "known": [...], "pool": [...], "audit": [...], "holdout": [...]}}}`. Every row is `[input, result]`. Names are unique, short ASCII tokens without spaces, and cannot start with reserved `self-`. Partitions must be mutually disjoint; duplicate inputs rejected. Known, audit and holdout each have at least four rows; pool has at least one. Numeric inputs are lists of 1–3 integers with absolute value <=10,000, results integers with absolute value <=1,000,000,000. Grid inputs/results are rectangular lists from 1x1 to 6x6 with colors 0–9. Categorical inputs are same-schema dictionaries with one to six short native concept fields and values; results are native concept tokens. The bundled example is synthetic, not a data source from the internet.

## Verify

```powershell
python -B -m unittest -v asc_tests
python -B asc_benchmark.py
python -B -m julius verify --native-only
```

The benchmark compares active, random and scheduled probing with identical per-source caps and observes actual label usage. It separately evaluates automatic subject expansion, a one-query ambiguity diagnostic, a different authored challenge suite and deliberately changed holdout labels. Initial-only predictions use exactly the initial observations and the same new representation grammar. The previous six-bit GENESIS implementation does not accept these heterogeneous corpora; it is preserved and regression-tested rather than assigned invented comparison scores. Audit labels count separately from query labels. No claim of equal CPU or equal total validation labels is made.

The primary five-seed benchmark contains 440 held-out external targets. Expansion is separately scored on generated internal subjects and must not be counted as improvement on external targets. The changed-holdout condition is a known failure demonstrating that prior evidence cannot resolve a hidden world-state change. Consult the evidence bundle for the raw traces, all seeds, results and failures. No ARC benchmark, general open-domain reasoning test, multi-day spontaneous cognition trial, or AGI demonstration is implied.

## Integration boundaries

The research command is part of the original GENESIS command dispatcher; it shares the native concept reasoning model and uses an independent host-side gate and transactional checkpoint. It leaves the original six-bit GENESIS loop, Zero, Vincent, neural and conversational entry points intact. Full unification with every existing cognitive component and unrestricted semantic understanding remain separate research objectives.
