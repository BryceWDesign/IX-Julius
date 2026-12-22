# Paired feature discovery

This separate opt-in command addresses functions that depend on the relationship between two learned groups of integer values. Each example has six integers from -6 to 6, with a label of 0 or 1. It uses the existing native parent engines and runs locally without downloads. The earlier live, neural and continual commands are unchanged.

## Try a stream

Run this PowerShell example from a clean extraction. The supplied requests use distinct inputs and protect every target pair from training throughout the stream.

```powershell
$dir = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $dir | Out-Null
$prior = @()
foreach ($i in 1..5) {
    $save = Join-Path $dir "history-$i.json"
    $out = python -B -m julius discover "example-pair-$i.json" --source example-v1 @prior --save $save
    if ($LASTEXITCODE -ne 0) { throw "No new checkpoint at batch $i" }
    $out | ConvertFrom-Json | Select-Object rows, pairs, symbolic_pairs, checks, blocked
    $prior = @('--resume', $save)
}
```

The first ten examples cannot authorize new predictions. A later request can add up to ten new observations. The history limit is eight updates, with a maximum of 80 distinct training inputs. Only training observations are replayed. Queries that reuse training inputs are rejected. Use a new source revision and no prior file when the rule changes. Save to a fresh path outside the repository and resume an older file for rollback. Checkpoints store plaintext training data with a drift check, and must come from a trusted source. They are separate from the other learners. The population defaults to 999 and must match on replay.

## Mechanism

For each of the 15 coordinate pairs, two response tables with 13 values each are learned from signed binary labels. Local gradient updates aim to make the product of the two selected responses approximate the signed label. The search tries up to four seeded initializations to find two fits. Only a single qualifying coordinate pair can supply neural votes. The sign of each table separately is unidentifiable because reversing both leaves the product unchanged.

The two fits set multiplicative inputs on two temporary network units. Each retains its learned spline edges, neighbors, spike dynamics and contextual gate. The remainder of the network is available to the underlying learner. Fitting all units and replaying history can be costly. The sparse inference path needs only the selected units and their peer encoders.

A separate exact solver treats observed labels as sign relationships between two sets of values. It abstains if endpoints are disconnected, missing or disagree across feasible pairs. This solver also checks whether a training batch is still representable if the earlier threshold family is exhausted. The numerical fitting algorithm does not read its predictions. The model class is supplied by the developer. The coordinate choice and response values are learned.

## Reading results

The baseline contains the original parent and combined decisions. Under decisions, experimental is the guarded result. The raw, neural, graph and threshold fields are comparison policies that retain existing answers. The threshold field uses the earlier symbolic family, with abstention if exhausted. It does not rerun the complete previous command. A new fill requires agreement between the direct learned product, the neural output and symbolic inference. Each must pass all current audit and selected probe checks. Conflicts and existing combined decisions are preserved. These checks cannot detect changes confined to unobserved labels.

Training is rejected if both supported families are impossible. A graph contradiction on checked inputs blocks saving when no threshold alternative survives or the threshold consensus also contradicts the checks. Mere uncertainty can retain training data without authorizing fills. No audit, pool or target labels are added to memory.

## Reproduction

```powershell
python -B -m unittest -v discovery_tests
python -B discovery_audit.py
```

The comparison uses 16 seeded streams of five batches with eight protected targets each. Two hidden coordinates and their value groups are sampled per stream. The two-coordinate combinations in training, checks and targets are disjoint. Target labels are scored outside prediction. The cold neural control has only the latest ten training rows. Nearest neighbors are forced to answer. The other arms can abstain. The generators deliberately instantiate the proposed model family, so gains here cannot establish broad generalization, optimal population size or an advantage over symbolic inference.
