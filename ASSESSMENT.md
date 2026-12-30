# Capability verification

IX-Julius research objective 6: externally scored, reproducible measurement of the frozen cognitive runtime. **This is an assessment, not a certification of AGI.** The original release and all reasoning modules are unchanged. The assessment suite is a separate standard-library tool, with an inference child process that receives demonstrations and unlabeled target inputs, and an external scorer that retains target labels. There is no claim of a hostile-code sandbox or of independent third-party review.

## Run

Python 3.12 or 3.13. From a clean extracted release, create an authorized local checkpoint, then run the assessor outside the inventory:

```powershell
python -B -m julius unified init ../assessment-cognition.db --research-limit 128 --per-source 8 --internal-limit 8
python -B -m julius unified run ../assessment-cognition.db --steps 20 --seconds 120
python -B -m julius unified run ../assessment-cognition.db --steps 200 --seconds 180
python -B -m julius assess --system-root . --checkpoint ../assessment-cognition.db --out ../assessment-output --seed 13002552878649864297 --arc-zip arc17.zip
python -B assessment/mission_replay.py --system-root . --checkpoint ../assessment-cognition.db --experiment ../assessment-output --out ../mission-replay
python -B assessment/transfer.py --system-root . --checkpoint ../assessment-cognition.db --out ../transfer-output --seed 7876543
python -B -m unittest discover -s assessment -p test_assessment.py -v
```

Use a fresh output directory and checkpoint for each independent run. The last transfer seed above is an example; the exact evidence seed is in its protocol. The grader validates the system manifest and records the checkpoint, generator, inputs and key hashes before launching predictions. Assessment workers run in temporary directories; graders retain separate keys. Logs distinguish exact, wrong, abstention, unsupported, timeout and error. No test outputs are passed to the solvers; the public ARC archive was already present in the assessed release, so previous exposure cannot be ruled out. New random values do not make the curated rule families unknown to the assessor. There are no live external LLMs.

Optional `--arc2-zip` accepts a supplied archive with all 120 public ARC-AGI-2 evaluation JSON tasks under `data/evaluation/`. The parser is exercised with a synthetic fixture, but the actual ARC-AGI-2 dataset has not been run. ARC-AGI-3 requires a different interactive environment and action interface; no official score is claimed.

## Frozen release measurements (2026-12-29)

Baseline standalone archive SHA-256:
`74d93a354e8e500b3852f03cc3906ac0193ffd3483d21220901015c97b3bbf4c`.
All 2,265 indexed files verified. ARC source: same bundled public ARC-AGI-1 evaluation archive in both locations, 400 tasks, 419 individual outputs, SHA-256 `bb7456def057c490228853bd93190bf57d93f9111a895e2ac241f5e3bb3dbf38`. One answer per target, not an official pass@2 score. Full-task credit requires all target outputs to match. The strict synthesis interface permits 4–64 demonstrations and grids up to 6 by 6; the direct native primitive bypasses only that input gate, does not change its search algorithm. Parent scores are not integrated Julius scores.

| Public ARC-AGI-1 arm | Exact tasks / 400 | Correct targets / 419 | Wrong | Abstained | Unsupported |
|---|---:|---:|---:|---:|---:|
| Identity control | 0 | 0 | 419 | 0 | 0 |
| Native strict interface | 0 | 0 | 0 | 8 | 411 |
| Native direct primitive | 0 | 0 | 0 | 419 | 0 |
| Zero (default public adapter) | 0 | 0 | 0 | 419 | 0 |
| Vincent (expanded preferred) | 5 | 5 | 0 | 414 | 0 |
| Vincent (expanded full) | 4 | 4 | 0 | 415 | 0 |

Strict-compatible tasks: 5/400 (8 outputs); 263 excluded for demonstration count and 132 for grid shape, mutually exclusive first rejection reasons. No timeouts or worker errors in the measured run. Parent-specific budgets differ; results are not a compute-normalized comparison. Native uses a 14,000-candidate budget, Zero its existing 1,000-candidate default, Vincent its existing spatial policy.

