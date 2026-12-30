# Learning concepts from observations

Run `python -B -m julius chat` and open **Concept help**. The learner uses structured examples. You choose the properties, supply measurements and label the outcome. Julius searches for rules, asks about informative combinations and recomputes its conclusions after changes. It has no sensors or general language model.

## Separate possible explanations

Send each line in one conversation.

```text
Observe glow: power=on surface=bright case=red -> lit
Observe glow: power=on surface=bright case=blue -> lit
Observe glow: power=off surface=dull case=red -> dark
Observe glow: power=off surface=dull case=blue -> dark
Inspect glow
Predict glow: power=on surface=dull case=silver
Why?
Probe glow
```

Power and surface both predict every training outcome. In this example the silver case is irrelevant, but the other fields disagree. Julius withholds the prediction and can ask for a case where the proposed rules differ. A proposed combination may be impractical or physically impossible. Only supply observations you have or explicitly mark your own exercise as simulated.

Try this additional synthetic observation.

```text
Observe glow: power=on surface=dull case=blue -> lit
Predict glow: power=on surface=dull case=silver
Why?
Imagine glow: power=on surface=dull case=silver | power=off
Contrast glow: power
Undo example glow
```

The new evidence eliminates the surface explanation. Imagine compares two predictions without changing the observation history. Contrast counts outcomes that differed when only the named property varied. Undo removes the most recent observation or pair. Conflicting labels on an identical input suspend predictions until the conflict is resolved. Use **Concepts** to list saved tasks. The original transcript persists even after undo. Deleting the conversation removes its database entry.

## Controlled comparisons

`Trial glow: power=off surface=dull case=green -> dark | power=on surface=dull case=green -> lit` records a user-declared intervention. Exactly one property must change. Both rows enter the training history. Contrast separates reported interventions from the matched-pair count, which includes all rows. Repeated identical pairs count once per direction. Julius does not verify random assignment, timing, omitted causes, measurement quality or whether an intervention occurred. A changed prediction is a model comparison. It cannot establish a real-world cause by itself.

## Grounding and composition

For binary attributes use the values yes and no. Explicit negative facts are needed for no. Missing and disputed properties remain unknown.

```text
Observe carry: small=yes round=yes -> easy
Observe carry: small=yes round=no -> easy
Observe carry: small=no round=yes -> hard
Observe carry: small=no round=no -> hard
Every pebble is small
Nira is a pebble
Classify carry: nira
Why?
Observe route: load=easy rain=yes -> walk
Observe route: load=easy rain=no -> walk
Observe route: load=hard rain=yes -> ride
Observe route: load=hard rain=no -> ride
Chain route via load=carry: small=yes round=unknown rain=unknown
```

Classify reads supported facts and rule conclusions. Chain passes the first outcome to the named field. Supply the other original fields, never the intermediate answer. A missing upstream answer stops the chain. This is a single explicit link. Neither operation writes inferred labels back into the training set.

## Transfer between tasks

`Predict target from donor: field=value ...` searches one-to-one mappings of the donor rule's participating fields into the target. Names may differ. Values and labels must use the same encoding. The target needs at least four distinct labeled inputs covering the donor's output labels. Every retained mapping must explain every target observation. Local rules and all retained mappings must agree on an unseen query. A recorded target example is returned as a lookup. New evidence triggers fresh alignment. A match on a small sample can be accidental, especially after a change in conditions.

## Method and limits

* One chat supports up to 16 named concepts and 96 rows per concept. Each row needs the same one to six fields. Use lowercase names starting with a letter followed by letters, digits, hyphens or underscores, at most 32 characters. Values and outcomes may also be signed integers of up to nine digits. Chat normalizes case. JSON uses strings even for integers.
* Candidate features are individual fields and pairwise ordering of integer fields. The algorithm searches combinations of one, two and three features in order. A table qualifies only when at least two outcomes occur, each observed cell has one label, and every cell contains at least two distinct full inputs. Exact duplicates add no support.
* All qualifying tables at the shortest width vote. Exact recorded inputs are identified separately. Missing required fields, unseen cells, contradictory labels and disagreement block generalization. Unseen values in fields unused by every candidate are allowed. Consensus is conditional on this limited model family. Distinct inputs need not be independent samples.
* Probe searches up to 4,096 combinations of observed values, capped at 100,000 rule evaluations. It favors disagreement and then uncovered cells. Before any qualifying rule exists it prefers one-field changes with many known neighbors. The search does not request new values outside the measured range. Transfer rejects a search exceeding 8,192 mappings.
* Vocabulary learning uses a separate contrast check described in [Language](LANGUAGE.md). Speaker profiles apply to vocabulary. Concept observations belong to the entire chat.

## Reproducible batch evaluation

Run `python -B -m julius concepts example-concepts.json`. Supply a JSON object containing rows of [fields, outcome] pairs, up to 64 queries with fields only, and optionally source rows for transfer. Keep evaluation labels outside the request. The output includes candidate features, a proposed observation, supporting row numbers and reasons for withholding. This command is stateless. Keep custom files outside the release inventory.

Run `python -B -m unittest concept_tests language_tests chat_tests` for focused checks.
