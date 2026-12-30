# Autonomous cognitive capability expansion

IX-Julius can acquire bounded, reusable arithmetic and grid reasoning abstractions from authorized experiments, retain them in a persistent capability library, and apply them in new tasks. It proposes programs as **inert typed data**, not new executable Python code. The native evaluator and permission boundaries remain fixed.

This implements a bounded form of computational capability expansion. It does not establish recursive general self-improvement, general intelligence, or the ability to invent an unrestricted instruction set.

## Run the experiment

From the extracted repository:

```powershell
python -B -m julius genesis expansion run abilities.db --rounds 1
python -B -m julius genesis expansion status abilities.db
python -B -m julius genesis expansion run abilities.db --rounds 2
python -B -m julius genesis expansion library abilities.db
python -B -m julius genesis expansion trace abilities.db
python -B -m julius genesis expansion evaluate abilities.db
```

The default curriculum is a synthetic composition-transfer laboratory, `example-expansion.json`. The first two rounds provide opportunities to discover reusable operators and learn deeper ones. The third is a negative control. Actual promotions depend on training, audit, fresh transfer and regression outcomes—not on round names. No accepted operator is preinstalled in an empty checkpoint.

The learner uses a user-authorized local curriculum; it does not discover files or websites by itself. The operators are chosen autonomously from task evidence. The runtime stops at the requested round budget, an exhausted curriculum, or a wall-clock check between complete atomic rounds. A single round can outlast the requested seconds. Ctrl+C discards the unfinished transaction; completed rounds are durable. No service, automatic startup, hidden activity or code self-modification is installed.

## How new capabilities are acquired

1. **Discover:** select a consistent existing native expression or (when the native grammar is exhausted) a new composition using already promoted capabilities. Freeze one candidate from training rows only; audit on unseen examples. A candidate must predict every audit example and the audit must contain contrasting labels.
2. **Abstract:** normalize a discovered nontrivial arithmetic expression into a parameterized expression with contiguous variables, or retain a multi-operation grid pipeline. Deduplicate structural and finite behavioral fingerprints. No arbitrary source text, shell instruction, generated executable code, network action, or file operation can appear in a capability.
3. **Propose:** select at most one candidate per domain per round, prioritizing the largest audited nontrivial candidate. A proposed library is separate from the retained library.
4. **Test marginal benefit:** compare the retained library against the retained library plus that candidate on fresh tasks of its own domain. Use the same candidate-search limit for both. Require at least one newly fully solved task, positive correct-target gain, zero lost previously correct predictions and zero newly wrong predictions. Also recheck earlier gates for regression. Each domain's fresh gate is used only once for promotion. A candidate with no same-domain gate cannot pass.
5. **Promote or reject:** only a passing candidate enters the retained library. A failed proposal does not mutate the prior library. Each receipt records its training candidate, audit results, gate scores, losses, new errors, gains, decision and before/after identities. Retained capabilities can themselves appear inside a subsequently discovered larger capability.
6. **Transfer:** query a new unlabeled target task or explicitly import the retained library into Level 1 ASC as an additional representation when its base grammar and polynomial fallback cannot fit observations. Holdout tasks are excluded from the promotion policy.

These are abstracted programs assembled from existing typed primitives. They create new reusable compositions beyond the original one/two-operation grammar and can change which problems are reachable under a finite search budget. They do not add arbitrary new fundamental arithmetic semantics.

## Input contract

A curriculum JSON file has this structure:

```json
{
  "schema": 1,
  "rounds": [
    {
      "id": "round-name",
      "discover": [
        {"id":"d1","kind":"numeric","train":[[[1,2],1],[[5,1],4],[[0,2],2],[[3,2],1]],"test":[[[2,5],3],[[7,3],4],[[1,1],0],[[8,1],7]]}
      ],
      "gate": [
        {"id":"g1","kind":"numeric","train":[[[3,1],4],[[5,2],9],[[0,1],1],[[3,3],0]],"test":[[[3,7],16],[[8,4],16],[[0,3],9],[[9,9],0]]}
      ]
    }
  ],
  "holdout": [
    {"id":"h1","kind":"numeric","train":[[[3,1],8],[[5,2],18],[[0,1],2],[[3,3],0]],"test":[[[3,7],32],[[8,4],32],[[0,3],18],[[9,9],0]]}
  ]
}
```

