# Evidence-linked associative working memory

The unified runtime now supports a bounded associative retrieval mission.
It searches the acquired, typed knowledge catalog across mixed relation
types and retains activation of links actually retrieved by committed
missions. This is native graph retrieval and working memory, not neural
training, generalized comprehension, or logical proof of a new relation.

## Run and inspect

Initialize and advance a foreground unified checkpoint using the existing
instructions in UNIFIED.md and an explicitly authorized local corpus.
The association mission waits until knowledge acquisition is complete.
Add a mission to a JSON file:

```json
[
  {
    "id": "connect-pump-to-reservoir",
    "kind": "association",
    "cue": "pump",
    "target": "reservoir",
    "scope": "general",
    "max_hops": 4
  }
]
```

Then submit and run using the normal host arguments for that checkpoint:

```powershell
python -B -m julius unified submit ../research.db ../association-missions.json
python -B -m julius unified run ../research.db --steps 32 --seconds 120
python -B -m julius unified results ../research.db
python -B -m julius unified association-memory ../research.db
python -B -m julius unified associate ../research.db pump reservoir
python -B -m julius unified workspace ../research.db
```

Use the same source manifest, curriculum and world arguments as at
initialization; otherwise the runtime rejects changed host identity. The
example names are illustrative and require supporting claims in that corpus.
The read-only associate command additionally accepts --scope and --max-hops.
Connected chat supports "Associate: pump | reservoir | general" and
"Association memory". Chat and CLI read the same validated checkpoint and
do not reinforce links, acquire evidence, or schedule work. A preview
reports the activation effective at the next logical action; only a
committed mission changes the actual memory.

## Search and evidence contract

- Endpoints and scope are normalized using the existing typed knowledge
  contract. Paths contain between one and four edges; at most 1,024
  adjacency edges are examined. BFS selects the first shortest path in
  deterministic neighbor order, prioritizing stronger active links before
  lexical tie breaks. This does not claim globally optimal weighted paths.
- Only positive, corroborated, undisputed claims in the requested scope
  are eligible. Negative, provisional and disputed claims cannot support
  an edge even if a previous activation exists. No cross-scope joins.
- Both endpoint directions are available for association, but each step
  distinguishes forward from reverse traversal and retains the original
  typed claim. A chain of associations is **not** a logical entailment,
  an inversion of a relation, evidence of causality, or verification that
  the claims are true in the physical world.
- Each returned edge identifies the original claim and two source passage
  references satisfying the existing independent-support rule (distinct
  groups, digests and wording). Unsupported or budget-limited retrievals
  return unknown or withheld, not invented paths. Absence of a path is
  not evidence that a real-world connection does not exist.
- The memory is a bounded map of at most sixteen claim IDs, with integer
  activation strength 1–8 and last reinforcement action. Committed
  successful retrieval adds two to each returned link's currently
  effective strength, capped at eight. Effective strength decreases by
  one per four logical actions since reinforcement. Expired links are
  ignored and removed at the next association commit; capacity eviction
  prefers greater effective strength, then newer reinforcement, then
  claim ID. Unknown/withheld retrieval cannot create activation.
- Reinforcement affects candidate traversal order, not corroboration,
  truth, confidence, privileges or executive reward. It is an explicitly
  designed retrieval mechanism, not learned weights or subjective state.

## Transaction and integrity

Association missions use the existing mission lane and executive control
frame. Their result, evidence references, source anchor, receipt and
working-memory transition are committed together in the existing
transactional SQLite record. There is no additional database, new
execution authority or background service. The workspace reports only
the bounded memory anchor and counts, not raw cue/target text.

Existing checkpoints that do not contain association missions are accepted
without migration and do not acquire a new state field on read. The
optional association_memory field first appears when an association
mission completes. It is validated by replaying the chronological
association missions against the pinned finished knowledge catalog and
their recorded action times, including the retrieval paths, source
references, activation and final memory; a rehashed inconsistent result
or activation is rejected. This is internal consistency, not authentication
against a writer able to replace the entire history. The native unified
runtime does not currently support live source append or revocation;
the pure retriever rejects links without current corroboration. Existing
knowledge-import validation still governs authorized source material.

## Boundaries

This adds a shared, operational associative memory for authorized typed
knowledge and explicit retrieval missions. It is not a replacement for
conversational memory, arbitrary natural-language relation extraction,
unsupervised semantic discovery or long-duration spontaneous cognition.
The optional neural experiment remains unchanged (999 default units).
Run the new regression suite with python -B -m unittest -v association_tests;
the normal standalone verifier runs it alongside prior tests.
