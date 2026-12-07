# PR #3 integration record

Integration date: 7 December 2026. User request: resolve and merge PR #3 while preserving the latest experiments and report.

## Inputs and preserved content

- Reviewed main: `3d8b50e96f8a7f5d262f92175369d38ec971a5e7`.
- [PR #3](https://github.com/LANCER-j/operation-system-group-work-paper-2/pull/3): `c4fa7690a4d64d453bb198f137ab40620b3a7e51`, 13 commits by Jiang Yanmao's account `nniunniu`.
- All 393 existing files under `results/`, `report/`, `experiment/` and `build/` are preserved, checked against the pre-merge Git object IDs and file SHA256 values. This includes the 15-run December sweep, nine original formal runs, current analysis scripts, figures and `report/EX2_Group16.pdf`.
- The report SHA256 remains `773dd3f67b1bb9f68f2a31ddb63bdc76b57548c7b1457b9c185541507bde1cd0`.
- The published `v1.0` tag and report attachment are not replaced. The report records PR status at publication; this record describes its later merge.

## Conflict decisions

The merge produced five add/add conflicts. Each is resolved using the reviewed main version:

| File | Reason |
|---|---|
| `report/figures/captions.txt` | Preserve captions accompanying the released figures |
| `report/plot_results.py` | Preserve the current plotting entry point and paths |
| `report/plotting_helpers/NOTICE.txt` | Preserve current third-party attribution |
| `results/analysis.json` | Preserve the reviewed formal-cohort statistics |
| `results/primary-audit.json` | Preserve the current nine-run audit and evidence paths |

## All 283 incoming files

Every path, source blob ID and decision is listed in [pr3-file-disposition.csv](pr3-file-disposition.csv).

| Decision | Files | Destination or treatment |
|---|---:|---|
| Retain existing current counterpart | 148 | 143 are exact existing blob matches; five are the conflicts above |
| Archive historical nonformal evidence | 97 | `evidence/history/pr3/`: smoke tests and superseded 40-thread trials |
| Archive historical source/build notes | 2 | `docs/history/pr3/`, explicitly labeled as historical |
| Archive old trace inventory | 1 | `evidence/history/pr3/trace-archive-manifest.json` |
| Leave raw trace copies in original PR history | 21 | No duplicate large traces added to the final tree; formal traces remain release assets |
| Omit superseded final-tree copies | 14 | Old reports, duplicate summaries/references, obsolete tools and package instructions; original commits retain them |

The four historical cohorts are `cfs-smoke`, `ule-smoke`, `ule-smoke-groups` and `ule-extension40`. The last changed the connection limit as well as the thread count and was superseded by `ule-extension40-fixedlimit`. None is included in current formal statistics. Historical metadata retains its original paths; the old trace inventory is not a promise that every listed trace is a current release attachment.

The original 13 commits become ancestors of main; their timestamps and messages are not rewritten. Consequently, raw-trace objects already committed in the PR remain reachable through that history even though the merged working tree excludes duplicate raw traces. This merge does not erase or conceal the earlier repository contents.

## Verification

The merge is checked for unresolved conflicts, unchanged protected Git blobs/file hashes, exact preservation of archived evidence, eight existing offline tests, the current evidence manifest, and recomputed original/sweep audit results. Machine-readable results are recorded in `evidence/pr3-merge-verification.json`.

A concurrent main-branch commit, `aa950f8`, edited only the README while this merge was being prepared. It was merged without conflicts and its edits were retained. No force push was used; the protected experiments, code and report were unchanged by that additional integration.
