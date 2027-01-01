# Adaptive evidence investigation

[Hypothetical reasoning](HYPOTHESES.md) examines how a conclusion changes
when acquired source groups are removed. [Evidence challenge](EVIDENCE-CHALLENGE.md)
uses that sensitivity to select an observed premise for actual acquisition.
That mechanism can stop when all tested withdrawals preserve a conclusion,
even when unread authorized evidence contradicts it or connects an unseen
premise. Adaptive investigation combines two independently ranked alternatives
with a bounded, feedback-driven executive choice. It does not treat apparent
invariance as completeness.

## Use

On an initialized unified checkpoint with a completed typed hypothesis mission:

```sh
python -B -m julius unified investigation-plan state.db check-chain
python -B -m julius unified investigate state.db check-chain --steps 4
python -B -m julius unified investigation-history state.db
python -B -m julius unified investigation-audit state.db
```

Pass the same authorized `--knowledge-manifest`, `--curriculum` and `--world`
to host-bound commands if those differ from the shipped example. The parent
is a completed hypothesis ID, not an arbitrary claim. See [UNIFIED.md](UNIFIED.md)
for initialization and execution, and [HYPOTHESES.md](HYPOTHESES.md) for mission
submission. The plan and history are read-only; the connected local chat
command `Investigation status` reads committed receipts. Actual acquisition
requires the explicit foreground investigate command. Ordinary inquiry and
challenge remain available and are unchanged when selected separately.

## Two candidate families

* **Contrast:** The existing exact finite source-withdrawal analysis ranks
  observed premises whose status is associated with changes to a parent
  outcome. Selection requires the original strict lexical match and favors
  independent groups. No simulated observations are committed.
* **Coverage:** A direct question remains eligible even if the parent is
  invariant. For taxonomy, positive non-disputed acquired claims recruit
  forward reachable nodes from the subject and backwards reachable nodes
  from the target. Provisional edges recruit questions only; they do not
  establish knowledge. The controller proposes direct questions, observed
  premises, adjacent premises, missing connections between the two reached
  regions, and open endpoint-based lexical probes. Candidate bridges extend
  the regions and do not invent an inverse of an observed edge to exploit
  unordered lexical matching. An open reverse probe uses a target-side token,
  not an assertion that the taxonomy relation is reversible.

Limits are eight observed graph hops, 24 reached nodes per direction,
24 observed connecting premises and 96 coverage goals. Truncation is
explicit. Actual query inference, extraction and corroboration rules are
unchanged. Coverage lexically ranks exact matches ahead of open probes,
then penalizes previous unproductive coverage attempts, prefers missing
connecting premises over direct and observed questions, and favors novel
provenance groups and less examined sources. It uses only the same existing
lexical index and relation markers. Token matches may have wrong direction,
scope, or semantics, and neither route extracts an unread assertion before
committing the acquisition.

## Executive selection and feedback

If just one family offers a candidate, it is used. If both do, contrast is
preferred until two consecutive contrast acquisitions or one unproductive
contrast acquisition for the same completed parent; then coverage is due.
The selection is recomputed after every actual observation. Feedback records
parent sensitivity and conclusion changes, probe transition, both frontiers
and descriptive productivity (relevant evidence or query or frontier change).
That signal is not ground-truth correctness or guaranteed reduction in
uncertainty. Coverage can continue after apparent robustness, including
when a hypothesis is withheld by the existing simulation bounds.

At most eight acquisitions occur in one invocation, 32 total across
investigation actions on one checkpoint; the overall checkpoint action
budget and existing input bounds also apply. The time budget is
cooperative and checked between actions. Acquisitions stop when there are
no matching or authorized unread passages, or an action/time bound is reached.
Neither exhaustion nor a lack of lexical matches proves completeness.
The engine cannot discover a wholly disconnected concept with no lexical
route into its current frontier; large or ambiguous topologies can demand
many more acquisitions.

## Replay and integrity

Each native knowledge acquisition is an atomic unified action. The ledger
binds the original hypothesis receipt, the old knowledge snapshot, both
alternative candidates, exact rank and decision, selected source, actual
acquisition, frontier and post-acquisition assessment. Offline verification
recomputes the historical model, route arithmetic and feedback; the
host-bound audit additionally recomputes lexical selection and re-extracts
the acquired passage from the pinned source corpus. Existing inquiry and
challenge receipts are still audited. The historical parent is never rewritten
and new observations are never taken from a hypothetical world. Hashes are
integrity checks, not third-party signatures.

This is a bounded acquisition controller, not an AGI claim, a proof of
truth, a claim of subjective fear/awareness, or a deletion-avoidance objective.
No authority expansion, external model, external repository, network access,
or background dispatch is introduced.

Run `python -B -m unittest adaptive_inquiry_tests -v` or the complete
standalone verifier `python -B -m julius verify`.
