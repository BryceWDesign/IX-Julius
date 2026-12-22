# Direct spline learning

This opt-in numeric binary learner updates the actual spline knots inside the hybrid units. It uses no paired feature solver, threshold library, stored target answers or external inference. It leaves the live, neural, continual and discover policies unchanged.

## Compare two runs

From a clean extraction, run the same request twice.

```powershell
python -B -m julius plastic example-classification.json --source trial-v1 --size 32
python -B -m julius plastic example-classification.json --source trial-v1 --size 32 --freeze
```

Default size is 999. Supported sizes are 2 through 4096. Labels must be binary and each input must have six integers between -6 and 6. Follow the numeric example for the ten training rows and 24 queries. Parent calls and budgets are unchanged. The baseline records the decisions of the original combined policy. The experimental list can contain errors. Scores are signed regression values and do not represent probabilities.

Use --save with a fresh path outside the release. Use --resume to carry earlier observations into a later request under the same source revision. Files contain up to 80 distinct plaintext training observations. Every run reconstructs the model from the ordered examples. No optimizer state or weights are saved. This permits paired evaluations with different sizes or freezing from identical data. Retain an earlier file for rollback. Checksums detect accidental drift only. Use trusted local files. A source change requires a fresh history. Repeated training rows with changed labels and overlap of earlier training inputs with new queries are rejected. Undetected changes to unseen labels remain possible. Checks gate predictions only. A failed check does not prevent retaining supplied training observations.

## Update and admission

Both arms start from the same seeded encoders, connectivity, attention, spiking dynamics and spline coefficients. Both fit a centered linear ridge readout from the training activations using a small dual system. Its regularization is 0.08 times the mean squared centered feature norm with a numerical floor. In the trainable arm only, one ordered pass updates spline coefficients using the signed prediction residual and the derivative through the attention-weighted interpolation and tanh. The clipped residual is scaled by 0.35 and divided by the squared gradient norm. Knot values stay within [-3,3]. Encoded inputs and spike events do not depend on the spline parameters and can be reused during fitting. A fresh ridge readout is fitted on the resulting activations. No gradient is taken through the readout fit itself.

The learner fixes all scores before the native probes are used for admission. Every audit row and both selected probes must have the correct sign with magnitude at least 0.15. Target fills require magnitude at least 0.45, no parent conflict and abstention from Julius and the direct rule. These are experimental heuristics. The new model never replaces an existing combined answer.

## Reproduce

```powershell
python -B -m unittest -v plastic_tests
python -B plastic_audit.py
```

The paired screen uses six partitions of each of six synthetic families. Models receive the same 40 training examples. Native parents receive only the current ten under their existing protocol, so the parent baseline is not a label-matched model comparison. There are 48 forced targets per trial. Only the first eight are also compared under live admission. The other 40 test classification without abstention. Checks and probes are separate from those targets. The nearest comparison for each network is its frozen arm. Direct linear and quadratic ridge are simpler controls. Random labels are a negative control. Results within partitions are correlated. Timing includes fitting and prediction, excludes parent execution and is affected by machine load.

On the initial 1,440 structured targets, 999 units scored 948 correct after updating and 943 frozen. Quadratic ridge scored 1,044. The small observed change does not establish a reliable advantage from adaptation. The guarded trained 999-unit policy made one error on the random-label control. This is an experimental comparison rather than a replacement for the default policy.
