# Prospective mission regulation

IX-Julius can optionally forecast whether a submitted mission can reach resolution
within a foreground action allowance. It uses the committed cognitive workspace,
not a separate database, a language model, or generated emotional statements.
This is operational anticipation of a budget shortfall, not subjective fear,
self-preservation, or a claim of consciousness.

## Use

With an initialized unified checkpoint and submitted missions (see [UNIFIED.md](UNIFIED.md)):

```powershell
python -B -m julius unified regulation unified.db --steps 12
python -B -m julius unified run unified.db --steps 12 --seconds 120 --regulated
python -B -m julius unified results unified.db
python -B -m julius unified trace unified.db
```

Custom source arguments are required on the run exactly as in ordinary unified operation.
In connected chat, ask `Regulation status` for a read-only 32-action hypothetical
forecast. The CLI allows a different hypothetical action allowance. Inspection
does not submit missions, change the checkpoint, start a process, or authorize work.

## Decision contract

A dispatch means **one** existing scheduler action: knowledge passage, curriculum
round, ASC research action, or mission resolution. The effective allowance is
the smaller of the explicitly requested remaining actions and the checkpoint's
remaining lifetime allowance.

| Pending dependency | Dispatch bounds to resolution |
|---|---|
| Ready semantic, integrated, or other ready mission | 1 |
| Knowledge or association | Remaining eligible corpus passages + 1 |
| Synthesis or understanding | Remaining curriculum rounds + 1 |
| Transfer from pending understanding mission | Remaining curriculum rounds + 2 |
| Open research | Remaining curriculum rounds + 1 to remaining ASC allowance for research, plus one mission dispatch |

For open research the lower bound is remaining curriculum rounds + 2; the
upper bound is remaining curriculum rounds + remaining ASC action allowance + 1.
ASC can close a subject early or rest. The forecast does not fabricate future
observations, count an unresolved hypothesis as proved, or guarantee that a
research question has a valid answer.

Options are marked `within_bound` (upper bound fits), `uncertain_fit` (only
the lower bound fits), or `blocked` (even the lower bound exceeds the allowance).
The controller selects a within-bound route before an uncertain one, then smaller
upper bound, lower bound, and earlier submission sequence. For ready missions
this agrees with the existing first-ready dispatch rule. It filters the actual
immutable executive frame to the selected dependency lane; the original action,
transaction, computation accounting, evidence gates, and mission execution then
run without bypass. The bounded forecast is recomputed after each committed
action. If no pending route can fit, the invocation stops with
`regulation_budget`, without spending an additional dispatch. If all missions
resolve, it stops even if background work remains available. A normal foreground
run without `--regulated` can still make incremental progress on longer tasks or
perform autonomous research.

## Integrity and limits

- Every regulated dispatch commits the allowed remaining action count, selected
  mission identifier, and a hash of the full known-input forecast alongside the
  original executive receipt. On checkpoint load the forecast is independently
  replayed using the committed mission chronology, component progress counts and
  retained ASC closure history. The admitted lane and actual mission identifier
  must agree. A separate admission marker in the scheduler receipt detects
  removal of just the regulation record (or just the marker).
  The original scheduler and result receipts remain validated.
  Forecasts do not expose question content or target labels. The read-only view
  additionally binds to the exact checkpoint snapshot. These are internal
  consistency checks, not digital signatures or proof against rewriting all
  state and history. Authorization is the foreground caller's responsibility;
  the local hash alone is not proof of the caller's identity or consent.
- The narrower admission frame can reset aging of nonadmitted lanes during a
  regulated run. This is intentionally mission-focused, not a fairness or
  globally optimal throughput guarantee. A sequence of short regulated
  invocations can repeatedly defer a long dependency; an ordinary run or a
  larger explicit allowance can advance it. No automatic budget extension.
- The bounds concern **resolution**, including unknown, disputed or withheld
  outcomes. They presuppose a valid host and successful component dispatches;
  they are not confidence in an answer, CPU estimates, wall-clock guarantees,
  or independent validation. Earlier semantic resolution can see less acquired
  knowledge than a later resolution. A dispatch can finish after the time
  boundary; no new action is started once the checked boundary has passed.
- The default unregulated path, existing checkpoints, original native engines
  and their evidence policies are retained. The optional controller does not
  alter neural population, protect itself from shutdown/deletion, acquire
  resources, execute arbitrary code, or start autonomous background work.
- The optional policy is deterministic and specific to the typed unified
  mission graph. It is not a general learned emotional or executive model.

## Reproduce

```powershell
python -B -m unittest -v regulation_tests
python -B -m julius verify
```

Tests cover forecast arithmetic, real lane dispatch, finite resource limits,
mixed-policy recovery, uncertain research, transfer dependency ordering,
transaction rollback and corruption rejection. The unchanged full verification
also runs the original semantic, associative, integrated and bundled engine tests.
