# IX-Zero frozen ARC run — provenance (independent run by Claude)

Raw files (byte-for-byte as produced, unmodified): arc-selection.json, arc-external.json, arc-run.log.
This file and SHA256SUMS were added afterwards; they are not raw results.

## Evaluated code
- Source: uploaded archive IX-Zero-main_61dc86.zip, sha256 5c9b008630c7069a311c3be2deeb48ac97d6686cbc4785e0f9d84ec189f7ce87
- Version: pyproject.toml 6.0.0. NO git commit hash exists: the archive contains no .git directory.
- Tree identity: MANIFEST.sha256 verified clean on extraction (its own sha256: 98e68d1200c79313ae14cf02443548422f4ce388f876789def40e8b6d454d2cd).
- Per-file sha256 of every ix_zero/**/*.py plus tools/frozen_arc.py is embedded in arc-selection.json ("source_hashes"); the runner refuses to evaluate if they differ.
- Tree was extracted to /home/claude/ixz3/IX-Zero-main. The 402-test suite was run in that tree before the ARC run (creates __pycache__ only; .py files unchanged).

## Dataset
- fchollet/ARC-AGI (ARC-AGI-1), data/training, 400 tasks, Apache-2.0.
- Downloaded from https://codeload.github.com/fchollet/ARC-AGI/tar.gz/refs/heads/master
- Commit (from the tarball's pax header): 399030444e0ab0cc8b4e199870fb20b863846f34
- Tarball sha256 4eccacd4865c8430bf6fab118378fde070c9829f7e94706ebcf4c61da476fb90 (included here).
- Verified: all 150 task_sha256 values in arc-external.json (50 tasks x 3 solvers) match the corresponding files in this tarball.
- Unlike the repo's six-task diagnostic, these are the upstream files as downloaded, not manual transcriptions.

## Exact command (cwd = repository root)
python3 tools/frozen_arc.py /tmp/arcdl/ARC-AGI-master/data/training --count 50 --seed 620060 --selection /tmp/arc-selection.json --output /tmp/arc-external.json
(--budget defaulted to 10000 candidates per solver; seed 620060 and count 50 are the values documented in docs/RESEARCH_V6.md.)

## Execution history (complete, including the failed attempt)
1. 2026-11-29 ~00:13 UTC: first launch with `nohup ... &`. This wrote arc-selection.json (mtime 00:13:15) and then the process disappeared with an empty log and no output file. Cause not diagnosed (likely reaped with the tool shell). No results from this attempt exist.
2. 2026-11-29 ~00:35 UTC: relaunched detached with `setsid nohup ... < /dev/null &`, same command. The runner found the existing selection record, passed its source-hash and selection-reproduction checks, and wrote arc-external.json (mtime 00:36:47). Wall time under ~90 s.
- arc-run.log is 0 bytes: the runner prints nothing to stdout/stderr on success. There is no further execution log.
- The selection record was therefore generated in attempt 1 and consumed in attempt 2; both used the same unchanged source tree.

## Environment
- Python 3.12.3 (the repo targets 3.11+ and its docs report 3.13; this run used 3.12.3)
- Ubuntu 24.04.5 LTS, Linux 6.18.44-fc-v880 x86_64, 1 vCPU (Intel Xeon @ 2.10GHz), ~4 GB RAM, sandboxed container
- No third-party packages used; stdlib only. Per-task worker timeout 60 s (in the runner).

## Result (from arc-external.json "summary")
- enumerator: 1/50 exact, 0 wrong, 51 abstentions (of 52 test pairs), 485,100 attempted
- objects:    1/50 exact, 0 wrong, 51 abstentions, 206,400 attempted
- relational: 4/50 exact, 0 wrong, 48 abstentions, 5,347 attempted
- Errors: 0. Exact tasks: relational c3e719e8, d10ecb37, 496994bd, cce03e0d; enumerator 68b16354; objects 23b5c85d.

## Limits of this evidence
- Single seed, public training split, not an official ARC score; equal candidate cap is not equal compute.
- Exposure history of the tasks cannot be proven; only the six documented tasks were excluded.
- Run by the same model that reviewed the repository, in a sandbox, not by an independent third party with a reproducible CI record. Treat as a reproducible data point, and re-run it yourself.
- Timings (seconds) are from a 1-vCPU shared container and will differ elsewhere.
