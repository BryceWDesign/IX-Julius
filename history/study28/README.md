# IX-Julius | Study 28

## Digital NOS Phase 2

The optional adaptive controller decides which verified replays to keep as requests arrive. It helps when occasional scans would otherwise displace frequently reused histories. Study 27's fixed cache performed better when the active set changed quickly. Both remain available. The system does not automatically benchmark itself or switch between entire controllers.

### Using the controller

Use standard-library Python 3.12 or 3.13 in the extracted folder. This PowerShell demo creates two transfers in a new temporary store.

```powershell
$db = Join-Path $env:TEMP (([guid]::NewGuid().ToString()) + '.db')
python -B -c "from study28 import setup; import sys; setup(sys.argv[1],2)" $db
python -B run28.py $db --capacity 4 --bytes 512 batch q0 q1 q0 q0
```

Expect three misses and one hit. An invocation starts empty. Use a batch or keep a julius.adaptive_nos.AdaptiveMemory instance alive for reuse. The archive, start, show and answer commands follow history/study26/README.md. The original uncached and fixed controllers remain accessible through run26.py and run27.py.

### Decisions and resource limits

- On the first successful replay the controller tracks only the receipt. A second recent visit replays and stores the observations. Further hits reuse those observations after verifying the original record, linked job and archive. Cached observations still pass through the original merge checks. No forecasts enter the cache.
- One-time visits can displace tracking receipts. Only repeated visits can evict a stored replay. Eviction follows least recent use. Each observation takes one encoded byte containing its six input bits and one output bit.
- Capacity defaults to 32 stored replays and permits 0 through 128. Tracking holds at most twice that many receipts. The encoded budget defaults to 4,096 bytes and permits 0 through 65,536. It includes 32 bytes per tracked or stored receipt plus packed observations. Either zero disables storage. When space allows, admission reserves 32 bytes for a new tracking receipt. A tighter budget can leave no space to track new visitors until clear() or restart.
- stats() reports counters and encoded usage. clear() resets both. The byte budget covers encoded data only. Python objects, transient planning work and SQLite require additional memory. Each batch view uses a separate transaction. This is a trusted local store.

### Measurements

All 161 transfer inspections matched the uncached views across both alternative controllers. The study used 26 generated majority worlds and four replay slots for each cached arm. Median wall time in milliseconds across nine rounds follows. Each cell lists uncached / fixed / adaptive.

| Request stream | Requests | Fixed / adaptive hits | Linux Python 3.12 | Linux Python 3.13 |
|---|---:|---:|---:|---:|
| Single | 1 | 0 / 0 | 1.86 / 2.06 / 2.03 | 2.33 / 2.21 / 2.25 |
| One pass | 26 | 0 / 0 | 46.76 / 48.64 / 43.72 | 43.98 / 45.65 / 45.36 |
| One repeated history | 32 | 31 / 30 | 71.20 / 21.60 / 20.96 | 83.47 / 23.17 / 24.37 |
| Two recurring histories amid scans | 40 | 2 / 12 | 71.28 / 72.20 / 53.84 | 71.84 / 69.62 / 64.82 |
| Switch between two sets of four | 32 | 24 / 16 | 52.18 / 26.56 / 35.35 | 68.02 / 31.88 / 42.63 |
| Cycle through six histories | 30 | 0 / 8 | 57.82 / 56.34 / 52.70 | 66.23 / 73.27 / 53.32 |

For the mixed stream, retained Python allocations fell from 13,644 to 3,337 bytes on 3.12 and from 13,660 to 3,353 on 3.13. Peak traced allocations fell much less, from 404,705 to 385,243 and from 404,657 to 385,195 bytes. These are single separate tracemalloc passes with the controller still alive after garbage collection. They exclude native allocations outside the tracer. Total process memory was not measured.

Each timing includes a fresh controller, SQLite checks and replay. It excludes fixture creation, interpreter startup and printing. Times vary with machine load. A one-pass scan had zero hits. Small differences there are weak evidence for choosing a policy. Adaptive admission took about one third longer than fixed caching on the shifting stream because each new history needed a second visit before admission. No claim of broader reasoning improvements follows from these measurements. Hidden source changes remain a limitation.

### Verification and continuity

```powershell
python -B study28.py
python -B study28.py --time
python -B verify28.py
```

PROTOCOL28.md and freeze28.sha256 record the design and implementation before measurement. See summary28.json for counters and bench28-312.json and bench28-313.json for raw timing and memory data. CI checks deterministic behavior independently of machine speed. The verifier accepts optional pinned Zero and Vincent ZIPs in that order for live checks. Local validation used Linux. The workflow also targets Windows.

Study 27 archive SHA-256 was 2473dfefbf8bd325c67dc94f2cf8ab97a9fa551d03dbb18a20f8b7ddb2f82dc2. Its guide, inventory, workflow and live retest are in history/study27. Existing licenses remain intact including Apache 2.0 for arc17.zip.

