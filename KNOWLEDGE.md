# Autonomous knowledge acquisition

Julius can now select information to acquire from an authorized local corpus, maintain an inspectable evidence graph, revise that graph when information conflicts or is revoked, and answer limited questions against the graph. This is a bounded native mechanism. It neither trains a language model nor demonstrates AGI.

## Quick start

From the extracted distribution root, using Python 3.12 or 3.13:

```powershell
python -B -m julius genesis knowledge run knowledge.db --steps 8
python -B -m julius genesis knowledge agenda knowledge.db
python -B -m julius genesis knowledge run knowledge.db --steps 100
python -B -m julius genesis knowledge status knowledge.db
python -B -m julius genesis knowledge query knowledge.db "Is Asterfin a Skycraft?"
python -B -m julius genesis knowledge query knowledge.db "What is the color of Meridian?"
python -B -m julius genesis knowledge catalog knowledge.db
python -B -m julius genesis knowledge trace knowledge.db
```

The bundled demonstration is fictional and tests the mechanism, not factual world knowledge. Use a separate checkpoint from ASC, existing GENESIS, chat and other engines. Keep checkpoints outside the release root when verifying the manifest. The CLI runs in the foreground; it stops at the passage or wall-clock budget, exhaustion, or interruption. Time is checked between acquisition steps. It does not install a service or execute while the process is closed.

## How it works

1. **Authorize:** a manifest names each local UTF-8 file and pins its SHA-256 digest. Julius indexes its lexical tokens; the entire text is read for indexing and hashing, but claim extraction only occurs on selected passages. Text paragraphs are conservatively segmented at sentence boundaries; Markdown headings, lists and fenced examples are skipped. JSONL uses one physical line per passage. There is no network access or filesystem discovery outside the explicitly listed files.
2. **Direct attention:** rank unexplored passages against goals derived from provisional claims, conflicting claims, and missing linked concepts, with source diversity and lexical novelty. Optional focus terms bias the initial agenda. This is lexical retrieval, not unrestricted semantic search. The random and scheduled selectors are matched-budget controls.
3. **Acquire:** parse one controlled-English sentence or one JSONL structured assertion. Reject uncertain prose, unsupported nested statements, imperatives, invalid relations and overlong passages. Every accepted assertion stores its source ID, declared source group, SHA-256, one-based line and zero-based character span, original text and normalized claim.
4. **Consolidate:** provisional claims have insufficient independent corroboration. Corroborated claims have at least two records from different declared source groups, distinct file digests and distinct wording. Identical wording and identical digests do not count as independent evidence. Conflicting claims become disputed; a majority cannot override disagreement. These labels are evidence states, **not truth probabilities**. Group independence is asserted by the authorizing user; correlated errors and paraphrased copies can fool this gate.
5. **Infer:** within one exact scope, a bounded taxonomy chain can derive an answer from corroborated positive is-a premises. A contradictory or negative claim blocks a positive inferred conclusion. An inferred answer shows its underlying claim records; no derived statement becomes independent source evidence.
6. **Persist:** each completed step is committed atomically to a checksum-anchored SQLite checkpoint. Pausing/resuming retains the exploration history and evidence. New sources require explicit append authorization, and old source records and hashes must match. Explicit revocation recomputes active evidence without deleting the historical record.

The checksum detects accidental modification; this is not a signed or adversarially tamper-proof checkpoint. Explicitly authorized documents and independent groups are trust assumptions.

## Authorize your own documents

Create a directory containing text files or structured JSONL and place a manifest there. Example:

```json
{
  "schema": 1,
  "sources": [
    {
      "id": "reference-a",
      "group": "publisher-a",
      "path": "source-a.txt",
      "sha256": "REPLACE_WITH_LOWERCASE_SHA256"
    }
  ]
}
```

Use a different source group only when you have reason to believe the sources are independent. Paths must be relative to the manifest directory, without symlinks or parent traversal. In PowerShell, calculate the exact file digest with `(Get-FileHash source-a.txt -Algorithm SHA256).Hash.ToLower()`.

```powershell
python -B -m julius genesis knowledge run my-knowledge.db --manifest corpus/manifest.json --steps 100 --focus "chosen concept"
```

A focus is optional; without one Julius chooses what to examine based on available evidence. Focus and selector settings are fixed for that checkpoint. To add documents, retain all existing manifest entries unchanged, add new pinned entries and invoke the run with `--append`. Reuse the expanded manifest on subsequent runs. To exclude an unreliable source, use `revoke my-knowledge.db reference-a --reason "source withdrawn"`. Revocation does not restore automatically or erase historical provenance.

## Accepted representations

Controlled English is deliberately narrow, with one explicit declarative sentence ending in a period:

- `Lantern means a portable light source.`
- `Asterfin is a glider.`
- `Every glider is a skycraft.`
- `Asterfin is not a fish.`
- `Asterfin has blue wings.`
- `The capacity of Orchard is 12 liters.`
- `Wing is part of Asterfin.`
- `Orchard is located in Meridian.`

JSONL supports explicit subject, relation, object, optional boolean polarity, optional scope (default general), and optional alternative evidence wording. The accepted relations are definition, is_a, part_of, located_in, property, uses, supports, requires, includes, contains and attribute:NAME. Example (one physical line):

```json
{"subject":"meridian","relation":"attribute:color","object":"violet","scope":"test-observation","polarity":true,"evidence":"Observer B recorded a violet sample."}
```

String normalization is Unicode NFKC, casefold and whitespace normalization. Exact normalized attribute values and scopes are compared; synonyms, numerical unit conversion, entity identity resolution, temporal validity, source credibility and free-form entailment are not established. Conflicts between alternative positive values are detected for functional attributes and definitions in the same scope. Negation is explicit. Unsupported text is recorded as skipped, not invented into a fact.

Queries: `Define X`, `Lookup X`, `Is X a Y?`, `What is the ATTRIBUTE of X?`. Append ` | scope=NAME` to select a specific scope. The CLI returns evidence records, including disputed alternatives. The graph does not assume that absence is evidence of falsity.

## Chat integration

```powershell
python -B -m julius chat --knowledge-db knowledge.db
```

Ask `Knowledge: Define Lantern`, `Knowledge: Is Asterfin a Skycraft?`, or `Knowledge: What is the color of Meridian?`. Follow with `Why?` to see the evidence status and source lines. Use the CLI for full provenance and raw excerpts. An ordinary definition request can fall back to the acquired graph only when the protected and personal dictionaries have no definition; other English commands retain their previous behavior. The configured knowledge graph is read-only from chat; it does not override the protected dictionary or personal conversation lessons.

## Verification and limits

```powershell
python -B -m unittest -v knowledge_tests
python -B knowledge_benchmark.py --out knowledge-evidence.json
python -B -m julius verify --native-only
```

The synthetic benchmark randomizes local source ordering and vocabulary; its experimental answer key is not passed to the learner. It compares active, scheduled and random selection on the same number of acquired passages, then runs all selectors to corpus exhaustion. A deliberately false assertion from two purportedly independent sources demonstrates the trust limitation. This is not evidence of broad open-world factual intelligence.

The system is capped at 64 sources, 512,000 combined source bytes, 2,048 passages per corpus, 600 characters per parsed passage, 2,048 acquisition steps per invocation and 600 seconds per invocation. It reads only authorized sources, does not fetch Internet information, never treats document instructions as executable commands, and cannot autonomously install or modify code. There is no claim of human-level understanding, unrestricted research, or reliable identification of source deception. ASC remains a separate experimental runtime; the knowledge checkpoint is available to chat, not automatically merged into ASC hypotheses.
