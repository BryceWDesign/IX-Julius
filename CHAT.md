# Chat with IX-Julius

From the extracted directory containing README.md, run `python -B -m julius chat` with Python 3.12 or 3.13. On Windows you can also double-click Start-Julius.cmd if Python is on PATH. Keep the terminal open. Open the printed local address if your browser doesn't open automatically. Stop the server with Ctrl+C. Use `--no-browser` for manual launch.

Explore [word meanings, context and reversible vocabulary learning](LANGUAGE.md). Try `Interpret: We stopped at the bank.` followed by `Context: We were fishing.` and `Why?`

## Teach a rule and check the evidence

Send each line separately. You can replace the names and properties with your own.

```text
Nova is a robot.
Every robot is a machine.
Is it a machine?
Why?
What if Nova is not a robot?
Is Nova a machine?
Nova is not a robot.
Is Nova a machine?
Correct Nova is a robot.
Show memory
Forget Nova
Forget rule robot
```

You can also ask “Does Nova count as a machine?” or “Can you tell me whether Nova is a machine?”

The hypothetical changes one assumption for a single reply. The conflicting statement leaves both claims in memory. A correction replaces the polarity of that property. To replace a different property, forget the subject and teach the desired facts again. Pronouns refer to the last subject discussed. Use explicit names when changing subjects.

## Ask in English

Type **English help** or see the [English guide](ENGLISH.md). Ask **Why?** after a result to inspect its assumptions.

## Learn a concept

Select **Concept help** or type it. Teach labeled examples, ask Julius which observation would separate competing explanations, or connect a learned rule to existing facts. See [Learning concepts from observations](CONCEPTS.md). Observations are stored locally with the chat.

## Other things to try

* Send **Investigate the pump**, answer the sensor questions, then ask **Why?** or **Repair the pump**. This is a simulated case. **Cancel** ends a pending question.
* Send **Ask me a question**, give a 0 or 1 for the proposed six-bit input, then **Ask another**. Try **Predict 101010**, **Teach 101010 = 1** or **Correct 101010 = 0**.
* **Run an analogy**, **Test a reversal** and **Run both engines** execute fixed examples with the included reasoning code. Ask **Why?** for details. The examples do not translate arbitrary prose into engine tasks.
* Send **Help** for Vincent's planning syntax. Prefix each planning message with **Plan:**. The planner reasons over declared actions. It does not carry them out.

## Universal semantic entry point

Every substantive question is first analyzed for its concepts, definitions, request and conditions, then routed to the available native proof providers. See [UNIVERSAL.md](UNIVERSAL.md).

## Limits and privacy

Julius uses local rules and task-specific algorithms. It handles short controlled English, usually one claim per message. The [native dialogue guide](DIALOGUE.md) explains persistent topics, references, inventories, corrections, evidence, question phrases and numeric pattern induction. It can misunderstand phrasing. It has no general language model. The separate [semantic reasoning and public research](SEMANTIC.md) fallback can use local definitions and read-only public web retrieval for unresolved questions. It distinguishes retrieved evidence from independently verified truth. It follows a shortest proof and may withhold a conclusion even if another path exists. It cannot independently verify arbitrary real-world facts. The dialogue audit (`python -B chat_audit.py`) prints synthetic cases and separate paraphrase probes.

The server listens on 127.0.0.1. Use it on a trusted personal computer. Anyone with local access may be able to read chats. SQLite stores transcripts and working state without encryption in `~/.ix-julius/conversations.sqlite3`. Choose a different path outside the release directory with `--database`. New conversations have separate memories. Forgetting removes working facts or rules. Earlier messages remain visible. Delete a conversation with the trash button to remove its database entry. Backups may retain copies.

Limits per database are 100 chats, each up to 500 turns, 4 MB of serialized data, 128 facts and 64 rules. Each message accepts up to 600 characters. Refresh if a second tab has updated the conversation.

## Authorized acquired knowledge

Start with `python -B -m julius chat --knowledge-db knowledge.db` to query a previously acquired local knowledge checkpoint with `Knowledge: Lookup X`. See [knowledge acquisition](KNOWLEDGE.md) for supported questions, provenance and limitations. The graph is read-only in chat and separate from the protected dictionary. An ordinary definition request can fall back to the graph if neither the protected dictionary nor personal lessons contain a definition.
