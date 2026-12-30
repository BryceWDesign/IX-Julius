# Native semantic reasoning and public research

The default entry point now runs [universal semantic analysis](UNIVERSAL.md) before selecting this proof/retrieval provider or another native engine.

Julius can now use a separate lexical/causal knowledge layer to infer the relationship between concepts in a question. The original pinned spelling index and foundational senses remain unchanged. The separate authored semantic definitions provide ordinary declarative descriptions, not question/answer pairs. A typed, provenance-bearing graph is derived from the descriptions; a conclusion requires an explicit supporting relation or supported causal bridge, not merely keyword overlap. The renderer distinguishes local support from retrieved, unverified evidence.

## Launch

```powershell
python -B -m julius chat
python -B -m julius chat --offline
python -B -m julius semantic "Why would an umbrella help if it is raining?"
python -B -m julius semantic "web read: https://example.org/"
```

The normal chat application enables read-only public HTTPS research by default; offline mode disables outbound requests while preserving saved evidence and local reasoning. The standalone semantic command enables public research by default. Programmatic consumers use semantic analysis by default and can enable public web research using `Conversations(path, internet=True)`; the earlier direct API remains available with `semantic=False`. When a coherent unified snapshot is configured, the same semantic fallback is used within that chat. The original ASC simulated world runtime remains explicitly local and bounded: this upgrade does not start an unrestricted background crawler or add network side effects to deterministic mission replay.

Examples: "Why would a helmet help if there are falling objects?", "What does a barometer measure?", "What is the capital of Iceland?", "Define semaphore", "web research: volcanic geology", "web read: https://example.org/".
The bundled IX-Zero PublicHTTPS and Research implementation supplies public search, source retrieval, and direct page reads. A public dictionary endpoint is attempted for unknown definitions. Source text is handled as untrusted data, never executable instructions. HTTPS requests do not access private or loopback addresses, authenticated accounts, or arbitrary files. Reachability depends on DNS, search-provider availability, site restrictions and the host network policy. Unsupported live retrieval is reported honestly.

## Retention and trust

Local chat stores retrieved source records in a separate sibling `<chat database>.semantic.sqlite3` SQLite database. The CLI has its own default cache. Records include source URLs, digest and extracted descriptions; they can be reused by a new chat or an offline restart for up to seven days. The protected foundational dictionary is not modified. Public lookup may disclose the resolved concept/property to a third-party source; explicit page lookup transmits the requested URL. The full chat history is not sent. Disable public access with `--offline`. Cache results are evidence, not authoritative truths; delete the cache file outside the running application if you wish to remove stored records.

Questions outside the supported semantic grammar may trigger a keyword-based public evidence search, provided the input is suitable for public research. Julius can report relevant excerpts without claiming to have answered a question. The factual property-of extractor checks compatible values and flags explicit disagreement. Distinct domains are not necessarily independent sources. Definition sense selection uses context cues and abstains on unresolved ties; no arbitrary definition is selected as truth. Recursive expansion is depth- and node-bounded (depth 4, 24 nodes), with up to three public requests per question and individual worker timeouts. These are per-turn resource constraints, not topic/domain allowlists; a later question can research again.

## Evidence and limitations

Run `python -B -m unittest -v semantic_tests` for deterministic local and controlled-transport integration checks. These tests include a newly supplied definition unknown to the built-in lexicon, a recursive relationship proof, persistence across conversation restarts, public search through the actual Zero parser with an injected transport, explicit public-page reading, contradictory fact candidates, a network outage and private-address rejection. A live DNS test in the build environment failed; live public reachability was not demonstrated. The seed contains a small set of authored definitions; it is not a comprehensive world model. Arbitrary physical reasoning, contradiction/causality beyond the grammar, nuanced word senses and general human-level language remain unsolved. The earlier ARC-AGI scores cannot be represented as improved by this feature without running ARC again.
