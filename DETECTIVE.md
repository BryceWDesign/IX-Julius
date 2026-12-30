# Investigating incomplete and conflicting evidence

Run `python -B -m julius detective demo`. A simulated pump has no flow. A panel says the motor and alarm are off. Three hidden configurations fit the available reports if one reporting source can be unreliable. Julius asks for an independent alarm measurement. The demo host returns 1. Under those assumptions the motor has power and is jammed. Both panel statements can be wrong together. Clearing the jam restores flow without changing the heater in the supplied model. The cautious answer is unknown if the measurement itself could be wrong.

## Run a case in PowerShell

Use a trusted local SQLite store outside the repository. The example host already knows the alarm reading. In a new case provide only the measurement actually obtained.

```powershell
$db = Join-Path $env:TEMP ("julius-" + [guid]::NewGuid() + ".db")
python -B run23.py $db init --budget 12
python -B run23.py $db mode exploratory
$r = python -B -m julius detective start $db pump example-case.json | ConvertFrom-Json
$r.question
$r = python -B -m julius detective answer $db pump $r.receipt alarm 1 | ConvertFrom-Json
$r.answers
$r.cautious
```

Recover the saved report with `python -B -m julius detective show $db pump`. Use a new key for each investigation. Each issued question reserves one exploratory unit before the host replies. The final reserved reply is accepted even if it uses the last unit. A stale receipt, invalid bit, repeated answer or different node cannot advance the case. The store detects accidental changes and is intended for a trusted host. No external sources are queried.

For offline work try `python -B -m julius detective inspect example-case.json` and `python -B -m julius detective plan example-case.json example-investigation-plan.json`. The second command uses the explicit measurement history in the plan file. It does not automatically import a database report. In Python, use Case(spec).explain(replies) and Case(spec).robust(replies, goal, protected, controls). Offline replies are distinct authorized node/value pairs within budget, including alternative measurement orders for controls.

## What the evidence means

Supply 1 to 8 hidden binary roots, up to 32 topologically ordered Boolean equations in the [causal model format](COLLISION.md), up to 48 reports, 1 to 8 targets, up to 16 allowed measurements, a fault allowance of 0 to 3 sources and a question budget of 0 to 16. Each report has a source, node and integer value. Targets cannot be measured directly. The host is responsible for choosing meaningful targets and sensors and grouping reports that share an origin.

The investigator evaluates all root assignments through the existing causal simulator. A source conflicts with an assignment if any statement from it disagrees. Repetition under the same source cannot give it extra weight. Distinct IDs are treated as separate groups. A faulty group can be arbitrarily wrong. The investigator does not infer intent or independently establish provenance.

- alternatives lists every remaining root assignment with its conflicting sources, sorted by fewest conflicts. A low conflict count does not make a hypothesis true.
- answers reports only facts shared by all surviving explanations. Null means unresolved. resolved refers to the requested facts, even if other details remain uncertain.
- cautious requires agreement even if one extra source is faulty OR one measurement is discarded. It withholds everything on an inconsistent primary case. It does not cover both failures simultaneously.
- incompatible_sources identifies sources conflicting with every surviving assignment. conflict_core is an inclusion-minimal set of source groups inconsistent with the measurements and allowance, not necessarily the smallest possible set. Impossible measurements alone are reported separately.
- branches counts surviving assignments for replies 0 and 1. The planner considers each permitted measurement and a possible follow-up conditional on its reply. It minimizes the sum of unresolved target counts weighted by the number of assignments at each leaf, then disagreeing assignment pairs, then total measurement cost. Assignments have equal planning weight. These counts are not calibrated probabilities. A stop can mean no available measurement improves the two-step objective.
- The optional plan searches up to two root settings shared across all primary alternatives. A solution must satisfy the goal while preserving protected nodes in each world relative to that world's original values. It uses the primary fault assumptions, not the cautious extension. An empty list means no solution in bounds. Planning only simulates the supplied model.

## Paired evaluation

Run `python -B detective_audit.py` and redirect JSON lines outside the source tree. Development used seeds 45000 to 45009. Reported trials use 45100 to 45199, paired across five conditions. Each case contains six hidden bits, 18 derived gates, six report sources, three protected facts and up to three measurements. A separate gate evaluator checks the complete surviving assignment set and every primary consensus answer after every measurement. The hidden truth is used for evaluation and chosen measurements only.

Correct / wrong / withheld out of 300 facts per condition.

| Condition | Passive | Random informative | One step | Two steps | Cautious |
|---|---|---|---|---|---|
| Clean | 41 / 0 / 259 | 204 / 0 / 96 | 262 / 0 / 38 | 262 / 0 / 38 | 20 / 0 / 280 |
| One bad source | 62 / 0 / 238 | 238 / 0 / 62 | 269 / 0 / 31 | 277 / 0 / 23 | 31 / 0 / 269 |
| Same bad report copied 12 times | 62 / 0 / 238 | 238 / 0 / 62 | 269 / 0 / 31 | 277 / 0 / 23 | 31 / 0 / 269 |
| Two bad sources | 44 / 42 / 214 | 149 / 89 / 62 | 152 / 100 / 48 | 153 / 100 / 47 | 18 / 0 / 282 |
| First measurement wrong | 41 / 0 / 259 | 147 / 93 / 60 | 132 / 142 / 26 | 142 / 132 / 26 | 10 / 0 / 290 |

The full controls also include balanced splits, trusting all reports and deciding among explanations with the fewest conflicts. In the one-bad condition, trusting every report produced 85 correct and 48 wrong. Choosing among the least contradicted explanations produced 278 correct and 2 wrong. Two-step planning used 210 measurements versus 212 for one step and 230 for random selection. In 72 of 100 cases it isolated the faulty source. Repeated copies are a paired invariance test, not independent trials.

The cautious rule is deliberately conservative because these stresses fit its enlarged error model. Its low coverage is a real cost. In the bad-measurement condition even random selection outperformed the primary planner. No strategy establishes facts outside the model, handles arbitrary misinformation, or interprets natural language. This is an optional finite investigation tool. Existing live and neural paths are unchanged.
