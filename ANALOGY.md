# Cross-domain relational transfer

Try `python -B -m julius analogy demo`. This optional binary classifier learns from seven-number sequences and predicts labels for grids. The sample is a selected development case (43001). It compares changes in absolute readings to changes in the number of occupied cells per column. The match starts at coordinate 2, runs backwards and flips the bits. All 22 answers are correct, including ten missing from the local fit. This example illustrates a successful mapping. See the independent seed range below for failures.

## Reuse one donor in PowerShell

Run from the release root. Keep the database outside that directory.

```powershell
$db = Join-Path $env:TEMP ("julius-" + [guid]::NewGuid() + ".db")
python -B run23.py $db init --budget 24
python -B run23.py $db mode consolidation
$receipt = python -B -m julius analogy store $db device example-donor.json | ConvertFrom-Json
python -B -m julius analogy apply $db device $receipt.anchor example-receiver.json
```

Store consumes one consolidation unit for a new named donor. Apply reads the saved tables without changing them. Keep the receipt for later use. As with the existing modes store, use a trusted database. The checks detect accidental drift and stale references, not malicious edits by the database owner.

For a single call use `python -B -m julius analogy solve request.json`. Supply a JSON object with donor and receiver keys whose values follow the two example files. In Python call julius.analogy.solve(request). Training pairs are [input, integer label] with labels 0 or 1.

- Donor has domain and rows (8 to 64 distinct inputs, both labels).
- Receiver has a different domain, support (5 to 64 labeled inputs), check (3 to 64 separate labeled inputs) and inputs (1 to 128 unlabeled items). Raw inputs must be distinct across the three sets. Use a check set with both labels. Keep check examples separate and do not tune the support set on check outcomes.
- Bits are six binary values. Numbers are seven integers from -6 to 6. Grids are rectangular with colors 0 to 9, up to 30 rows or columns, with a consistent axis of length seven. Use a common shape throughout each set of grids.
- Output answers follow input order. Null means withheld. Provenance distinguishes local, transfer, agreement, conflict and held. The reason field concerns transfer only. Local predictions can still appear after rejection. For strictly transfer-only results use transferred.

## What the learner does

The adapters are explicit. Bits retain their coordinates. Numbers yield indicators of successive increases in value or magnitude. Grids yield successive increases in occupied area or distinct nonzero colors per line. Equal neighbors encode zero. The program does not infer these sensors from arbitrary pixels. All readings use six relational coordinates.

The donor learner uses the adaptive model in julius.flexibility with fresh priors. It rejects conflicting encodings, collapses repeated equal observations and stores a table with missing predictions preserved. It never receives evaluation answers. A receiver considers 24 alignments per sensor pair (six cyclic starts, either direction, optional bit inversion). Order and polarity may change, but arbitrary permutations are unsupported.

An alignment requires distinct support codes and at least five known donor predictions matching support with no direct contradiction. If the donor has gaps, the learner refits on the union of observed donor codes and aligned support observations. Predicted donor labels are excluded from that refit. All candidate alignments are fixed before checking labels. A repeated check structure within the receiving evidence, missing contrast, disagreement, error or unresolved check blocks transfer. Surviving candidates must agree on each prediction. Independent of that decision, the local learner uses all receiving labels. The combined output fills local gaps, preserves local predictions without an analogy, and abstains on conflicting answers. It does not alter the live coordinator, prior exploration commands, neural weights or bundled engines.

## Evaluation

Run `python -B analogy_audit.py` for JSON lines. Redirect output outside the release directory. Use analogy_audit.case(seed, family, source, dest) to reproduce a request and its separate evaluation labels. The final comparison uses seeds 43100 through 43139 after development on 43000 through 43019. Each family includes all six ordered domain pairs. The same latent tasks recur across renderings, so the cases are paired, not independent observations.

For each case the generator partitions 64 distinct latent patterns into 28 donor examples, 9 receiving support examples, 5 checks and 22 held-out patterns. Corresponding patterns under the true mapping do not repeat across partitions. One quarter of seeds impose identity. The rest sample shifted, possibly reversed or inverted mappings. Local, count and grouped tasks share a rule across domains. Their rules respectively use three bits, the count of four bits, or two triple counts. The fixed control uses only the identity mapping. The local control gets all 14 receiving labels. The aligned method uses only accepted transfers, with abstention otherwise.

Across 15,840 held-out predictions on related tasks:

| Method | Correct | Wrong | Withheld |
|---|---:|---:|---:|
| Receiving examples alone | 8438 | 53 | 7349 |
| Fixed alignment only | 2808 | 0 | 13032 |
| Learned alignment only | 8706 | 0 | 7134 |
| Combined | 11452 | 47 | 4341 |

Each entry below is correct / wrong / withheld on 5,280 predictions.

| Condition | Local | Transfer only | Combined |
|---|---|---|---|
| Three-input rule | 2866 / 11 / 2403 | 4304 / 0 / 976 | 4644 / 5 / 631 |
| Count | 3359 / 0 / 1921 | 3734 / 0 / 1546 | 4385 / 0 / 895 |
| Grouped | 2213 / 42 / 3025 | 668 / 0 / 4612 | 2423 / 42 / 2815 |
| Unrelated rule | 3650 / 0 / 1630 | 120 / 12 / 5148 | 3698 / 6 / 1576 |
| Random labels | 559 / 518 / 4203 | 0 / 0 / 5280 | 559 / 518 / 4203 |
| Hidden reversal | 11 / 2866 / 2403 | 0 / 4304 / 976 | 5 / 4644 / 631 |

The unrelated condition uses a four-input count rule against a three-input donor. Six of 240 transfers passed the checks. Incorrect transfer can hurt an otherwise accurate local learner. The random condition rejected every transfer but local answers remained near chance. In the hidden reversal condition only held-out labels are inverted. Its observable requests are identical to the related three-input cases. No method can distinguish those paired worlds from the evidence available. More coverage amplified the failure. Consistency is conditional on stable rules.

These synthetic experiments measure transfer within an engineered representation family. They do not establish open-ended analogy, new sensor invention, general grid solving or real-world reliability.
