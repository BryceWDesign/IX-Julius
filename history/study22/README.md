# IX-Julius | Study 22
## Persistent local execution and recovery

Julius can now reopen a completed batch without running either parent again. A pending batch has no visible predictions. An explicit retry starts inference from the saved request and spends another attempt. A withdrawn job remains withdrawn. The runtime is command-driven and does not install or start a background service.

The inference rules and admission criteria from Studies 20 and 21 are unchanged. This milestone measures recovery and state consistency. It does not measure an increase in reasoning accuracy.

### Quick start on Windows

Extract the package and run these commands in PowerShell from the extracted folder. Use Python 3.12 or 3.13. Only the standard library is required. Keep the pinned, trusted parent ZIPs separately. This example expects them one directory above the extracted folder.

```powershell
python -B verify22.py
$db = Join-Path $env:LOCALAPPDATA "IX-Julius-22.sqlite3"
python -B run22.py $db init
python -B run22.py $db submit demo example-bits.json "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip" --scope demo --revision v1 --origin example --limit 2
python -B run22.py $db show demo
```

Run init only for a new database. It refuses to overwrite an existing file. The first submit creates the job. Repeating it with the same configuration returns the current state. The same ID cannot be reused with changed evidence, source, version, scope or budget. Use a fresh ID for new work. After closing PowerShell, set $db again, return to the extracted folder and use show. Reading an existing result needs no archives.

The result includes phase, generation, attempt, limit, anchor and outputs. The anchor identifies one committed version of one job. An output of null for a target means withheld. The julius and combined arrays are separate policies. See [the batch interface](../../history/study20/README.md) for input formats and their interpretation.

### Recovery and withdrawal

Check the job after an interruption. If absent, submit the original request again. If complete, read the existing result. If pending, make sure the original process has stopped or that you intend to supersede it. Then use the current pending anchor.

```powershell
$job = python -B run22.py $db show demo | ConvertFrom-Json
if ($job.phase -eq 'pending' -and $job.attempt -lt $job.limit) {
    python -B run22.py $db retry demo $job.anchor "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
}
```

To invalidate a result or cancel a pending job after its evidence changes, use the following commands. Withdrawal is terminal for this ID.

```powershell
$job = python -B run22.py $db show demo | ConvertFrom-Json
python -B run22.py $db withdraw demo $job.anchor "source revised"
```

For rollback detection, retain the latest committed anchor independently of the database. Use `python -B run22.py $db show demo --anchor $savedAnchor` before relying on a restored copy. An anchor read from that same restored copy cannot establish freshness. An older database and its older receipt remain mutually consistent. The runtime does not manage an external receipt service.

### Design and limits

- Explicit creation initializes a local SQLite database with an instance identifier. Transactions use FULL synchronous mode. One writer reserves an attempt and commits a unique pending version before the parent programs run. Inference happens outside the write transaction.
- Study 21 recomputes the projection probes. The runtime persists the request layout, training and audit examples, the two selected pool answers, context and budget. Other pool labels are replaced with null. No target labels are requested. Stored data is local and unencrypted. Use a private path outside the repository.
- Publication compares the reservation anchor inside the write transaction. The new generation, result, evidence graph and receipt commit together. A delayed result from an earlier attempt cannot replace a newer generation. A failed inference or rejected response remains pending and charged.
- A retry re-executes the batch from the beginning. It cannot resume an interpreter halfway through a computation. The limit is per job, from one to sixteen attempts, with two by default. An exhausted job cannot be retried. Correct the cause before intentionally creating a new job.
- Withdrawal removes the active result and packet from the job record. It retains the request and reason. It is a logical withdrawal, not secure deletion. The store holds the current state, without an append-only history. It does not retroactively retract results previously copied elsewhere.
- State checks assume a trusted host. They detect accidental changes and stale expected versions. They cannot authenticate an adversarial database or detect an invisible change in the underlying rule. Only run trusted pinned parent code. No cloud service, pretrained model or external inference is required.
- Process exits were tested on Linux. This does not establish behavior during power loss, disk failure, network filesystem outages or Windows execution. The runtime is for local batch work. Do not use these semantics to guarantee exactly-once external side effects.

### Evidence

All 72 archived batches across bits, numbers and grids reopened with both policy outputs intact across 456 target positions. The archive study uses stored worker results. All 72 repeated submissions avoided another inference call. All 72 withdrawals suppressed outputs. Three additional end-to-end command-line examples ran the actual engines, reopened in new processes and matched the Study 20 references.

| Forced child exit | On reopening | After recovery | Attempts charged |
|---|---|---|---:|
| Before reservation commit | Absent | Complete | 1 |
| After reservation commit | Pending | Complete | 2 |
| Before publication commit | Pending | Complete | 2 |
| After publication commit | Complete | Complete | 1 |
| Before withdrawal commit | Complete | Complete | 1 |
| After withdrawal commit | Withdrawn | Withdrawn | 1 |

A separate live interruption terminated a process after both parent results had been computed and before publication. The next process saw no outputs. One retry produced the expected decisions at generation three. Concurrency tests cover four simultaneous submissions and a delayed first worker that loses its reservation to an explicit retry. The stale-copy test demonstrates both detection with a newer anchor and acceptance without it.

Run the full offline checks with `python -B verify22.py`. For fresh native verification run the following command.

```powershell
python -B verify22.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The offline verifier includes the Study 20 regression, Study 21 compatibility study, current unit tests, archived recovery and six child exits. Test databases are temporary. The workflow is configured for Ubuntu and Windows, Python 3.12 and 3.13. Hosted Actions remain unverified.

### Files and research notes

- julius/runtime.py implements persistence. run22.py exposes the commands. study22.py and test_runtime.py exercise recovery. PROTOCOL22.md describes the test design and summary22.json records the recovery outcomes.
- history/study21 preserves the prior guide, inventory, verifier, workflow, ignore rules and retest log. The Study 21 ZIP digest was c5b76c9405c5a8e63f5f3ea398d375e23426eb9652a3da964c796c38fe5eb902. Earlier manifest checks use the archived ignore rules so the new database exclusions do not alter the historical baseline.
- Parent archives remain separate. The inherited arc17.zip retains the public ARC evaluation data and its own Apache 2.0 license.