This example illustrates the format, not a guarantee that such sparse examples pass the gate. Use diverse observations. A task contains 4–64 labeled training rows and 4–64 disjoint labeled test rows. Numeric inputs are one to three bounded integers; grids are rectangular 1–6 rows/columns with cell values 0–9. A curriculum allows 1–12 rounds, 1–12 discovery and gate tasks per round, and 1–12 held-out tasks. Duplicate task IDs and identical complete task datasets under a different partition/order are rejected. Labels for an audit, gate or holdout are processed by the host, never by the synthesis function. This is software-level partitioning, not a cryptographically isolated evaluator or a guarantee that a user-created curriculum has no semantic leakage.

For custom data:

```powershell
python -B -m julius genesis expansion run abilities.db --curriculum my-curriculum.json --rounds 3 --budget 14000
```

The checkpoint pins the curriculum identity and search budget. To authorize more rounds, append to the curriculum without modifying existing rounds or holdout, then invoke with `--append`. Starting a new checkpoint is required to change existing data or the budget. The SQLite checksum and promotion-lineage validation detect accidental modification and inconsistent library contents; they are not a malicious-host security boundary.

## Use retained abilities on a new task

The target file contains `kind`, `train` (labeled rows), and `targets` (unlabeled inputs). See `example-expansion-task.json`.

```powershell
python -B -m julius genesis expansion solve abilities.db example-expansion-task.json
```

Optional `--mode native` and `--mode generic` are controls; default `adaptive` uses the retained library. All modes retain native grammar priority and the existing polynomial fallback; the adaptive and generic modes explore additional candidates only when the original grammar is exhausted without a consistent program.

The output reports matched programs, tested candidate count, fit-row evaluations, search stage, whether the bounded enumeration completed, a representative candidate and consensus predictions. An answer is withheld when retained consistent programs disagree or none match. Consensus only concerns the examined candidates; a finite search can miss a better explanation and can confidently fail under a distribution shift.

## Integrate with spontaneous cognition

```powershell
python -B -m julius genesis research run expanded-asc.db --capabilities abilities.db --steps 24
python -B -m julius genesis research status expanded-asc.db
python -B -m julius genesis research evaluate expanded-asc.db
```

The explicit read-only import pins a validated snapshot to a new ASC checkpoint. Existing ASC checkpoints and the ordinary no-import path have unchanged behavior. If resuming an imported checkpoint, omit the flag or supply the same retained-library identity. To use a materially changed library, initialize a new ASC checkpoint. The expanded data programs use the same native evaluation, question selection, audit and internal simulation mechanisms; they do not bypass evidence validation. Level 2's knowledge graph and Level 3's symbolic capability library remain separate; prose claims are not automatically turned into computational operators.

## Reproducible assessment

```powershell
python -B -m unittest -v expansion_tests
python -B expansion_benchmark.py --trials 12 --out expansion-results.json
python -B -m julius verify --native-only
```

The multi-seed assessment varies training and unseen inputs in a fixed set of composition families. The frozen-native control uses the original ASC grammar. The unguided control gets the same maximum candidate-search budget but grows grammar expressions without learned abstractions; a first-round-only ablation quantifies the effect of the second layer of learning. The adaptive arm receives an equal candidate cap, not necessarily identical actual work. Raw candidate counts and fit-row counts are reported. Acquisition and validation have separate upfront overhead, so this experiment cannot claim whole-system speedup or a wall-clock acceleration.

The search is capped at 30,000 candidate trials per task (14,000 by default), at most 12 times that number of generator visits, 28 nodes and depth 8 for arithmetic programs, length 8 for grid pipelines and at most 16 retained capabilities. Symbolic computation uses only the original fixed operators. The optional ASC fallback has a separate fixed cap of 12,000 additional candidate trials and 120,000 generator visits per fitted record. Neither runtime runs in the background.

This experiment does not imply performance outside the tested numeric and grid families. Independent shifted-label testing can produce confident errors despite successful promotion. The validation gate limits measured regressions, not all future regressions. Neither language comprehension, unrestricted self-research, autonomous neural architecture development, nor general AGI capability is demonstrated.
