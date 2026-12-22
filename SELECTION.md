# Adaptive strategy selection

This optional numeric command uses the same six-integer binary classification requests and observation checkpoints as the plastic command. It compares six methods on prior and current training examples, then commits to one method or abstains. It preserves the existing decisions of the combined native policy.

## PowerShell example

Run from a clean extraction with Python 3.12 or 3.13. This example keeps its files outside the repository.

```powershell
$dir = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $dir | Out-Null
$prior = @()
foreach ($i in 1..5) {
    $save = Join-Path $dir "observations-$i.json"
    $out = python -B -m julius select "example-pair-$i.json" --source example-v1 @prior --save $save
    if ($LASTEXITCODE -ne 0) { throw "Batch $i failed" }
    $out | ConvertFrom-Json | Select-Object rows, strategy, validation, audit_pass, experimental
    $prior = @('--resume', $save)
}
```

Use --size 32 on slower machines to try a smaller neural arm. The default is 999. Size affects selection. Checkpoints contain plaintext training observations with a drift digest. They store neither a strategy choice nor model weights. The learner refits on every call. Only use trusted local checkpoints. To roll back, resume an earlier file. Use a new source revision and no history when the generating rule changes.

Each request supplies ten training examples and 24 query inputs. Follow the example for audit, pool and target roles. Labels are binary and inputs contain six integers from -6 to 6. A batch may increase history to 80 distinct examples. Previous training inputs cannot become queries. A changed training label on the same input is rejected. Hidden changes to the source can escape detection. Failed checks block fills and do not prevent saving supplied training observations.

## Decision rule

The selector sorts training observations and uses a seeded shuffle to make three disjoint validation folds. Each training input is scored once by models fitted without it. No audit, probe, target or task identifier enters this selection. The candidate methods, in tie order, are

1. Threshold consensus over raw, absolute and squared signed projections.
2. Pairwise symbolic consensus using connected sign constraints.
3. Linear ridge regression.
4. Quadratic ridge regression including pair products and squares.
5. Direct spline learning with a ridge readout on the hybrid network.
6. Agreement of at least two of the above methods without confident opposition. The weakest supporting score sets the magnitude.

Scores below magnitude 0.45 are withheld during selection. A correct answer earns one point, a wrong answer costs five points, and withholding earns zero. This is a design choice equivalent to counting one error as six abstentions. The winning score must be positive with at least three correct predictions. Ties favor fewer errors, then the order above. The fallback is abstention. Margins are heuristic and uncalibrated.

After selection, only the chosen method is refitted on all observations. Agreement requires all five component fits. The CLI fixes predictions before invoking the parent checks. Each audit and both selected probes must have correct signs with magnitude at least 0.15. A failed check blocks all new fills without trying another strategy. A target requires magnitude at least 0.45, no parent conflict and abstention by both Julius and the direct rules. The selector cannot fix existing non-null errors. The baseline field contains the original evidence decisions and experimental contains the optional results. Selection runs multiple training passes and can cost more than a fixed strategy.

## Reproduction

```powershell
python -B -m unittest -v selection_tests
python -B selection_audit.py
```

The comparison emits one JSON record per case. It uses five input partitions across eight task families including random labels. Each method uses 60 examples, while the native baseline sees the current ten only. To compare all choices fairly, the audit computes all final fits and takes the preselected output. The CLI computes only the selected final fit. The selection tests check their equivalence.

Each case has 32 independent-of-fitting target labels, including eight used with live native decisions. The guarded counts measure that eight-target subset. The validation_free counts measure predictions with the 0.45 margin on all 32 targets without parent or audit gating. They still use the original training-only selection. The two measures overlap and must not be added. These are local synthetic experiments. Several families match included model assumptions, cases share partitions and this is not an independent benchmark of general intelligence.
