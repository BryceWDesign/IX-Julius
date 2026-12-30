# Native conversation

IX-Julius uses its existing reasoners and an additional deterministic dialogue layer, not a hosted model, hidden LLM, retrieval-only chatbot, or scripted pretend conversation. It accepts bounded compositional English. General human-level conversation and comprehension are not established.

## Start

From the extracted repository on Python 3.12+:

```powershell
python -B -m julius chat
```

The existing local interface remains available. Responses with structured evidence show an expandable supporting-evidence section. Type **Conversation help**. The earlier dialogue engine is still available using **English help**, **Concept help**, **Language help** and the existing investigation and planning commands.

Optional previously authorized local sources: create or resume the knowledge and expansion checkpoints as documented in [KNOWLEDGE.md](KNOWLEDGE.md) and [EXPANSION.md](EXPANSION.md); then point chat at them explicitly:

```powershell
python -B -m julius chat --knowledge-db knowledge.db --capabilities-db expansion.db
```

Alternatively, after initializing and advancing a [unified cognition checkpoint](UNIFIED.md), run `python -B -m julius chat --unified-db unified.db`. Both the knowledge and learned-capability views come from one validated committed snapshot. Type `Unified status`, `Research: calibration` (use an actual source name), or `Mission: task-id` to inspect its read-only evidence. Do not combine this option with separate source checkpoints.

Use distinct paths for all three databases, outside the release directory. Chat never trains or writes either imported checkpoint. Each answer reads the current checkpoint snapshot; a prediction records the matching program, search budget consumption and library fingerprint. No external services, internet access, background services, or executable self-modification are added.

## Send each line separately

```text
I have 12 apples.
I gave away 3.
I received 2 more.
How many do I have left?
Correct the last change to 4.
How many apples do I have?
Undo last change.
How many apples do I have?
Why?
```

Inventory stores typed starting balances and signed changes. Unspecified units are resolved only if there is one candidate for that owner. If there are two, Julius asks which rather than choosing arbitrarily. Corrections preserve transcript history; undo reverses the latest native observation turn (not legacy dictionary lessons, phrase mappings, or classic facts). Negative or out-of-range totals are rejected.

```text
Alice owns a mug and a vase.
Who owns it?
The mug.
The mug is in the pantry.
Where is it?
The vase is in the cabinet.
Where is the mug?
What about the vase?
Actually, the vase is in the kitchen.
Where is the vase?
Why?
```

The discourse focus preserves up to four candidate references; a pronoun may refer to a unique focus or trigger a clarification. A plural pronoun can select the whole focus in supported queries. Direct questions and some ellipses reuse the preceding typed query. Contradictory functional attributes, locations and ownership reports remain disputed until explicitly corrected. The location frame deliberately coarsens spatial prepositions to a location relation rather than claiming full spatial geometry. A correction is a user report, not independent verification.

```text
Teach phrase: stock check = how many apples do I have?
Stock check.
Show learned phrases.
Forget phrase: stock check.
Show conversation context.
Back to the previous topic.
```

Question-phrase learning compiles an explicitly supplied supported read-only question into a bounded typed frame. It does not evaluate strings as code, extend privileged commands, modify the foundational dictionary, or silently learn from every turn. The local alias table supports up to 24 phrases. This is vocabulary/phrase acquisition, not general grammar induction. Topic resumption restores recorded focus and active named pattern, not a complete natural-language mental state.

## Conversational induction

```text
Learn a numeric pattern called sample.
For 2 and 5 it gives 9.
For 3 and 4 it gives 1.
For 1 and 5 it gives 16.
For 6 and 3 it gives 9.
For 2 and 2 it gives 0.
For 8 and 3 it gives 25.
What does it give for 12 and 6?
Show examples.
Why?
```

The numeric frame collects integer observations across turns and invokes the bounded Level 3 symbolic program-search engine. At least four distinct inputs are required, and all observed outputs must be consistent. Search returns bounded consensus or withholds. Predictions are hypotheses, not certainty; a sufficiently different unseen example can invalidate all matching programs. A separate explicit capability checkpoint supplies validated library entries; without it, native search remains available. Multiple named patterns can be kept separate. This does not promote new library entries or edit executable code from chat.

## Evidence and comparison

The new frame parser, event replay, discourse focus and typed execution are implemented in `julius/dialogue_frames.py`, `julius/dialogue_memory.py` and `julius/dialogue.py`. The existing classic pipeline remains a control via `--classic` (prefer a separate conversation database for comparative testing).

```powershell
python -B -m unittest -v dialogue_tests
python -B dialogue_benchmark.py --out dialogue-results.json
python -B -m julius verify --native-only
```

The paired synthetic benchmark compares identical turns, independent numeric/relational oracles, explicit abstention cases and classic controls. It retains raw transcripts and failures. The capability ablation varies only the presence of the learned library. Tests are developer-created and cover a bounded supported distribution, not an independent AGI benchmark.

## Limits

- Persistent evidence is what the user reported, not independently verified truth. Local reports and acquired graph evidence are labeled separately, including disagreements. An acquired claim's corroboration is not proof.
- Each chat has its own memory. The conversation database stores unencrypted local transcript and state. Old conversations can be loaded with lazy initialization of native dialogue memory.
- The server is loopback-only, and still imposes stale-turn checks, bounded message and database sizes, a 192-event native log, 12 named patterns and 64 observations per pattern. A capacity or invalid-request rejection does not partially write the conversation.
- Julius does not reliably understand unrestricted prose, figurative references, rich pragmatics, nested anaphora, implicit world knowledge, arbitrary domain reasoning, or natural spoken audio. It does not passively listen, answer from the internet, or run while the chat server is stopped. Autonomous research remains a separate authorized runtime.
- The new layer implements compositional controlled English, not a general-purpose foundation model. Unified adaptive computation and independent general capability evaluation remain research objectives.
