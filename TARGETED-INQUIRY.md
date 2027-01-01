# Native question-directed inquiry

The unified runtime can inspect a prior semantic decision and later review it
against a fully acquired authorized corpus. Targeted inquiry adds a distinct
foreground operation: it forms typed research questions from explicit missions
and acquired memory, chooses an unread local passage to investigate, and records
what that actual acquisition changed. It does not require the entire corpus to
be read before gathering useful evidence, or require a user to specify each
follow-up question.

## Run

Use the supplied synthetic local corpus, or explicitly identify your own
hash-pinned source manifest, matching curriculum and world on both
initialization and execution. Keep working databases and JSON mission files
outside the release directory. Save this as `questions.json`:

```json
[{"id":"meridian-color","kind":"semantic","question":"What is the color of Meridian?"}]
```

```powershell
python -B -m julius unified init unified.db --research-limit 0
python -B -m julius unified submit unified.db questions.json
python -B -m julius unified inquiry-plan unified.db
python -B -m julius unified inquire unified.db --steps 4 --seconds 120
python -B -m julius unified inquiry-history unified.db
python -B -m julius unified inquiry-audit unified.db
python -B -m julius unified run unified.db --steps 1 --planned
python -B -m julius unified results unified.db
```

Inquiry can gather relevant observations before the pending semantic decision
is dispatched. The example corpus includes conflicting observations of
Meridian's color. The history shows the evidence transition and the actual
source passage keys. A semantic mission may then use the acquired snapshot
without claiming the remaining corpus has been examined. If the mission
already completed, inquiry does not rewrite it; the existing
[metacognitive review](METACOGNITION.md) can be explicitly admitted and
resolved after full acquisition.

The `inquiry-plan` and `inquiry-audit` commands require the same host source
arguments as `init` and `run`. `inquiry-history` reads only the committed
checkpoint. Connected chat recognizes `Inquiry status` as a read-only
summary of committed inquiry actions. The cognitive workspace also exposes
their most recent receipt. Chat does not start or admit new execution.

## Question generation and selection

Input questions are limited to the existing typed knowledge-query grammar:
`Define X`, `Lookup X`, `Is X a Y?`, and
`What is the ATTRIBUTE of X?` (plus the existing optional scope syntax).
Unsupported questions are not reinterpreted as supported ones. The original
native semantic resolver remains separate, unchanged in its meaning.

1. Submitted semantic and knowledge questions in that grammar are evaluated
   against the acquired catalog. Their origin is bound to an existing request
   and, if already complete, its original receipt.
2. An open taxonomy question can recruit intermediate subquestions from
   already acquired positive taxonomy claims. The observed premise and the
   question about its intermediate category are both candidates. A disputed
   premise may be examined but does not spawn a positive bridge. Provisional
   premises justify investigation, not a conclusion; the existing inference
   engine still requires corroborated premises. Traversal is limited to
   three edges, eight new subgoals and at most 128 inspected edges per
   mission. Each subgoal is tied to the actual source claim ID and parent
   mission request anchor.
3. Provisional/disputed typed claims generate their own corroboration or
   comparison questions, even when no user mission exists. A learned positive
   taxonomy or part relation can also generate a distinct definition question
   about its related concept if that definition remains unresolved.
4. Duplicate query specifications are suppressed, retaining the first
   provenance. At most 128 goals compete: submitted questions and their
   bridges, then unresolved memory claims and related-concept inquiries.
   Mission-linked goals rank above internally generated memory goals. Within
   each class, lexical specificity ranks first and evidence status supplies
   urgency (disputed, unknown, provisional, then supported coverage audits).
   Related interpretations need not wait behind an unrelated broad subject
   mention.
5. Candidate passages must be unread and from an authorized, non-revoked
   source. The local lexical index matches subject, scope and attribute;
   additional lexical relation markers preserve taxonomy/definition words and
   phrases removed by stop-word tokenization. Exact subject/category pairs
   outrank subject-only taxonomy markers, which outrank broad subject hits.
   Independent source groups and lower exposure break ties; remaining ties
   use stable goal order and passage identifier.

The ranking is lexical and source-relative; the relation markers are just
text matches (not extracted facts). It does not extract or evaluate unread
claims to decide which answer is correct. Targeted acquisition invokes
the same native extraction and catalog update as ordinary acquisition.
Unsupported prose is still rejected; same-group or duplicated observations do
not gain independent support. A candidate can yield no relevant evidence.
Novel evidence and disputes are recorded even when the original answer status
does not change. The process does not assume that a corroborated result is true
or that no further contradictions exist.

The active policy can exhaust its lexical candidates before the full corpus
is examined. This is a bounded `no_target` stop, **not** proof that no answer
exists. Synonyms, complex indirect dependencies, and general natural-language
comprehension can defeat lexical selection; the bounded taxonomy bridge
mechanism does not imply general multi-hop reasoning. An ordinary complete-corpus run
remains available; inquiry does not change the broader runtime's analysis.

## Authorization, persistence and audit

- `inquire` requires an explicitly authorized foreground invocation with a
  caller-chosen action and time budget. It admits only the existing knowledge
  lane for those actions; it does not dispatch other missions, start ASC
  experiments, execute code from source passages, contact the web, create
  background processes, or rewrite its own program.
- Each invocation allows at most 32 actions; each unified checkpoint allows
  at most 64 targeted inquiry actions within the existing 4,096-action
  lifetime, corpus limits and mission capacity. A zero allowance performs no
  acquisition. Time is checked between atomic actions, not a hard deadline
  inside a single ranking or acquisition.
- The policy preserves the original knowledge selection mode and focus.
  Existing ordinary, regulated and planned foreground runs remain
  available. Admission is separately marked in the executive trace.
  Independent source identity, extraction rules and evidence semantics
  are shared with the existing runtime.
- Each inquiry receipt records the generated question and origin, typed
  specification, prior evidence anchor/status, chosen passage and rank,
  before/after knowledge anchors, resulting query anchor/status and actual
  evidence-transition category. The original semantic mission is immutable.
- Checkpoint loading reconstructs the acquired snapshots and verifies source
  authorization, goal provenance, accounting/rank bookkeeping, receipt
  continuity, and exact replay of the direct before/after query assessments.
  It does not claim to replay unread lexical content without the original
  source files. `inquiry-audit` re-ranks every targeted choice with the exact
  hash-pinned host, then re-extracts the committed passage and checks the
  resulting knowledge and receipt. A subsequent mutating foreground run
  performs that host audit before proceeding. These are consistency checks,
  not authentication against someone able to rewrite all logs.
- Imported knowledge history remains part of the prior base rather than being
  charged as targeted actions in the new checkpoint. Revocations remain
  in force. No shutdown resistance or self-preservation mechanism is added.

## Verify

```powershell
python -B -m unittest targeted_inquiry_tests -v
python -B -m julius verify --native-only
python -B -m julius verify
```

Focused checks exercise unprompted question generation from acquired memory,
mission-directed observation selection, bounded taxonomy bridge subquestions,
conflict and corroboration, independent
source groups, revocations, unsupported prose, budgets, rollback, resumed and
interleaved execution, exact host-bound replay, and read-only inspection.
These are bounded research behaviors rather than evidence of AGI, general
reasoning superiority, autonomous knowledge discovery at unrestricted scale,
or subjective experience.
