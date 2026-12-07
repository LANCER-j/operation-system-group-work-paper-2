# v1.0 submission requirements

Live-checked on **7 December 2026**, Asia/Shanghai (same UTC+8 as Macao).

## Current Moodle instructions

- [23 November announcement: Final Report Submission Requirements and GitHub Checking](https://moodle.must.edu.mo/mod/forum/discuss.php?d=54572): each group submits one English PDF through Moodle; filename is the class section and group number; no late submissions. Final GitHub checks were 29 November and 6 December, with finalized code and tag `v1.0` required at the last check on **6 December**.
- [Final Report assignment](https://moodle.must.edu.mo/mod/assign/view.php?id=1023520): opens 1 December 2026 at 00:00; due **15 December 2026 at 23:59**. The observed account had no submission attempt. This work publishes to GitHub and does not submit to Moodle.
- The [1 December announcement](https://moodle.must.edu.mo/mod/forum/discuss.php?d=55076) concerns the last class and does not replace the submission requirements. The [14 November announcement](https://moodle.must.edu.mo/mod/forum/discuss.php?d=54320) also identifies 15 December as the report deadline.
- [Current project instruction](https://moodle.must.edu.mo/mod/resource/view.php?id=1000138) is byte-identical to the local assignment PDF: 214264 bytes, SHA256 `d129642a953ab1ecd7c27bf67dc667887867ec4045b72917bedaf6b76cc2666c`.
- [Current team list](https://moodle.must.edu.mo/mod/resource/view.php?id=1009234) matches the retained list: 129346 bytes, SHA256 `b1d29529c82c9cdd4369eb2872ca8e6058fd4853fd89460b6aa969897ad6b8ce`. The team is **EX2, Group 16**, so the final PDF is **`EX2_Group16.pdf`**.

The actual release date is 7 December, after the announced final GitHub check. No commit/tag timestamp is backdated and no missed weekly check is claimed to be repaired.

## Criteria and delivery map

| Criterion | Delivered material / limitation |
|---|---|
| One English PDF, correct class/group name | `report/EX2_Group16.pdf` and the identically named release attachment |
| Select 1–3 claims linked to paper figures/tables | Report C1/C2, Section 5.1, Figure 1 and Table 2 |
| Environment, versions, source revision and deviations | Report section 2; `docs/environment.md`, `source-lock.json`, kernel configurations and build logs |
| Paper vs. our values; three repeats; mean and sample SD | Report sections 3–5; same units but adapted workload/hardware disclosed, so exact-setting replication is not claimed |
| Traceable data, scripts and logs | 24 formal runs in `results/`, analysis scripts, manifest and raw-trace release assets |
| Verdicts, gap sizes and evidence | Report sections 4/6; absolute/relative gaps; compatibility checks; unresolved causal explanations identified |
| Single-factor extension | Fixed-limit 40-thread extension and December 1/4/16/40/80-thread sweep, each condition n=3 |
| Contributions and AI disclosure | Report section 7; `docs/contributions.md`; only supported contributions are attributed |
| Reproduction instructions and pinned versions | README, environment guide and source lock; legacy package availability and absence of a release-time clean-machine build disclosed |
| No large traces, VM disks or builds in Git | Raw traces are release assets; VM images and kernel binaries excluded |
| Final `v1.0` tag and commit identities | Release tag identifies the final commit; new messages include 邹鑫棠 and 1240028311; older messages are preserved |

## Moodle delivery

Download `EX2_Group16.pdf` from the v1.0 release, or use the byte-identical file under `report/`. A group member still needs to submit that PDF to the [Moodle assignment](https://moodle.must.edu.mo/mod/assign/view.php?id=1023520) before the deadline and verify its submission status there. A GitHub release alone does not complete the Moodle upload.
