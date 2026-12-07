# v1.0 submission requirements

Checked on 7 December 2026 (Asia/Shanghai).

The user requests a complete v1.0 GitHub submission including the latest experiments. This supersedes the earlier code-only weekly package; the old commit history is preserved.

## Sources and live-check status

- Course: [CS340 Moodle course](https://moodle.must.edu.mo/course/view.php?id=120258).
- Local reference: `2609_CS340_Research_Paper_Replication.pdf`, supplied course assignment, and the course team list for Group 16.
- Latest Moodle instructions: **not yet verified**. The course redirected to the university login page during this check. This document does not represent the local PDF as a newly retrieved instruction or assert that the final deadline has been checked.

## Local assignment criteria and delivery map

| Criterion | Prepared material |
|---|---|
| English final report; select 1–3 paper claims | `report/Paper02_Replication_Report_EN.pdf`, claims C1/C2 |
| Environment, versions, source revision and deviations | Report section 2; `docs/environment.md`, `source-lock.json`, kernel configurations and build logs |
| Paper vs. our values, same units; at least three repeats; mean and sample SD | Report sections 3–5; incompatible workload settings explicitly disclosed |
| Traceable data, scripts and logs | Per-run `results/`, analysis scripts, manifest and raw-trace release assets |
| Verdict, discrepancy sizes and supported interpretation | Report sections 4 and 6; absolute/relative gaps and limits of causal evidence |
| Single-factor extension | Fixed-limit 40-thread extension and December 1/4/16/40/80-thread sweep, each condition n=3 |
| Contributions and AI disclosure | Report section 7; `docs/contributions.md`; one member's individual contribution remains unconfirmed |
| Reproduction commands and fixed source/tool versions | `README.md`, environment guide and source lock; a fresh clean-machine build is not claimed |
| Keep large traces, VM disks and build outputs out of Git | Trace ZIPs as release assets; images and kernel binaries excluded |
| Final `v1.0` tag; identity in commit messages | To be verified when the release is published; historical messages are preserved |

No Moodle assignment upload is performed by this repository update. Deadline, portal-specific filename/format changes, and any new instructor instruction remain subject to the live Moodle check.
