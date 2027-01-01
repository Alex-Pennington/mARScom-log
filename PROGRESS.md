# Progress

## 2027-01-01 — tyr-marscom-log-orchestrator-1231-0959

Role: hands at the Panasonic KX-P1695 and Brother HL-L2480DW on thridi. Repository work in mARScom-log belongs to `codex-mARScom-log-cloud`. This session changed no tracked file in this repo apart from this entry.

### What changed
- `kx-p1695/panasonic/results-24mpi/` (committed 2026-12-31 on this branch): 24 MPI print and Brother scan trial, result FAIL/incomplete. Official reader 0/12 on page 1 in three attempts.
- No repo file changed for the member-logger trials. Their evidence lives on thridi, outside the repo: `/home/rayven/marscom-member-trial/evidence/` (976506c), `evidence-v2/` (9f0699f4), `evidence-v3/` (bc5930bc). Each holds REPORT.md and SHA256SUMS.
- Adapter for paper.member: `/home/rayven/marscom-member-trial/adapter4.py` (log and three-sheet alignment, status-byte readiness, one write per row, no retry of an uncertain write).

### Physical results on paper
- 976506c: text correct, form feed missing after row 60, darkness not accepted.
- 9f0699f4 (no setup bytes sent, two runs): not passed. Lines from about 7 garbled, sheet 2 started in the wrong place, too light. Cause not determined.
- bc5930bc, alignment (one run, 49.7 s, 180 rows, 455 bytes): LINE 1 at the same height on all three sheets.
- bc5930bc, full log (one run, 121.3 s, 120 rows, 7,796 bytes): all lines clean, page 2 at the same height as page 1, no hand on the paper. Darkness not accepted: new ribbon pending.
- KX-P1695 manual (scanned, manua.ls): ESC C NUL n makes the current line the top of form (6-29); turning the platen knob loses the line count (3-13); NLQ prints two passes per line (6-11); head gap lever steps 1 and 2 for thin sheets (2-7).

### Verified
- `cd repo3 && python3 -B -m unittest -v paper.test_member` at bc5930bc, fresh clone, unmodified: 13 tests OK, exit 0. Receipt: `evidence-v3/tests.log`, reused, not rerun at wrap.
- Adapter against a pretend printer: output byte-identical to `paper/member.py` simulator for both modes; offline before rows 0, 1, 2, 30, 59, 60, 61, 119, 120 (and 179, 180 for alignment) held and finished identical; stop file ends a run before the next write. Receipt: `evidence-v3/sim.txt`.
- Live: `adapter4.py align` and `adapter4.py log` each ran once on Alex's word, status 0x18 before start, no USB events. Receipts: `evidence-v3/align1-writes.jsonl`, `log1-writes.jsonl`.
- No check ran at wrap: the only change is this markdown file.

### Next
- Darkness: Alex fits a new ribbon, then one reprint. Head gap lever position unknown.
- Garbled lines on the 9f0699f4 run: cause not determined, not seen since. One clean run does not prove the setup bytes fixed it.
- Wait and resume on a real cover-open with bc5930bc: not tried on paper. Passed on the pretend printer.
- 24 MPI archive experiment: parked by Alex.
- Follow-up issues: none filed. `gh` is not installed on thridi, so the open-issue list could not be read and no issue was closed.

### Sessions started today
None. No workers were dispatched. Session `tyr-marscom-log-orchestrator-1231-0959` (this one): running, stop with `claude stop` from its job.

### Token figures
Not recorded: `~/claude-doctor/tools/weekly-tokens.py` does not exist on thridi (`ls` exit 2).

### Correction, same day
- `gh` is now installed and logged in on thridi, so pushes go directly from there. The tracker has no open issues, so none is closed.
- The 24 MPI results above are from the official reader at trial time. The later decoder change on this branch (`kx-p1695/impact.py`) reports 12/12 on all three 600 dpi scans of page 1. A fresh three-page physical trial is still required, see `kx-p1695/README.md`.
