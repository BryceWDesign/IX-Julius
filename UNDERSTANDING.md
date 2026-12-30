# Native compositional understanding

IX-Julius implements a bounded, native generalization path alongside its previous reasoning, acquisition, conversational and autonomous cognition mechanisms. It induces typed programs or predicates from observed demonstrations, checks every proposed hypothesis against the observations, identifies disagreement, and can reuse a persistent mission's hypotheses on later inputs. It does not generate executable code, contact external model APIs, acquire permission to act outside its local authorized sources, or establish AGI.

## Run the new path

Python 3.12 or 3.13, no external packages. From the repository root:

```powershell
python -B -m julius understand solve example-understanding.json
python -B -m julius understand solve example-understanding.json > model.json
python -B -m julius understand transfer model.json example-understanding-targets.json
```

Use the following JSON request shape: `{"domain":"numeric","train":[[[2,5],3],[[4,1],3],[[5,5],0],[[8,2],6]],"targets":[[12,4],[2,7]]}`. The output includes the predictions and a data-only model. Existing learned operators may be supplied with `--checkpoint path/to/unified.db`; the native capability library is validated read-only and its digest is bound to the model. A supplied model is a hypothesis, not a proof or an authenticated third-party assertion.

The three supported domains are:

- **Numeric:** bounded integer expression composition, exact affine calibration, modular affine induction, residual decomposition, comparisons, piecewise branch inference, and optional validated prior macros. Candidate programs are typed trees, not executable source. The new search's default candidate budget is 30,000; it retains distinct visible behavior, prunes frontiers and is incomplete.
- **Grid:** native object segmentation (same-color and foreground connectivity), object extent, size rank, extraction, isolation, recolor, geometric transforms, holes, boxes, count and repeated structure, composed using bounded search. Input and output dimensions are 1–30 by 1–30, unlike the legacy synthesis contract. The default proposal budget is 3,500 with an additional visible-cell work bound. Heuristic beam pruning means the selected hypotheses are not exhaustive. No benchmark-specific task IDs or answer tables enter inference.
- **Relational:** finite typed facts `[predicate, subject, object]`, with an unlabeled query pair `[subject, object]`. Each example is a graph and Boolean label. Induce paths up to three edges, inverses, conjunction, disjunction and finite-world complement over arbitrary names. Default budget 14,000. Absence of an edge in a complete supplied finite example is not equivalent to falsity in the real world.

All requests accept 1–64 demonstrations and 1–64 target inputs, subject to validation and byte/shape bounds. Duplicate/overlapping inputs are rejected. For relational learning, each graph has at most 128 triples and the training predicate vocabulary has at most 12 symbols.

For every target, the engine answers only if every retained best-cost defined hypothesis agrees, otherwise it withholds the output. The search is bounded and semantically deduplicated on visible inputs; alternative explanations can exist outside the candidate set or the retained semantic representatives. Hypothesis agreement is not a probability or proof of correctness. The result exposes search truncation, ambiguity, and candidates to query for additional evidence. At most 64 retained programs can be transferred, and no model is transferable if the retained set exceeds the export limit. A transfer predicts from the stored hypothesis set, without a new label or search; it may fail on a new domain or distribution.

## Unified runtime and native chat

Existing missions and checkpoint schema are retained. To submit a new `understanding` mission use:

```json
[
  {
    "id": "mirror",
    "kind": "understanding",
    "domain": "grid",
    "train": [[[[1,0]], [[1,0,0,1]]], [[[2,3]], [[2,3,3,2]]]],
    "targets": [[[4,5]]]
  }
]
```

Submit via `python -B -m julius unified submit cognition.db mission.json` then `python -B -m julius unified run cognition.db --steps 64 --seconds 120 --until-missions`. The scheduler waits for its validated acquisition library to finish and records the source anchor and result receipt. After the source mission is submitted, a separate mission may reference it:

```json
[{"id":"mirror-reuse","kind":"understanding_transfer","source":"mirror","targets":[[[6,7,8]]]}]
```

The transfer waits for completion, binds its source to the original mission receipt, and never executes a generated program outside the typed evaluator. Use `unified results` to inspect both receipts.

New semantic dialogue supports explicit `Understand:` clauses, with persistent per-chat scenes. Native multi-clause questions are automatically routed only if fully parsed. Examples:

