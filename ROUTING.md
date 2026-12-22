# Bounded routing and transfer

Use the optional route command to run the training-only selector on six-bit or six-integer binary classification. Both native engines still receive their original batch. Neither the default live policy nor the exhaustive select command has changed.

## PowerShell example

Run from a clean extraction with Python 3.12 or 3.13.

```powershell
$bank = Join-Path $env:TEMP ("directions-" + [guid]::NewGuid().ToString() + ".json")
python -B -m julius route example-route-bits.json --source donor --export $bank
python -B -m julius route example-route-numbers.json --source recipient --hint $bank
python -B -m julius route example-route-numbers.json --source recipient
```

The example was chosen to demonstrate selection of transfer at size 32. Check the strategy, work and audit_pass fields for the actual run. A selected strategy may still have every fill blocked by evidence checks. The experimental list preserves the combined native answer wherever present. Validation contains completed methods only. A skipped entry is uncomputed or incomplete, never a measured zero.

The bits command expects 40 binary training examples and 24 queries. Numbers uses ten training rows and 24 queries. Both expect six inputs per example and a binary label. The numeric command accepts --resume and --save in the same observation format as select. Keep private observation files outside the inventory. History is restricted to matching source revisions with at most 80 distinct training examples and no training overlap with query inputs. Bits does not accept numeric history. Existing output files are never replaced. Use trusted local files, since source names and digests do not authenticate data.

## Exact work reduction without hints

The six candidate methods and their tie order are described in SELECTION.md. The first four are evaluated in order across all three validation folds. A perfect early winner cannot lose to a later method, even if that method also has a perfect score. Otherwise the neural and agreement methods are evaluated together one fold at a time. After c correct and w wrong with r validation rows left, the best possible final rank is (c - 5w + r, -w). Both remaining methods must fall strictly below the incumbent rank before skipping their remaining folds. The final selected method is refitted as usual. The work field counts validation folds only. A neural or agreement winner still requires final fitting.

Without a hint this rule is intended to preserve the exhaustive numeric selector's winner and scores. It can save substantial computation on easy symbolic tasks. It can also add bookkeeping when no work can be skipped. The default neural population stays at 999. Use --size for capacity comparisons.

## Optional cross-domain input

Export fits all nonzero signed directions with six coefficients in {-1,0,1} to the donor training rows. Each direction is retained only when some cutoff separates the observed classes. The exported bank contains the format, domain and surviving coefficient vectors. It omits examples, labels, identifiers, thresholds, model weights from the neural network and audit results. Directions still reveal relationships in the donor data. Treat the file as private.

The receiving domain must differ and coordinate positions must have matching meaning. Each receiving fold refits cutoffs from its own training subset. Inference requires unanimity over all compatible thresholds and directions. Full receiving training data can veto an incompatible bank. Transfer must strictly outrank the best local method, with positive utility and at least three correct validation predictions. Perfect earlier winners retain priority. Selection and score generation finish before checking audit or probe replies. Failed checks never trigger a second selection attempt. Guesses about unobserved data can still be wrong.

The method transfers a restricted family of signed relationships. It assumes coordinate alignment and does not infer a mapping between unrelated concepts. It supports two representations of fixed-width classification, not arbitrary grids or variable-length numeric regression.

## Verification

```powershell
python -B -m unittest -v routing_tests
python -B routing_audit.py
```

The audit emits 36 paired recipient cases and 12 paired timing cases. Transfer comparisons use separate donor examples and no recipient query labels in model selection. Donor training has 40 bit rows or 60 numeric rows. The receiving side uses ten numeric or 40 binary rows. Aligned tasks share a signed feature direction with different cutoffs. Shifted tasks change coordinates. Noise uses random labels. The timing subset alternates call order, comparing the complete numeric select and route calls without hints including fitting and both parent engines. It excludes interpreter startup, file I/O and donor preparation. The comparisons require matching strategy, completed validation entries, parent results, scores, admission and answers. Timings depend on the host and concurrent work.
