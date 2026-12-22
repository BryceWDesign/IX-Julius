# Continual numeric experiment

This opt-in learner accumulates training observations across requests for one source revision. It preserves the fixed native request shape and supplies additional experimental answers only when the existing combined policy abstains without a parent conflict. The original live and neural commands are unchanged.

## Try two batches in PowerShell

From a clean extraction with Python 3.12 or 3.13, keep checkpoints outside the repository.

```powershell
$dir = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $dir | Out-Null
python -B -m julius continual example-stream-1.json --source example-v1 --save "$dir\first.json"
python -B -m julius continual example-stream-2.json --source example-v1 --resume "$dir\first.json" --save "$dir\second.json"
```

The second invocation reconstructs the previous state from ten training examples before processing another ten. Compare retained, added, stages, rules, training_steps and audit_pass in the output. baseline contains the original decisions. experimental adds guarded hybrid predictions. control uses the same retained observations and thresholds without the neural layer. A null prediction is an abstention.

Use a stable, explicit --source revision and the same --size on replay (default 999, range 2 to 4096). Change the source identifier and omit --resume when a rule changes. Save to a new path each time. To roll back, resume from an earlier file. Checkpoints contain plaintext training observations. Use trusted local files. The digest detects accidental changes and does not authenticate the sender. Replay retrains deterministically in recorded order. It costs more as history grows. Checkpoints are specific to this command.

## Input and evidence

Each request uses domain numbers, ten training pairs, four audit pairs, twelve pool pairs and eight unlabeled targets in the examples. The parent protocol fixes 24 query inputs. Every input contains six integers from -6 to 6. Labels must be 0 or 1. Training and query inputs must be distinct within a batch. Previously learned inputs cannot be used as audit, pool or target inputs. Repeated matching training observations are counted once. Eight batches with new training data are allowed, at most 80 distinct labels. A contradictory training label, an empty hypothesis set or a ninth update rejects the operation. A contradictory checked prediction blocks checkpoint creation. Uncertainty on checks can still permit retaining training data. Only training rows are learned.

The numeric stream searches 2,184 projections using raw, absolute or squared coordinates with nonzero weight vectors drawn from {-1,0,1} in six dimensions. Each new row narrows the interval between the largest negative and smallest positive projected value. Overlapping classes eliminate the projection. The learner can discover a compatible feature combination and threshold within this supplied family. A single surviving projection can still have multiple thresholds. Results depend on the family containing the true rule and a stable source.

The hybrid model trains spline connections and readouts on new observations. Up to twelve sparse surviving projections set temporary encoder weights on distributed spiking units. The symbolic control requires every surviving projection and threshold to agree. A neural fill additionally requires agreement from the selected units and sufficient output margin. Predictions are fixed before checking the current audit and two native probes. A failed or uncertain check blocks all new fills. The guard never corrects an existing non-null answer. Hidden changes on unobserved inputs remain undetectable.

## Evaluation

```powershell
python -B -m unittest -v stream_tests
python -B stream_audit.py
```

The evaluation compares the same native decisions with a fresh neural learner, a cumulative neural learner and a cumulative symbolic-only control. Four seeds and six synthetic rule families produce 24 streams of six batches each. Targets are scored separately. The cumulative learners have access to more prior training data than the fresh learner. Every evaluation family was constructed within the search space. These measurements test retention and transfer within that space. They cannot establish unrestricted representation discovery, a preferred network size, or general intelligence.
