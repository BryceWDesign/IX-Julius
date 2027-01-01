# Universal semantic question-processing

The default conversation and semantic CLI now analyze the entire input before
selecting a native solver. The analysis records the inquiry's requested
operation, recognized subjects/actions/properties, alternative definitions,
unknown concepts, and conditions. A question is not answered merely by looking
up one word. Typed local relationships, explicit reasoning rules, native
computations, contextual memory, and optional public evidence are evaluated as
appropriate. Unsupported conclusions remain unknown.

## Entry points

- `python -B -m julius chat`: native chat, public read-only research enabled.
- `python -B -m julius chat --offline`: same semantic engine with no outgoing
  requests. Local and cached knowledge remains available.
- `python -B -m julius semantic "question" --offline`: same coordinator with
  native standalone providers.
- `Conversations(database)`: semantic-first by default; programmatic public web
  access requires `internet=True`. Earlier pipeline is available with
  `semantic=False` or explicit classic mode. The normal chat application still
  enables internet by default.
- Unified chat uses the same natural-language entry point. The coordinator also
  supports a receipt-bound deterministic local semantic mission:
  `[{"id":"sample","kind":"semantic","question":"A warm coin touches a cold plate. Which gains heat?"}]`.
  Submit via `python -B -m julius unified submit checkpoint.db missions.json`,
  run with `python -B -m julius unified run checkpoint.db --steps 40 --until-missions`,
  then inspect `python -B -m julius unified results checkpoint.db`.

The existing structured numerical, grid, relational, planning, and ASC
interfaces retain their contracts. Explicit control commands are classified
before dispatch; no public lookups or semantic replacement of deterministic
structured execution occur for them. A semantic mission is local, not an
unbounded crawler; live network input cannot enter deterministic replay
implicitly.

## Definitions and reasoning

The protected dictionary and prior semantic definitions remain unchanged.
The separate authored `lexicon/world_concepts.json` stores compositional
definitions, types, properties and relationships. It is a small knowledge base,
not a collection of question/answer pairs. It supports qualitative reasoning
about passive thermal transfer, impact compliance, mass addition to equal
containers, intact boundaries, and interrupted dependencies. Each proof records
variable bindings, provenance and assumptions. The same rules operate on
different entities, reversed comparisons and paraphrased questions.
The existing recursive definition graph is a provider alongside these rules,
and is consulted for purpose and functional relationships. Unknown public
information may be researched via the bundled IX-Zero read-only transport.
On unresolved public questions, up to six missing concepts are individually
looked up before relationship research, sharing an eight-lookup budget. The
analysis records the initial gaps, attempted, deferred and remaining concepts.
DictionaryAPI supplies lexical definitions; MediaWiki searches discover articles
whose plaintext extracts may provide evidence, with Zero public search as a
relationship fallback. Search-result snippets alone are not accepted as evidence.
Retrieved excerpts are not independently verified facts or executable code.
Questions involving private information stay local. A prior scenario may be
reused for a local follow-up only with a matching contextual cue, with reuse
recorded in the trace. Up to three distinct question clauses can be processed
within a message.

## Scope and limitations

Analysis is universal across substantive natural-language entry points, not
universal human-level language comprehension. Concept extraction, question
target resolution, ambiguity and general physical/world reasoning are bounded;
unsupported or ambiguous cases may be withheld or require clarification.
The reasoning rules encode general physical principles within their domain,
not a comprehensive physics simulator. Their results depend on stated
conditions, conventional interpretations and the proof's explicit assumptions.
The web implementation's live connectivity remains environment-dependent.
Public web responses can be incomplete, stale, contradictory or inaccessible.
No external LLM, arbitrary code execution, system permission escalation, or
autonomous modification is introduced.

See `python -B -m unittest -v universal_tests` for semantic-first routing,
multiple contexts, relation transfer, contrast/negative controls, fixture
retrieval, offline CLI, and integrated mission checks.


## Source-bound composition

Unresolved public questions can now revisit competing lexical senses against relevant source excerpts. When the bounded compositional grammar applies, it can investigate a property introduced by the source, follow an action definition, and validate a typed conclusion. The result is explicitly marked `inferred` and includes premise quotes, bindings, source identifiers and conditional assumptions. Contradictory or inadequate source evidence remains disputed or unproven. This is not unrestricted natural-language understanding, and an `inferred` response does not establish that public-source assertions are true. See [SEMANTIC.md](SEMANTIC.md) for supported proof families, budgets and limitations.

## Grounded scenarios

See [SCENARIO.md](SCENARIO.md) for the native possible-world evaluator, explicit scenario controls, local premise scope, typed proof and unresolved grammar boundaries. Compound scenario reasoning is selected only when all clauses and the question match the supported grammar.
