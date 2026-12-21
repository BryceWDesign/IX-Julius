# Experimental evidence

The files in this directory are retained research records, including unsuccessful trials, negative controls, abstentions and earlier developmental evaluations. They are not a collection of independent AGI benchmark scores. The protocol, scope, and relevant limitations are documented in the corresponding technical notes. Historical results describe their original engine and evaluator, not necessarily the current implementation.

| Research area | Records | Protocol |
|---|---|---|
| Integrated native reasoning, program induction and cross-engine composition | `general_primary.json`, `general_confirmation.json` | [Workspace](../docs/GENERAL.md) |
| Three-level composition and bounded goal search | `stack_campaign.json` | [Continual](../docs/CONTINUAL.md#three-level-skill-composition-and-goal-search) |
| Continual learning and cumulative skill acquisition | `continual_primary.json`, `continual_confirmation.json` | [Continual](../docs/CONTINUAL.md) |
| Historical hybrid stress evaluation | `historical/hybrid_stress.json` | [Evaluator](../tools/hybrid_stress.py), [Continual](../docs/CONTINUAL.md) |
| Integrated neural-symbolic inquiry | `hybrid_primary.json`, `hybrid_confirmation.json` | [Hybrid](../docs/HYBRID.md) |
| Adaptive Epistemic Inquiry | `aei_epistemic_campaign.json`, `aei_epistemic_confirmation.json`, `aei_stage5_historical.json` | [AEI](../docs/EPISTEMIC.md) |
| Developmental curriculum | `developmental_*.json` (including pilot, pre-broad and negative controls) | [Developmental](../docs/DEVELOPMENTAL.md) |
| Contextual recovery | `contextual_*.json` | [Contextual](../docs/CONTEXTUAL.md) |
| Representational synthesis | `representation_*.json` | [Representation](../docs/REPRESENTATION.md) |
| Recursive and grounded composition | `compositional_*.json`, `acce_campaign.json` | [Composition](../docs/COMPOSITIONAL.md), [ACCE](../docs/ACCE.md) |
| Language and relational transfer | `language_campaign.json`, `analogy_campaign.json` | [Language](../docs/LANGUAGE.md), [Analogy](../docs/ANALOGY.md) |
| Strategy and operator learning | `strategy_*.json`, `operator_*.json` | [Strategy](../docs/STRATEGY.md), [Operators](../docs/OPERATORS.md) |
| Discovery and comparative learning | `discovery_*.json`, `unified_campaign.json`, `superiority_campaign.json`, native comparison records | [Discovery](../docs/DISCOVERY.md), [Unified](../docs/UNIFIED.md), [Comparative](../docs/SUPERIORITY.md) |
| Earlier finite-state learning | `campaign.json`, `validation.json`, `challenges.json` | [Validation](../docs/VALIDATION.md) |
| Frozen evaluation | `historical/frozen_evaluation.json` | [Historical evaluation](../docs/FINAL_EVALUATION.md) |

Selected historical smoke-run and installed-package datasets are grouped in `regression/`. They should not be counted as independent confirmations. Summary text files accompany several datasets for readability. The release's current engineering checks are documented separately in [release verification](../docs/RELEASE_VALIDATION.md).

To preserve the distributed reference evidence, run experiments that generate output in a separate checkout or direct their output to new filenames. `MANIFEST.sha256` at the repository root records the distributed file hashes.

## Version 5 research candidate

`v5/primary.json` and `v5/confirmation.json` contain raw authored experiment records, including failed predictions, abstentions, exact partitions, observer votes and actual candidate attempts. `v5/arc-public-spotcheck.json` is one external public task diagnostic, not a full benchmark. `v5/live-web-probe.json` records a failed live DNS attempt. `v5/local-document-probe.json` records local donor documentation retrieval. The pre-v5 evidence is retained unchanged. See `../docs/RESEARCH_V5.md`.

## v7 evidence

- `v7_baseline`: original v6 manifest, README and archive identity.
- `v7_prior_research`: original research-only archive, including failures and methods.
- `v7_adaptive`: two paired authored campaigns, original v6 structural controls, supplementary v6 flat control; logs and full prediction rows.
- `v7_external`: original reviewer package, upstream dataset/license, exact v6 replay, fresh v6 evaluation-split result, fresh v7 portfolio sample and aborted pre-freeze selection. The latter produced no scored result.
- `v7_regressions`: original world and door scripts and recorded outputs; host-supplied environment and grammar limitations remain.
- `v7_equilibrium`: actual external virtual-environment probe and separately executed donor tests.
- `v7_environment`: attempted live retrieval, including DNS failures.
- `v7_ci`: local workflow logs, wheel checks and syntax check. The GitHub matrix is not represented as executed.

Historical files are retained; evaluation outputs are written to separate paths. `tools/verify_v7_evidence.py` checks recorded task and prediction integrity rather than asserting benchmark success.

## v7 grounding extension (same unpublished version)

- `v7_grounding_baseline/`: exact pre-grounding manifest, archive identity and original copies of changed files; all other prior manifest entries remain unchanged.
- `v7_grounding/`: frozen protocols and raw primary, confirmation and fresh matched-grant refinement campaigns, including failed attempts, audits, observations, plans and lexical predictions. Pilot results are separate, not scored confirmation; some early pilots used evolving code.
- `v7_grounding_ci/`: local integrated workflow, wheel and compatibility validation records. Hosted GitHub execution is not claimed.

`tools/verify_grounding_evidence.py` replays the frozen scored campaigns and verifies historical preservation. See [grounding research and limitations](../docs/RESEARCH_V7_GROUNDING.md).

## v7 continuous semantic extension (same unpublished version)

- `v7_continuous_baseline/`: exact 727-entry grounded baseline manifest and original versions of the five changed files, plus project-owned prior revision research archives.
- `v7_continuous/`: frozen primary and confirmation raw records, original-world replay, source hashes, execution logs. Six arms share each world and heldout partition; counts across arms are repeated predictions, not independent tasks.
- `tools/verify_continuous_evidence.py`: baseline recovery, reference outcome and score verification, original-world exact replay; `--replay` additionally repeats both full campaigns.

## v8 developmental research candidate

`v8_baseline/` retains the exact v7 publication manifest and originals for every modified v7 tracked path. `tools/reconstruct_v7.py --verify` reconstructs and verifies the historical release in an isolated temporary directory.

`v8_development/` contains the frozen initial campaign, out-of-family challenge, source protocols and one preserved initial workspace source (the experimental learned scoring rule was subsequently disabled by default after unfavorable comparison). Run `python tools/verify_development_evidence.py --replay` to check and reproduce recorded results without replacing evidence. See `docs/DEVELOPMENTAL_COGNITION.md` for scope, negative findings and limitations.

## v8 objective-first initiative

`v8_initiative/` preserves the frozen 60-world protocol, source identities, measurement journals, simulated receipts, objective proposals and reference outcome checks. `python tools/initiative_campaign.py --check` verifies exact replay. See [initiative scope and results](../docs/INITIATIVE.md). These are authored simulations, not independent generalization evidence.

## v8 structural inquiry and transfer

`v8_transfer/` preserves the initial authored 24-task comparison, including negative transfer and failed recovery, its frozen source protocol and exact original solver. `v8_transfer_confirmation/` contains a fresh 16-task comparison across eight families/variants with the revised allocation and repair mechanism, raw source acquisitions, target observations, audit and held-out predictions, reference goal outcomes and monitoring records. `tools/verify_transfer_evidence.py` checks source identities and scores and can reconstruct the original solver for exact replay. `tools/transfer_confirmation.py --check` replays the confirmation. See [structural inquiry](../docs/TRANSFER_INQUIRY.md) for limitations; fixture roots are not independent real-world observers.

## v8 conditional development

`v8_conditional/` preserves the frozen protocol and raw records for 16 paired structural targets, six contextual grounding worlds, a model-derived intervention contrast and changed-law episode, and separate training and prospective method-selection studies. Both conditional arms lose aggregate coverage relative to the previous portfolio; contextual composition succeeds in four identifiable worlds; the learned method-selection rule fails confirmation. Run `python tools/conditional_campaign.py --check --workers 2` for exact replay. See [conditional development](../docs/CONDITIONAL_DEVELOPMENT.md). All new tasks are authored diagnostics.

## v8 reference-guided acquisition and revision

`v8_reference/` and `v8_reference_revision/` preserve frozen authored protocols, all prospective predictions and negative outcomes. Run `python tools/reference_campaign.py --check` and `python tools/reference_revision_campaign.py --check` to verify exact replay. See [reference learning](../docs/REFERENCE_LEARNING.md). Simulated receipt roots are not independent real-world sources.

## v9.0.0

`v9_baseline/` preserves the original v8 manifest and changed originals. `v9_development/` records the current opt-in finite-domain experiment, verification logs and custody digests of the private twenty-checkpoint research packet. Earlier evidence remains unchanged. See `../docs/COGNITIVE_DEVELOPMENT_V9.md` and `../docs/V9_RESEARCH_SCOPE.md` for conditions and unresolved research.

## v9 internal Stage 1

`v9_stage1/` preserves the full compressed deterministic campaign, raw class ledgers, test logs, verification output and the summary for [reflective reconstruction](../docs/V9_STAGE1_REFLECTIVE_RECONSTRUCTION.md). The intentionally incorrect misdeclared-sensor forecast is retained. These are scoped research measurements, not general intelligence scores.

## v9 internal Stage 2

`v9_stage2/` retains the full compressed final campaign, exploratory preflight evidence (superseded protocols), independent verification and test logs, and Stage 1 parent manifest with original copies of the changed files. See [functional embodiment](../docs/V9_STAGE2_FUNCTIONAL_EMBODIMENT.md) for negative controls and limitations. Run `python tools/verify_embodiment_v9.py results/v9_stage2/campaign.json.gz --replay` to audit and reproduce the final experiment.

## v9 internal Stage 3

`v9_stage3/` retains the final eight-seed campaign, exploratory one- and four-seed records, raw evidence, independent audit, tests, and recoverable Stage 2 manifest. The one-seed preflight used a superseded centralized scoring implementation; the final campaign includes worker-local scoring and coordination accounting. See [cognitive organization](../docs/V9_STAGE3_COGNITIVE_ORGANIZATION.md). Run `python tools/verify_organization_v9.py results/v9_stage3/campaign.json.gz --replay` for the final audit and exact replay.

## v9 internal Stage 4

`v9_stage4/` retains the final eight-seed experiment, its audit, replay and test logs, and recoverable Stage 3 parent manifest. A superseded preliminary campaign is retained separately; the final protocol charges both feature passes when collecting frozen source feedback and preserves valid alternative compressed representations during archive restore. See [continual intellectual development](../docs/V9_STAGE4_CONTINUAL_DEVELOPMENT.md). Run `python tools/verify_continual_v9.py results/v9_stage4/campaign.json.gz --replay` to verify the archived evidence and reproduce the deterministic campaign in the same runtime; compressed representation bytes can vary across zlib builds.

## v9 final Stage 5

`v9_stage5/` contains the final compressed two-seed integrated experiment, exact binary support audit with concrete countermodels, source/candidate and memory provenance, prior and focused test logs, independent verification, and Stage 4 recovery material. `preflight-rejected-source.json.gz` preserves an earlier rejected protocol using a factor-inexpressible training case and strict agreement; it is historical exploratory evidence, not the final replay target. Local CI command outcomes include timed-out replays and retries after producer/consumer ordering errors. See [Stage 5 integration](../docs/V9_STAGE5_UNIFIED_INTEGRATION.md).

## v10 milestone 1

`v10_baseline/` preserves the exact v9 manifest and changed originals. `v10_m1/` contains the frozen full public grid-composition campaign, exact evidence-first controls, exploratory relational-prefix follow-up, source/target work and scores, independent audit logs, and local regression logs. The earlier smoke protocol is labeled preliminary. All public evaluation results are negative for general learning advantage; the evidence-readout and authored recurrence controls are positive within their bounded contracts. See `docs/V10_MILESTONE1.md`. The experimental neural tensors are locally acquired numerical state, not third-party pretrained weights. Private Dot audit packets are not redistributed here.


## Version 10 milestone 2

`v10_m2/campaign.json.gz` is the frozen eight-seed intervention-procedure campaign; `summary.json` contains all scores and work accounting, including false calibration and unannounced drift. `preflight-initial.json.gz` is superseded exploratory schema, `preflight-expanded.json.gz` is the one-seed smoke before final replay. The independent audit, new CI smoke, prior and focused regression logs are retained. `parent/` contains the Milestone 1 manifest and original bytes of changed documentation and workflow files. See [milestone 2](../docs/V10_MILESTONE2.md).


## Version 10 milestone 3

`v10_m3/complete.json.gz` and `restricted.json.gz` are the two frozen four-seed paired campaigns, with complete raw traces, exact tool lineage, sham/restored/replay interventions, strong raw decision-tree controls and negative outcomes. `summary-complete.json` and `summary-restricted.json` retain per-arm work and scores. The earlier `preflight-initial.json.gz` uses a superseded protocol before the raw-tree controls and is not a final replay target. Audit/replay and test logs, the original Milestone 2 manifest and changed originals are retained. See [milestone 3](../docs/V10_MILESTONE3.md).

## Version 10 milestone 4

`v10_m4/reciprocal.json.gz` and `neural-selection.json.gz` are the final four-seed reciprocal repair and neural method-selection records; both contain complete prior reacquisition lineage and separate source/validation/target records. `summary-reciprocal.json` and `summary-neural.json` contain costs and outcome aggregates. `preflight-exhaustive-v1.json.gz` is historical one-seed exploratory evidence from an earlier exhaustive target protocol, not the final replay target. Logs and exact Milestone 3 parent inventory with changed originals are included. See [milestone 4](../docs/V10_MILESTONE4.md).


## Version 10 milestone 5 (final engineering handoff)

`v10_m5/` contains the final lifecycle and public ARC records, independent audit, regression and installation logs, cost and score summaries, the historical pilot summary, and exact Milestone 4 manifest recovery material. Public Balloons rule tables are reconstructed from documented definitions, not redistributed raw dataset rows. Public ARC was already exposed; no blind evaluation is claimed. See [milestone 5](../docs/V10_MILESTONE5.md).