### Fresh reasoning and transfer

84 fresh tasks, 300 unseen individual targets, split across 12 explicitly generated rule families. Native, generic, adaptive and actual unified mission dispatch each completed 42/84 full tasks and 150/300 targets; all other targets were withheld, none answered incorrectly. The identity/last-label control got 10/300 individual targets, zero full tasks. All broad successes were in affine, quadratic, cross-product, rotation, recolor and rotation/recolor composition. Nested absolute, modular, conditional, crop, mirror-extension and neighborhood rules were not solved.

A separate, deliberately **targeted** transfer experiment constructed new three-variable tasks in the acquired distance and squared-distance operator families. It did not train on or tune against the targets. Native and equally bounded generic controls withheld all 192 targets; adaptive achieved 148/192 correct, 2 wrong, 42 withheld, 24/32 fully solved. All 24 distance-plus-third, squared-distance-plus-third and squared-distance-times-third tasks were solved; the nested distance family was not fully solved. This is evidence of narrow compositional reuse, not arbitrary capability acquisition.

### Dialogue

24 native multi-turn cases through the coherent unified checkpoint. Automatic keyword/status rubric: 11/24. Manual review of every transcript removed one false positive (a definition of cold was incorrectly matched as a melting explanation), yielding 10/24 correct and 14/24 not correct. Structured quantity tracking, correction, referent resolution, dispute recognition, unknown location and a simple numeric expression worked. Paraphrased inventory, a word problem, general knowledge, sarcasm, analogy, spatial and temporal inference and counterfactual logic failed. One reviewer, not a blinded semantic-evaluation panel.

### Autonomous cognition

No supplied missions or user questions. First checkpoint: 146 committed actions (15 knowledge, 3 expansion, 128 research), 8 self-generated subjects, 7 externally audited hypotheses and 4 model-relative simulation hypotheses; 72/88 external targets correct, 16 withheld. The wider-budget run committed 441 actions (423 research), generated 11 subjects, validated 10 external-world and 9 simulation hypotheses, and then rested at the finite corpus boundary. A further invocation committed zero actions. Foreground runs took approximately 23 seconds in total for the two extended run invocations. External synthetic host score 80/88 correct, 8 withheld; internal model-relative score 72/88 correct, 16 withheld. The separately bundled expansion curriculum scored 84/94 adaptive targets versus 10/94 native and 28/94 generic. These are local controlled synthetic hosts, not open-world observations or multi-day cognition.

ARC-AGI-2: not executed (actual task set was not present in the available workspace or matching saved files). ARC-AGI-3: not executed (no interactive benchmark environment/adapter was supplied). No external/private ARC score, human-equivalence, spontaneous consciousness or unrestricted self-improvement is established. See official benchmark descriptions: https://arcprize.org/arc-agi/1 , https://arcprize.org/arc-agi/2 , https://arcprize.org/arc-agi/3 .

### Next research priorities

1. Expand from fixed grid transformations to relational objects, segmentation, rules over variable shapes, multi-step spatial planning, and independent evaluation of new abstractions.
2. Learn semantic representations and paraphrase invariance, not just expand phrase templates.
3. Improve transfer outside the retained operator families; diagnose abstention and wrong answers without fitting against the frozen evaluation targets.
4. Build a proper interactive benchmark adapter and evaluate official held-out environments when available.
5. Investigate sustained open-ended inquiry at new evidence boundaries; protect pause, stop and verification controls.

The separate evidence archive preserves original protocol commitments, raw predictions and keys, reviewed dialogue, per-case results, autonomous traces, command logs and exact release/package verification. It is not necessary to run Julius. The original assessment scripts are retained in the evidence; the release version strengthens manifest coverage and adds optional ARC-AGI-2 input handling, without changing the measured prediction paths.
