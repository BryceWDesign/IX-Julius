# Choosing experiments across sources

Run `python -B -m julius explore demo` to watch Julius investigate two deterministic devices. It starts with 13 examples per device. One uses six-bit parity and one uses a three-input majority. Only the observation function knows those rules. Look for `native_refuted` in the trace. A reply eliminates every surviving three-input explanation for A. Julius continues with the larger library. It then tests both settled models against fresh permitted inputs.

## Use another device

Use a fresh database **outside** the release tree. On Windows, run from the project root.

```powershell
$db = Join-Path $env:TEMP ("julius-" + [guid]::NewGuid() + ".db")
python -B run23.py $db init --budget 24
python -B run23.py $db mode exploratory
$d = python -B -m julius explore start $db lab example-explore.json | ConvertFrom-Json
$d.question
```

To supply a real observation, enter its binary label when prompted. Repeat while a question remains.

```powershell
if ($null -ne $d.question) {
    $label = Read-Host $d.question.prompt
    $d = python -B -m julius explore answer $db lab $d.anchor $d.question.source $label | ConvertFrom-Json
    $d.question
}
```

Resume with `python -B -m julius explore show $db lab`. A Python host can instead call `Exploration(path).run("lab", observe_one)` with a trusted, read-only function taking (source, six_bit_tuple) and returning an integer 0 or 1. See run_explore.py. Use one driver per store. A crash after a read and before commit can repeat that read. An accepted answer cannot be replayed with the old anchor. The store detects accidental edits and is not an authentication boundary.

Supply 1 to 8 separately named, fixed sources. Each lists known input/label pairs and disjoint allowed inputs. No target list is required. Inputs outside the grant can receive predictions but are never queried. The campaign limit is 0 to 64 questions across all sources, also bounded by the store's remaining exploratory allowance. Each issued question costs one unit. Stop returns the store to rest. Use a new key and fresh source identity if the device changes.

## What is learned

The planner starts with Julius's 4,524 distinct Boolean rules depending on at most three inputs. It adds 948 nonconstant truth tables over the count of active bits in every subset of four to six coordinates. No fitting labels enter rule generation. Each observation removes incompatible rules for its own source. These are finite, predefined hypothesis families. The system cannot invent a new family or recover an eliminated rule after a bad label.

At each step Julius considers every permitted input that separates surviving rules. Under a uniform distribution on those rules it maximizes expected newly unanimous predictions on other inputs, then summed variance reduction, then the smaller vote count. Exact fractions avoid floating point ties. Remaining ties use source and input order. Vote fractions describe this model set and have no empirical calibration.

When no source has a permitted split, Julius challenges unanimous predictions. It selects the least checked eligible source, then a permitted point maximizing minimum Hamming distance to prior observations. It stops testing each source after three agreements, a contradiction or exhaustion. A single unexpected reply here eliminates all explanations for that source. Other sources continue.

Read `reports[source].answers` in binary order 000000 through 111111. Null means withheld. The provisional field exposes consensus for diagnostics before three checks. Even checked consensus can be wrong. With too little budget or too few permitted points it is possible to receive no checked answers.

## Paired evaluation

Run `python -B exploration_audit.py` and repeat with `--budget 4`. Each prints JSON lines. Redirect outputs outside this directory. Each condition uses seeds 42000 to 42039, three sources per seed and 12 known, 16 permitted and 36 untouched evaluation points per source. Labels for evaluation never enter the planner. Native uses random three-input truth tables. Mixed combines one such table with parity and strict majority over four to six coordinates. Outside assigns independent random bits. Seeds 41000 to 41039 were used during exploratory development before adding the checks.

Each cell gives correct / wrong / withheld across 4,320 unseen labels with up to 24 questions per three-source campaign.

| Method | Native | Mixed | Outside |
|---|---|---|---|
| Passive expanded library | 1844 / 0 / 2476 | 2453 / 0 / 1867 | 611 / 619 / 3090 |
| Prior intrinsic selector in rotation | 4229 / 0 / 91 | 2105 / 363 / 1852 | 662 / 682 / 2976 |
| Random informative input | 4225 / 0 / 95 | 4178 / 0 / 142 | 828 / 842 / 2650 |
| Fixed source rotation | 4225 / 0 / 95 | 4178 / 0 / 142 | 824 / 846 / 2650 |
| Adaptive without checks | 4225 / 0 / 95 | 4178 / 0 / 142 | 824 / 846 / 2650 |
| Adaptive with checks (default) | 4204 / 0 / 116 | 4178 / 0 / 142 | 88 / 84 / 4148 |

Only the last row requires three successful challenges. The legacy comparison changes both rules and selection. At this budget rotation and adaptive selection tied. The mixed improvement over legacy largely reflects the expanded rule family. Checks increased mixed observations from 258 to 618, and reduced random-label errors largely through abstention. Of 172 random-label predictions still issued, 84 were wrong.

At four questions, adaptive provisional predictions on mixed cases gave 3793 correct versus 3654 in rotation, both with 157 total calls and zero wrong. Adaptive won 21 paired seeds, tied 17 and lost 2. Checked output withheld every native and mixed prediction at that budget. These synthetic tests measure bounded question selection, not open-ended autonomy. The feature is opt-in and does not change the live engine coordinator or neural weights.
