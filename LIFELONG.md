# Persistent neural cognition

The unified foreground runtime supports an explicitly submitted `lifelong`
mission on its shared native hybrid neural bank. This is distinct from
`population`, which reconstructs a fixed reservoir for each task.
The default bank has 22,000 units; all are instantiated in a resident object
during execution, with selective group recruitment and sparse prediction. The
bank is reused across compatible missions in the same executor. At process
exit no neurons continue to execute. A checkpoint stores the seed-defined
base plus the exact sparse parameter overlay and learned skill readouts;
reopening reconstructs those parameters rather than starting from scratch.

## Run

The existing six-bit and six-bounded-integer binary classification request
protocol is used without external models or network access. Each named skill
has immutable input domain; bank size is immutable after the first committed
lifelong mission. This example keeps the same checkpoint across processes:

```powershell
python -B -m julius unified init lifelong.db --research-limit 0
$request = Get-Content example-bits.json -Raw | ConvertFrom-Json
$missions = @(@{id="first";kind="lifelong";skill="bit-rule";request=$request;size=22000;groups=8})
[IO.File]::WriteAllText((Join-Path (Get-Location) "lifelong-missions.json"), (ConvertTo-Json -InputObject $missions -Depth 50), [Text.UTF8Encoding]::new($false))
python -B -m julius unified submit lifelong.db lifelong-missions.json
python -B -m julius unified run lifelong.db --steps 1 --planned --until-missions
python -B -m julius unified lifelong-history lifelong.db
python -B -m julius unified lifelong-audit lifelong.db
python -B -m julius unified workspace lifelong.db
```

Submit a new unique mission ID with the same skill to learn from additional
consistent examples, or a new skill for a different rule. The JSON array
contains objects with `id`, `kind` (`lifelong`), `skill`, `request` and optional
`size` and `groups`. The default group budget is eight. The unified checkpoint
supports at most 16 lifelong missions, 12 skills and 128 stored labeled rows per
skill; individual fitting actions use up to 40 retained fitting rows. Repeated
labels must agree. The existing request protocol requires 40 labeled training
rows for bits and exactly 10 for numeric inputs; audit and pool labels are
not learning inputs. New skill validation uses the final quarter of supplied
training rows (minimum two); prior guard rows are never used in fitting and
previously seen examples are not new validation.

Use `unified lifelong-recall CHECKPOINT SKILL INPUTS_JSON` with a JSON array
of six-component inputs to inspect the committed skill prediction without
training or claiming certified correctness. Connected chat recognizes
`Lifelong status`. This is a native numeric/binary learning mechanism, not
general natural-language learning.

## Local plasticity and admission

The recruited sparse readout and its direct encoder dependencies participate
in a bounded six-epoch comparison. The head-only arm trains only readout
coefficients; the plastic arm also differentiates the native gated integration,
attention and piecewise-linear spline interpolation with respect to encoder
coefficients, bias and spline knots. Discrete spike switches and knot segment
changes are treated as locally constant for differentiation. Both candidates
start from the same reference. Only selected output units and their direct
encoder dependencies receive gradients; no head needs the entire bank at
inference.

A plastic candidate must improve the new validation MSE over the reference
and head-only arm without adding classification errors, and must preserve
the observed classification error and MSE of every retained skill. Head
updates are similarly checked. A rejected candidate's parameter edits are
rolled back before commitment. With no novel validation, the existing skill
is recalled without additional fitting. This is not unbounded self-modification;
the runtime does not generate its own learning labels, resist shutdown or
alter its authorization. Fitting runs in an atomic foreground mission.

Workspace inspection and history report actual changed encoder and spline
unit counts, not a nominal count of learning units. The receipt chain
binds the ordered skill and parameter changes to frozen scores, validation,
control and retention evidence. Explicit lifelong audit re-executes the
chronological missions read-only, comparing results exactly on the running
interpreter. Commitments are local integrity checks, not signatures against
an actor who can rewrite the entire checkpoint. The original bundled
decision remains authoritative; neural fills can only address abstentions
under the population route's evidence gates.

## Evaluation and limitations

`python -B -m unittest -v lifelong_tests` tests derivative agreement, real
parameter changes, persistence, replay, guarded updates and rollback.
`python -B lifelong_benchmark.py` compares matched persistent and reset
banks on a deterministic six-stage synthetic stream, preserving target
labels outside both training and admission. It reports raw reference,
head-only and attempted-plastic predictions alongside committed predictions
and integrated gate decisions. These are controlled local experiments, not
independent evidence of AGI. The validation set selects among candidates;
its improvement alone does not establish held-out generalization. Retention
is checked only over recorded finite observations. Exact cross-platform replay,
unrestricted semantic learning and long-duration autonomous cognition remain
unestablished.
