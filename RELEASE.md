# IX-Julius | standalone distribution

The [universal semantic coordinator](UNIVERSAL.md) makes intent and definition analysis the default before native engine selection, adds compositional world concepts and a local semantic mission, and preserves the earlier public research capability.

The semantic research upgrade adds a native recursive definition/causal proof layer and reconnects the bundled Zero public web research implementation to the normal chat path. See [SEMANTIC.md](SEMANTIC.md) for operational details and limitations.

This release adds optional hybrid learning, observation checkpoints, feature discovery, strategy selection and bounded routing. See the [command guides](README.md#hybrid-neural-experiments) for examples. The default neural population is 999. The original live coordinator remains the baseline. Transfer requires an explicit hint and still passes through local validation and evidence checks.

The CLI reports the distribution version with `python -B -m julius --version`. The pinned core package and historical demo retain their 1.0.0 version for replay compatibility.

## Bundled engines

Both originally pinned engine distributions are present as ordinary source trees in vendor/. They are byte-for-byte the file contents of the original input archives, including their tests, tools, reports, data and license notices. Julius uses those native engines directly. The integrated runtime requires no other project download.

## Reproducibility

From a clean extraction with Python 3.12 or 3.13:

```powershell
python -B -m julius live example-bits.json
python -B -m julius verify
```

The second command checks the release inventory, reruns the historical replay/unit gates, verifies the public live CLI and persistent runtime on live engines, and executes the 72 primary plus 12 sparse native integration cases. It also runs both engine unit suites in disposable copies so upstream tests cannot dirty the distributed source. Verification can take several minutes. Optional parent neural/browser features have their own dependency and test requirements.

`python -B -m julius verify --native-only` runs the standalone native integration gates. `--offline` runs historical replays, and `--source-tests` runs the two engine unit suites. All current live commands use the local source directories automatically. Keep databases and generated state outside the release directory. The manifest detects byte or inventory drift; it is unsigned.

The previous public package used external exact ZIPs. The historical scripts, core engine coordinator, proof records and compatibility fingerprints have been preserved rather than rewritten to make new experiments appear historical. The new loader resolves and validates source files from the original pinned commits. Historical scripts with explicit archive arguments are preserved for provenance; they are not needed by the current public CLI or full verification.

See [component notices](COMPONENTS.md) for origins, identities and licensing. The supplied engines are the same as the earlier evaluation. This packaging correction does not establish new intelligence capability or AGI.

## Evidence

- [Comparative analysis](REPORT20.md) includes controls and failures.
- [Simulation](history/study25/README.md) separates hypothetical branches from observed replies.
- [Transfer](history/study26/README.md) includes hidden changes and acquisition costs.
- [Fixed](history/study27/README.md) and [adaptive](history/study28/README.md) cache reports include timing and memory limitations.
- [Integration](history/study29/README.md) covers contention, recovery and source withdrawal.
- [Standalone validation](verify_bundled.py) executes current integrated verification.
