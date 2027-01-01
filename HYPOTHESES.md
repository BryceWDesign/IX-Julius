# Native source-group hypothesis reasoning

Acquired evidence can be conflicted, provisional, corroborated or insufficient.
A single current answer does not show how it depends on sources. The unified
runtime can now form alternative, model-relative evidence worlds and compare
conditional outcomes without changing actual knowledge. Its assumptions are
explicit exclusions of source groups, not new asserted facts, estimates of
falsehood, votes about credibility, or claims of real-world causation.

## Inspect and run

From the extracted repository root (Python 3.12+), keep the database and mission
files outside the repository. The bundled local corpus is synthetic. To gather
some knowledge and ask Julius to propose questions from it:

```powershell
python -B -m julius unified init unified.db --research-limit 0
python -B -m julius unified run unified.db --steps 16
python -B -m julius unified hypothesis-plan unified.db --limit 2
python -B -m julius unified queue-hypotheses unified.db --limit 2
python -B -m julius unified run unified.db --steps 2 --planned
python -B -m julius unified hypothesis-history unified.db
python -B -m julius unified results unified.db
```

Alternatively, submit a specified question as a normal mission:

```json
[{"id":"meridian-sensitivity","kind":"hypothesis","question":"What is the color of Meridian?","withdrawals":2}]
```

Then run `python -B -m julius unified submit unified.db missions.json`, use
`unified inquire unified.db --steps 4` to investigate the pending question if
more authorized evidence is available, and dispatch the hypothesis mission with
`unified run unified.db --steps 1 --planned --priority meridian-sensitivity`.
A simulation can run against partial acquired knowledge; the corpus need not
be exhausted. Results refer only to the acquired snapshot, not unread sources.
The existing semantic mission and review mechanisms remain distinct. Connected
chat `Hypothesis status` and `Mission: meridian-sensitivity` inspect committed
results, without triggering research. `hypothesis-plan` is a read-only preview;
`queue-hypotheses` admits requests but does not run them. Ordinary, regulated and
planned foreground dispatch all use the existing unified mission lane.

## Internal question portfolio

The planner uses the existing question-directed inquiry goals (submitted
questions, acquired uncertain memory and intermediate taxonomy questions). It
proposes only typed questions that have relevant acquired evidence and fit the
simulation bounds. It ranks disputed questions first, unknown questions with
relevant evidence and inferred answers next, then corroborated and provisional
questions; mission-linked questions and group coverage break ties. This is a
bounded heuristic, not a prediction of which beliefs are wrong. The plan and
queue response expose origins, the exact relevant-slice digest and selected
requests. The committed mission stores the question and withdrawal limit, not
the pre-admission portfolio; its actual execution is bound to the acquired
snapshot at dispatch. A pending question or a previously pair-tested identical
question/evidence slice is not proposed again. New relevant evidence can
justify a new test; an unrelated acquired passage does not. A user may still
explicitly submit a distinct mission within the lifetime cap. The bounded
portfolio does not autonomously create a background process.

## How the worlds are formed

- The native typed query grammar supports `Define`, `Lookup`, `Is X a Y?`,
  and `What is the ATTRIBUTE of X?`, with an optional ` | scope=NAME`.
- An already revoked source remains excluded. All active evidence from a
  selected source group is removed together within each hypothetical world.
  The underlying authorization, actual claims, consumed passages and receipts
  are unchanged. Sources in the same group are not separate failure units.
- For direct questions, retain all matching-relation claims (including
  contradicting alternatives). For taxonomy queries, use a conservative
  forward/backward distance cone through all actually observed positive edges,
  including disputed and provisional edges. Keep direct negatives and every
  potentially relevant positive/negative edge within the native eight-edge
  inference bound. Removing reports cannot create new positive observations.
- Enumerate the zero-withdrawal world plus all individual groups and all
  unordered pairs (or just individual groups if requested). Run the actual
  native catalog and query for each world; do not use a predicted confidence
  score or majority vote. The native independence, conflict, and corroboration
  rules remain exactly the same. Requisite inference premises can change, or a
  previously blocked inference can become available conditionally.
- The result separates **verdict fragility** (status or conclusion-set change)
  from **conclusion-set fragility** (different retained claims). World records
  include excluded groups, a compact assessment digest, exact native query
  digest, and premise claim IDs. Alternative outcomes record inclusion-minimal
  withdrawal sets yielding that specific outcome. No monotonicity assumption
  is made; further withdrawals can restore or destroy an answer again.

`minimum_verdict_change` and `minimum_conclusion_change` are counts within the
specified bound, not failure probabilities. `null` indicates no change found
within that bound (or no evaluated evidence, if withheld). `invariant_within_bound`
means identical modeled verdict, even when that verdict is disputed; it does
not imply true, correct or reliable. No relevant evidence remains unknown and
is not labeled robust. A `capacity_exceeded` result withholds all simulation
worlds rather than truncating evidence and claiming robustness.

## Limits, persistence and verification

At most ten relevant groups, 64 distinct relevant acquired claims, 160 relevant
acquired evidence rows, two excluded groups per world, and 56 worlds per
mission. A maximum of eight lifetime hypothesis missions is admitted per
unified checkpoint (also subject to the existing global mission and action
limits). Hypothetical results are non-executable data. They cannot create
claims, revoke sources, change goals outside the admitted queue, prolong the
invocation, or bypass existing engine and source authorization. The explicit
foreground runtime can pause between bounded actions; it is not a real-time
hard deadline within an action. No additional artificial neurons, model,
external services or repositories are required.

The mission result and receipt commit atomically, and on load each completed
hypothesis is replayed against the reconstructed acquired knowledge immediately
before its original dispatch. A subsequent acquisition does not rewrite the
prior simulation; the history marks its snapshot as stale. Full replay is a
consistency check, not cryptographic authentication against an actor able to
rewrite the entire ledger and source trust roots. `python -B -m unittest
hypothesis_tests -v` exercises joint withdrawals, latent premises, scope,
cycles, limits, nonmutation, autonomous question proposal, queue duplication,
rollback, checkpoint replay and integrated chat/CLI. Full verification runs
with `python -B -m julius verify`. The model covers typed local evidence only,
not general causal reasoning, arbitrary hypotheticals, external scientific
experiments or demonstrated AGI.
