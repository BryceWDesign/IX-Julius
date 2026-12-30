# Local English vocabulary and interpretation

Run `python -B -m julius chat`. The fourth welcome card opens an ambiguous example. Use **Language help** for a short guide. Send the following lines separately.

```text
Define bank
Interpret: We stopped at the bank.
Context: We were fishing.
Why?
Context: I need a loan.
Clear context
```

The sentence is retained while Context replaces the previous hint. Clear context removes that hint. The four options are a financial institution, the edge of a river, a reserve and an aircraft maneuver. Why shows the source and signed evidence behind each option. When several terms are present, it also shows the four highest scoring combinations. These scores are heuristic and additive. They do not measure probability or model sentence syntax.

## Teach and correct vocabulary

```text
Teach meaning: spark = a short design meeting | studio agenda
Interpret: The studio scheduled a spark.
Vocabulary
Undo vocabulary
```

Lessons append a sense, including for a word already in the dictionary. The text after the vertical bar lists optional cue words. A term can have up to six words and eight senses. A definition can have up to 140 characters and 16 cues. A lesson is inert text. To correct a new lesson, undo it and enter the replacement. Undo reverses the latest active change, including a choice or observation. It preserves a history with lesson numbers and reserves space for future reversals. There are at most 256 log events per chat.

```text
Speaker: lee
Interpret: nebula bank
Choose bank 2
Interpret: the nebula bank
Why?
Speaker: sam
Interpret: the nebula bank
```

Choose confirms a numbered option for the last interpretation. The speaker profile records positive context terms, excluding competing fixed cues, plus a weak preference. Changing speaker clears the current sentence and context. Speaker names scope learned associations within the chat. They provide no access control. Definitions and facts are shared across speakers in one chat. Use separate chats for isolation.

## Learning without a numbered answer

```text
Learn from context on
Interpret: skiff bank boat
Interpret: skiff bank shore
Interpret: bank loan
Interpret: bank deposit
Interpret: skiff bank
Why?
Learn from context off
Undo vocabulary
Interpret: skiff bank
```

This optional rule collects co-occurrences. A new cue needs two distinct fixed clues for one sense and two contrasting clues for other meanings of that word from the same speaker. A cue seen with a rival sense is excluded. If another plausible cue always accompanies it, the learner withholds the association until more examples separate them. Existing observation logs are evaluated under these stricter conditions. Repeating one clue does not qualify. The learner skips questions containing a question mark, negation, extra context, mixed cues and examples without a fixed clue. The learned association cannot serve as a teaching clue for another term. Disabling observation stops collection and keeps earlier lessons. Repeated incidental words can be misleading. Inspect Vocabulary and undo mistakes.

## Context and limits

* The versioned en-1 data contains 187 original senses for 91 terms or phrases. The compressed SCOWL-derived index contains 76,200 spellings. A spelling hit supplies no definition. A miss can produce one-edit suggestions. See [notices](lexicon/SCOWL-NOTICES.txt).
* Explicit Interpret takes priority. Ordinary remarks can reach the same interpreter. Existing commands, structured questions and simple fact teaching take priority in other cases. Use Remember for explicit assertions such as “Remember Nova is sick”. A dictionary reading does not itself teach a fact.
* The interpreter takes the longest phrase first and ranks up to six distinct terms. Repeated occurrences of a word share a reading. Each matching evidence category contributes once per candidate. A sentence cue and explicit context each contribute three points, and a negative cue subtracts three. Negation applies to the next content token. Undisputed facts and rule conclusions about a mentioned subject can add or subtract two. Selected examples add three for overlapping terms and one for a prior choice. Automatically collected associations add two.
* Competing senses need a score of at least two and a lead of at least two. A sole listed meaning is labeled as such. The system can miss unfamiliar wording or favor a distractor. Emotional cues and idioms are hand-authored associations. There is no general sarcasm detector, environmental sensor, web service or external language model.
* Hash checks detect changed foundation data at first load. Runtime structures are read-only and chat edits are separate. Anyone who can replace the Python code and the files can also replace the checks.
* A new chat has no prior vocabulary by default. In a chat with no vocabulary events, type **Copy vocabulary from TITLE** with one unique conversation title. This explicitly copies the entire vocabulary log including cue words, speaker names, reversals and source titles. It excludes other messages, facts and context. Subsequent changes and deletions are independent. Delete each copy separately. The local SQLite database and earlier messages are unencrypted. Keep private information out of cue words and titles.

Run `python -B -m unittest language_tests chat_tests` and `python -B language_audit.py` for checks and JSON records. The audit compares selected examples with learning enabled and disabled, then reverses one observation. These are diagnostic tasks with known cue sets. They do not establish general language understanding.
