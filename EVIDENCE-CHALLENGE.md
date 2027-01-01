# Hypothesis-guided evidence challenge

The source-group simulation in [HYPOTHESES.md](HYPOTHESES.md) evaluates how a
typed conclusion depends on already acquired evidence. A challenge turns a
completed simulation into a question-directed acquisition loop. It uses the
same native knowledge engine, source authorization, executive control frame,
and transactional unified checkpoint as ordinary inquiry, not a new executor
or a second memory store.

## Use

Initialize or resume a unified checkpoint with its exact authorized knowledge
manifest, curriculum and research world (see [UNIFIED.md](UNIFIED.md)). Acquire
observations, then submit a hypothesis mission, for example:

```json
[{"id":"check-chain","kind":"hypothesis","question":"Is nodea a nodec?","withdrawals":2}]
```

```sh
python -B -m julius unified submit state.db hypothesis.json
python -B -m julius unified run state.db --planned --priority check-chain --steps 1
python -B -m julius unified challenge-plan state.db check-chain
python -B -m julius unified challenge state.db check-chain --steps 4
python -B -m julius unified challenge-history state.db
python -B -m julius unified challenge-audit state.db
```

For a non-default host, pass the same `--knowledge-manifest`, `--curriculum`
and `--world` values to each host-bound operation, including the audit. The
plan and history commands do not write the checkpoint. The connected local chat
command `Challenge status` reads committed receipts only. Ordinary inquiry and
ordinary mission execution remain available. A completed hypothesis ID is
required; if necessary, use `hypothesis-plan` and `queue-hypotheses` to propose
and admit one before executing it.

## Decision and feedback

1. Recompute all one- or two-group withdrawal worlds from the current
   acquired, relevant, unrevoked evidence, with the zero-withdrawal world
   as the reference. Keep the original completed mission unchanged.
2. Generate exact typed premise questions from observed claims in the
   conservative relevance slice. Group competing claims for the same typed
   question. Compare their direct catalog statuses in those worlds.
3. Let A and B be the numbers of worlds with changed and unchanged parent
   outcome, respectively. Let a and b be the numbers within those two sets
   where a candidate premise's direct claim-status vector changes. Its
   integer contrast is aB - bA. A positive contrast indicates that changes
   in that premise's acquired status are more associated with changes in the
   parent outcome in these enumerated worlds. A separate conclusion-identity
   contrast breaks ties. The remaining tie-breaks favor an unrepresented
   provenance group and less-examined groups/sources, then deterministic order.
4. Match a premise against unread, authorized passage **lexical cues** only.
   Taxonomy requires subject, object and taxonomy marker; definitions require
   a definition marker; attribute queries require the attribute token; named
   scopes require scope tokens. A match is not an asserted fact or a guarantee
   of relevance. No candidate claim is extracted before committing.
5. Admit exactly one native knowledge acquisition. Record the actual passage,
   outcome, provenance and original hypothesis receipt. Recompute the parent
   simulation and probe assessment directly from the post-acquisition memory.
   Record actual verdict changes, sensitivity class changes, minimal withdrawal
   changes, relevant evidence additions, withheld simulation, or no relevant
   change. Repeat only if the next selected probe remains eligible.

A passage can be contradictory, duplicate, unparseable, or irrelevant. It
still counts as one examined passage. It is never labeled corroboration merely
because its selection matched a hypothetical premise. A historical hypothetical
world is not physical evidence. No simulated row is promoted to actual memory.

## Boundaries and audit

- The existing simulation bounds are 10 relevant provenance groups, 64
  claims, and 160 evidence rows, with at most two group withdrawals. A
  capacity-exceeding simulation is withheld rather than silently truncated.
- At most eight acquisitions per command and sixteen across the lifetime of
  one unified checkpoint (shared across hypothesis IDs). The existing
  overall action and corpus limits apply. Elapsed-time limits are cooperative,
  checked between actions; one native action or replay is not preempted.
- Stop without dispatch when the authorized corpus is complete, the acquired
  parent is invariant in the tested worlds, no relevant evidence exists, a
  bound is exceeded, no premise has positive contrast, no matching unread
  authorized passage exists, or a budget is exhausted.
- Each receipt binds the prior completed hypothesis and input snapshot,
  contrast, selected premise, lexical-index anchor, actual source acquisition,
  post-acquisition assessment and transition. Checkpoint decode replays
  historical evidence-side consistency. The host audit additionally recomputes
  selection against the pinned source files and re-extracts the actual passage.
  Hashes are integrity checks, not signatures or adversary-proof attestation.
- Ordinary inquiry still serves discovery and broader search: the challenge
  does not discover wholly unobserved premises. Invariance under withdrawing
  acquired evidence cannot rule out a contradiction in unread evidence.
  Joint dependencies can yield no individually positive contrast. Scope
  token matching can produce false positives. Source-group labels come from
  the authorized manifest and do not establish real independence.
- This is conditional, evidence-relative active acquisition, not proof of
  truth, probability, causation, subjective awareness, general reasoning,
  or human-level intelligence. No deletion avoidance, self-preservation
  directive, authority expansion, background execution, or external service
  is introduced.

Run `python -B -m unittest evidence_challenge_tests -v` for the targeted contract
and behavioral tests, or `python -B -m julius verify` for bundled verification.
