# Selective hybrid neural population

For the separate shared-bank branch with guarded encoder and spline learning, see [persistent neural cognition](LIFELONG.md). This guide describes the fixed, task-local path.

The native hybrid reservoir now has an explicitly selected population path
with up to 22,000 instantiated units. The original `neural` path retains its
999-unit default, 4,096-unit maximum, checkpoints and local-plasticity
behavior. The larger path is a task-local, fixed-reservoir experiment with a
learned sparse readout and group recruitment, not a change to every Julius
reasoning engine.

## Operation

```powershell
python -B -m julius population example-bits.json
python -B -m julius population example-bits.json --size 999 --groups 8
python -B -m julius population example-bits.json --strategy fixed --groups 8
python -B -m julius population example-bits.json --strategy full
python -B -m julius population example-classification.json
python -B -m unittest -v population_tests
```

Default size is 22,000, and the default recruitment budget is eight groups.
The command accepts the existing six-bit or six-bounded-integer binary
classification request with disjoint training, audit, pool and target inputs.
Numeric inputs require exactly ten training examples and at most four audit
examples. The existing live label/input budgets are checked before neural
allocation. No target labels may be submitted. The new command has no network
dependencies and does not install a background service.

The default population contains 595 groups (594 of 37 units and one of 22).
Every unit has its own deterministic initialized encoder, six input
coefficients, interaction mask, eight distinct neighboring encoders and
eight five-knot spline edges; the group topology contains 176,000 directed
peer connections. The native leaky integration, two-tick spiking, scalar
attention, spline and gated activation equations are unchanged. This is
not a biological simulation or a full transformer.

## Recruitment and computation

All groups are screened on labeled **training examples only**. At up to the
explicit group budget (1–32), the recruiter considers every yet-unselected
group. It centers the unit activations and signed label residual, computes
the squared residual reduction of a one-coordinate least-squares fit,
selects the group containing the best unit, and updates the screening
residual. Ties follow original group and unit index order. Zero useful
reduction ends recruitment; a constant-label task can use only a bias.
The screening columns are discarded except the selected groups, whose
features feed the original bounded sparse coordinate readout. The readout
learns coefficients, not new unit encoders or spline knots. Its maximum
of sixteen coordinate updates bounds the number of nonzero output units.
There is no per-unit local plasticity in this path.

`fixed` examines only the evenly spaced groups for the same group budget,
without supervised selection; `full` fits the same readout over every group.
All modes calculate exact native unit features. The full strategy explicitly
ignores the group budget. The report distinguishes instantiated population,
screened unit-example evaluations, screened groups, screening dot products,
recruited groups, fitting units and actual sparse-inference encoder/output
counts; the latter are not the number used for screening or fitting.
Only output units and their direct encoder dependencies are evaluated for
a frozen prediction. These counts are operation counts, not wall-time or RAM
guarantees. A large recruited bank can take longer to train than a small or
fixed bank. Group allocation is task local, not persistent neural growth.

Every score for audit, pool and protected targets is computed before any check
label is used for admission. The unchanged bundled Zero/Vincent/direct route
selects the original probes and remains authoritative. A proposed neural
fill needs a consistent training readout, correct non-tied audit/probe
predictions, target margin at least 0.10, no parent disagreement and abstention
by all original routes. No existing combined decision is replaced.
A margin is not calibrated confidence; observed checks do not prove unseen
accuracy. The raw and integrated metrics must be distinguished.

## Unified cognitive organization

Submit a typed mission in the existing foreground runtime:

```powershell
python -B -m julius unified init population.db
$request = Get-Content example-bits.json -Raw | ConvertFrom-Json
$missions = @(@{id="neural-task";kind="population";request=$request;size=22000;groups=8;strategy="recruit"})
[IO.File]::WriteAllText((Join-Path (Get-Location) "population-missions.json"), (ConvertTo-Json -InputObject $missions -Depth 50), [Text.UTF8Encoding]::new($false))
python -B -m julius unified submit population.db population-missions.json
python -B -m julius unified run population.db --steps 1 --planned --until-missions
python -B -m julius unified population-history population.db
python -B -m julius unified population-audit population.db neural-task
python -B -m julius unified workspace population.db
```

Alternatively create a JSON array with an object containing `id`, `kind`
(`population`), `request` (the inline existing request object), and optional
`size`, `groups`, `strategy`. The request is validated atomically at
admission. Up to eight lifetime population missions can be admitted within
the existing 64-mission checkpoint capacity. These are immediately eligible
typed missions and participate in the existing executive, regulation and
planning modes; no separate executor or authority is introduced. An action
is atomic and can take appreciably longer than other mission types; the
cooperative time budget is checked between actions, not during fitting.
Failures roll back the whole action. The workspace and connected local chat
(`Population status`, `Mission: neural-task`) inspect committed state only.
The neural bank is reconstructed for each task rather than stored as an
always-active object or a new global memory authority. No mission is
spontaneously created by this component.

Request, training, model, frozen score, source-manifest and unified mission
anchors bind receipts. Normal checkpoint reading verifies the commitments
and recomputes admission arithmetic without re-fitting. Explicit
`population-audit` fully re-executes the native population and bundled
engines, demands an identical result, and does not modify the checkpoint.
A standalone JSON result is similarly replayable on the same interpreter
and platform via `population REQUEST --verify-receipt RESULT`, with the
original size, group and strategy options. SHA-256 commitments are local
integrity checks, not signatures or independent proof against a writer who
can rewrite the entire state. Exact cross-platform floating point replay
has not been established.

## Evaluation

`python -B population_benchmark.py` runs paired synthetic bit and integer
classification tasks with a seeded partition, protected target labels,
999-unit recruitment, 22,000-unit recruitment, 22,000-unit fixed groups and
22,000-unit all-group controls; the bit tasks also report a raw product-basis
control. The native bundled output is recorded once per case, and all neural
scores and gate decisions are retained along with independent target
scoring. Random labels are a negative control. The narrow six-input domains
and synthetic partitions are not a general intelligence benchmark.
The population count is a software design parameter, not evidence of
AGI, consciousness or biological equivalence. Whether a larger bank improves
held-out performance must be measured, and no monotonic benefit is assumed.
