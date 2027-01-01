# Executive portfolio planning

The optional portfolio planner coordinates existing typed unified missions under
the caller's finite foreground action allowance. It compares alternative shared
prerequisites, plans dependent objectives together, accepts explicitly ordered
mission priorities, and recomputes its choice after each committed dispatch.
It does not infer user priorities, create new missions, execute generated code,
or change answer-validation and abstention rules.

## Use

In an initialized unified database with submitted missions:

```powershell
python -B -m julius unified plan unified.db --steps 23
python -B -m julius unified run unified.db --steps 23 --seconds 120 --planned
python -B -m julius unified results unified.db
python -B -m julius unified trace unified.db
```

To prioritize explicit existing mission IDs, repeat `--priority` from highest to
lowest priority (either before inspection or before execution):

```powershell
python -B -m julius unified plan unified.db --steps 23 --priority priority-task --priority secondary-task
python -B -m julius unified run unified.db --steps 23 --planned --priority priority-task --priority secondary-task
```

Those example IDs must actually exist in the checkpoint. Unknown or duplicate
IDs are rejected. Already completed IDs do not compete for remaining effort.
Priorities apply to that invocation, not to subsequent invocations. Connected
chat recognizes `Executive plan` as a read-only 32-action preview without
explicit priorities. The CLI accepts an explicit hypothetical allowance and
priorities. See [UNIFIED.md](UNIFIED.md) for initialization and source arguments.

## Planning algorithm

There are at most three shared prerequisite gates:

| Gate | Cost in successful dispatches |
|---|---|
| Knowledge acquisition | Remaining corpus passages, shared by all knowledge, association, and review missions |
| Curriculum expansion | Remaining rounds, shared by synthesis, understanding, dependent transfer, and open research |
| Research resolution | At most the remaining ASC allowance; open research may close earlier, after expansion |

Each mission resolution costs one dispatch. An understanding transfer also
requires its specific source mission to resolve if pending; every dependent
transfer shares that source. A semantic review requires the original semantic mission to resolve and the knowledge gate to be complete. Source completion is not a guarantee of a usable
model, and the transfer retains its existing withholding rules.

The controller enumerates every subset of these three gates (at most eight).
For a fixed gate set, it includes the dependency closure of the highest
priority mission if it fits, then the next priority, and so on. Filling the
remaining slots in submission order achieves the maximum count for that
priority vector: each remaining resolution costs one and any pending transfer
source precedes the transfer. Any unused gate is dominated by a smaller set.
This is an exact finite optimization of the modeled **upper-bound** dispatch
cost, not an exhaustive search over arbitrary plans. It does not need to
enumerate every subset of up to 64 lifetime missions.

The selected bounded alternative maximizes, in order:

1. Inclusion of each explicitly prioritized pending mission in the given order
   (lexicographic; a high-priority goal can beat many lower-priority goals).
2. Number of pending mission resolutions in the remaining budget.
3. Lower maximum dispatch cost, then earlier mission submission order.

Without explicit priority IDs, the objective is maximum bounded resolution
count within the supported graph. A bounded route takes precedence over an
uncertain one even when the latter has higher explicit priority. If none fits,
a single open research mission whose lower bound fits may be attempted,
with no claim of jointly closing other subjects. The forecast exposes these
uncertain options and the bounded alternatives. A research lower bound is
loose and does not imply that all subjects can jointly close that early.
Unfunded or unused alternatives are inspection data, not dispatched plans.

The actual next action follows the selected goal and any mandatory source.
A prioritized ready mission can be dispatched ahead of an earlier queued
mission in planned mode only. The existing immutable executive frame admits
the selected lane, and the existing native engine runs transactionally with
the original evidence and computation accounting. The entire plan is
recomputed after each committed action; changes in ASC subject closure and
mission completion can change the plan. No simulated result is committed as
evidence. An exhausted or unfunded portfolio pauses; a completed queue stops
even when background work remains available.

## Integrity and compatibility

Every planned action commits a forecast hash, ordered input priorities, next
lane and mission, intended goal, bounds, selected count, and bounded/uncertain
status. A separate executive marker is replayed alongside the receipt.
Checkpoint validation reconstructs historical pending missions, shared gate
counts and ASC readiness from committed history and recomputes the complete
portfolio. The lane and dispatched mission must match. Removing just the
marker or just the receipt is rejected. This protects internal consistency,
not identity or consent against a writer able to rewrite all state and history.

Ordinary and previously regulated execution remain available and use their
original scheduling policies and result contracts. New planned receipts
require this version of the runtime to load. Existing compatible checkpoints
need no migration. No new external repository or pretrained model is required.

## Limits

- Bounds concern dispatches to resolution, including unknown/withheld/disputed
  results, not correctness, elapsed time, information gain or CPU cost. The
  upper-bound claim assumes the host and atomic dispatches succeed.
- This maximizes modeled bounded resolutions for the existing typed graph,
  not every outcome under unknown ASC early-closure behavior or future new
  inputs. Earlier semantic dispatch can observe less acquired knowledge.
- Explicit priorities can deliberately reduce total completions. Short
  independent invocations may defer a long prerequisite; ordinary or regulated
  execution and larger explicitly authorized budgets remain available.
- Nonadmitted lanes are not aged during the planned mode. This is not
  global fairness, a learned general-purpose planner, unrestricted autonomy,
  subjective experience, self-preservation or proof of AGI. No extra resource
  allowance is granted; wall-clock checks are between atomic dispatches.

## Verify

```powershell
python -B -m unittest -v executive_tests
python -B -m julius verify
```

Tests include exhaustive independent subset enumeration on 1,000 small
generated graphs; a real shared-dependency counterexample; priorities, source
closure, bounded and uncertain research, mixed-history replay, time/rollback,
tamper detection, and read-only CLI/chat projection.
