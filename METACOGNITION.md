# Native semantic evidence review

A semantic mission may resolve before all authorized local passages have been
examined. The metacognitive review mechanism identifies evidence drift for its
original question, proposes a bounded review portfolio, and re-runs the native
semantic resolution path against the completed corpus. It commits a new result
and receipt without editing the original decision or claiming that agreement
implies truth.

## Run a review

The example uses the supplied synthetic knowledge corpus; keep the checkpoint
and mission file outside the release directory. Save the following array as
`questions.json`:

```json
[{"id":"meridian-color","kind":"semantic","question":"What is the color of Meridian?"}]
```

```powershell
python -B -m julius unified init unified.db --research-limit 0
python -B -m julius unified submit unified.db questions.json
python -B -m julius unified run unified.db --steps 1 --planned
python -B -m julius unified reflection unified.db
python -B -m julius unified run unified.db --steps 64
python -B -m julius unified reflection unified.db
python -B -m julius unified queue-reviews unified.db --limit 4
python -B -m julius unified run unified.db --steps 32 --planned
python -B -m julius unified reflection unified.db
python -B -m julius unified results unified.db
```

The early resolution is retained. The corpus contains conflicting observations
of Meridian's color. After acquisition, the read-only reflection reports
direct evidence drift; explicitly invoking `queue-reviews` admits a bounded
set of review missions. Only the subsequent foreground run resolves them.
The effective answer can report competing claims rather than select a winner.

Alternatively, submit a specific review using the ordinary mission queue:

```json
[{"id":"meridian-recheck","kind":"review","source":"meridian-color"}]
```

The source must be a previously submitted semantic mission (pending or
complete), not an item in the same submission batch, a research discovery, or
another review. A review waits for the source's completion and all remaining
authorized knowledge acquisitions. It costs one additional mission dispatch
after those prerequisites. The ordinary, regulated, and planned schedulers
all honor the dependency; the latter two account for its dispatch cost.

## Reflection and admission

`unified reflection CHECKPOINT` is read-only. For each completed semantic
mission it reports the immutable historical receipt, whether its snapshot is
current, the direct knowledge-query status before and after acquisition,
whether that query's structured evidence changed, and the effective assessment
with its receipt. A changed global snapshot alone is not proof of relevant
evidence drift. If the direct query did not change, the projection explicitly
says so. This triage covers the existing bounded knowledge-query grammar; it
cannot detect all possible dependencies of a natural-language answer.

`queue-reviews` is an explicit admission operation, not a background agent.
It chooses eligible, previously unreviewed semantic decisions with changed
direct evidence (or a mismatching prior source binding), ranking newly
disputed queries first, acquisition of an answer previously unavailable from
the catalog next, then submission order. The caller controls the limit
(1–16; default 4). The runtime enforces at most one review per source, 16
reviews and 64 total missions per checkpoint, as well as the existing
lifetime action and wall-clock bounds. Admission uses no cognitive actions,
is atomic, and does not execute a review. Ordinary acquisition does not
silently queue new missions. A manually submitted review may examine a case
even if automatic triage found no direct evidence drift.

Connected chat accepts `Metacognitive status` and `Review: meridian-color`.
Both inspect the unified checkpoint read-only. The latter gives the latest
reviewed assessment (or the explicitly identified original, if no review
completed). `Mission: meridian-color` still gives the immutable original.
The full nested reviewed result and evidence is available through
`unified reflection` and `unified results`.

## Evidence and verification

- The original question and original receipt are bound to the review, together
  with the historical and current knowledge anchors. Historical knowledge is
  reconstructed only by reversing the unified runtime's append-only
  acquisition suffix, retaining any imported base and its revocation state;
  the reconstructed fingerprint must match the recorded knowledge anchor.
- Both the first resolution and the review call the same native semantic
  pipeline, with no web access or external language model. A review embeds
  the full reconsidered output with its native evidence and semantic analysis.
  It reports changes in verdict, acquired claim IDs, support status and direct
  evidence. A newly disputed output is explicitly identified.
- Raw legacy result statuses are preserved. One existing native inference
  abstention template ("I don't know whether ...") can historically have the
  raw status `recorded`; review additionally exposes an assessment status
  of `unknown` for that exact template. This does not reinterpret other
  recorded results as proven answers.
- The new receipt binds the prior receipt, current semantic source anchor,
  complete review result, request and logical completion action. Loading the
  checkpoint verifies review capacity and source chronology, the completed
  acquisition gate, the historical anchor, and exact re-evaluation of each
  completed review against the pinned corpus and local lexical resources.
  This is replay consistency, not cryptographic authentication of arbitrary
  checkpoint authors or independent factual verification.
- The current effective assessment is a projection over receipts, not a
  rewrite of knowledge, a learned model weight update, an external action,
  or a claim about consciousness. Evidence remains source-relative:
  provisional and corroborated statements are not independently proven true,
  and disputed statements remain disputed. A review may stay unchanged or
  admit uncertainty. The local semantic pipeline's limitations still apply.

Review is limited to local semantic missions within a single immutable corpus
identity. Expanding or revoking sources in a different knowledge checkpoint
does not silently mutate this unified checkpoint. There is no open-ended
self-modification, persistence incentive, shutdown resistance, autonomous
external execution, or assurance of general intelligence. Replaying completed
reviews adds work during checkpoint loads; action counts are not wall-clock
speed or correctness guarantees.

## Verify

```powershell
python -B -m unittest metacognition_tests -v
python -B -m julius verify --native-only
python -B -m julius verify
```

The tests exercise actual partial-to-complete acquisitions, contradiction,
corroboration, unchanged and unsupported decisions, queue controls,
dependency-aware planning, receipt corruption, recovery, and read-only
inspection. A separate generated-subset oracle checks portfolio bounds for
review prerequisites. These are bounded developer-designed research tests,
not an independent AGI benchmark.