- `Understand: Every dax is a wug. No wug is a tev.`
- `Understand: Ada is a dax.`
- `Understand: Is Ada a tev?`
- `Fay is east of Gai. Gai is north of Han. Which direction is Fay from Han?`
- `If every dax is a wug and no wug is a tev, can a dax be a tev?`

The parser requires fully recognized clauses. Hypothetical facts are not written to persistent memory. Categories are chained with explicit positive and negative evidence, strict precedence is transitive, contradictory orderings and category facts are reported, directional reasoning does not assume equal distances, and a missing factual proof is unknown rather than false. `Understand: reset` clears only the semantic scene. More general ordinary English, causal reasoning, world facts and pragmatics remain limited; this is not unrestricted prose understanding.

## Evidence from the frozen Level 6 comparison

The previous standalone ZIP's SHA-256 was `a227cb268b6597e48d79c2a02d9c1b9447b676c3309d0896bffd9190f2ea05dd`. All 2,272 original indexed files were verified. The old direct adaptive engine was evaluated with its existing 14,000-candidate budget; the new typed algorithms have the domain-specific default budgets above. Prior exposure and differing algorithms/budgets limit fair compute-normalized interpretation. New demonstrations were generated only after learner implementation; cases and grader keys were committed before inference, target and transfer labels withheld. The challenge families are intentionally diagnostic, not a calibrated independent benchmark.

| Evaluation | Prior | New |
|---|---:|---:|
| Identical Level 6 fresh full tasks | 42/84 | 72/84 |
| Identical Level 6 fresh target predictions | 150/300 | 266/300 |
| Previously reviewed dialogue | 10/24 | 13/24 |
| Public ARC-AGI-1 full tasks, native direct | 0/400 | 4/400 |
| New numeric tasks | 10/45 | 40/45 |
| New grid tasks | 10/50 | 45/50 |
| New relational tasks | unsupported | 28/35 |
| New structured semantic dialogue | 0/30 | 30/30 |

On the fixed 300 reasoning targets, the new system gave 266 correct, 2 wrong and 32 withheld (old: 150 correct, 0 wrong, 150 withheld). On the 130 new non-dialogue tasks it gave 515/585 correct individual targets, 8 wrong, 62 withheld. Subsequent transfer of the same induced models to 465 newly separated inputs yielded 411 correct, 4 wrong, 50 withheld, with 113 of 130 complete transfer tasks. Of these, the numeric/grid-only transfer baseline was 20/95 complete tasks (the baseline has no relational induction interface). The new semantic dialogue set is deliberately phrased in its supported grammar; it is not freeform language coverage.

On the public 400-task ARC-AGI-1 evaluation split (419 outputs), the new native engine gave 4 correct, 3 wrong, 412 withheld. The baseline native direct/adaptive engine was 0/400 and the bundled Vincent preferred adapter was 5/400. This is one guess per output, with public dataset exposure possible, not an official/private competition score. ARC-AGI-2 and ARC-AGI-3 were not run. The new ARC result remains weak.

A deterministic public-ID/family sample of 34 missions was replayed through actual checkpointed unified scheduling, including 8 ARC tasks. All 34 prediction sets matched direct inference. A further 26 transfer missions all matched direct transfer; all 26 source receipts were verified. These replays demonstrate integration, not additional independent successes.

The fixed dialogue rubric produced 14/24; manual review removes the same causal-keyword false positive found in Level 6, leaving 13/24. New correct cases are the supplied-prior logical exclusion, temporal and spatial tasks. Paraphrase, general factual knowledge and arbitrary causal explanation remain unsupported/incorrect.

The separately delivered evidence archive includes both systems' raw outputs, committed protocol, target keys, source hashes, per-family results, failed and abstained cases, real mission and transfer receipts, tests and archive integrity results. To reproduce the fresh plus fixed comparison, use `understanding_assessment/run.py` with extracted prior/new roots, the previous assessment's checkpoint and experiment inputs, the recorded seed and a new output directory. `understanding_assessment/mission_replay.py` executes a preselected cross-family sample through the actual scheduler. The previous `assess` command remains intact as a legacy comparison.

**This is a concrete bounded implementation of the generalization objective, not completed human-level generalized understanding or AGI.**
