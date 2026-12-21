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
