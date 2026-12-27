# mARScom optical logging handoff

**Next owner — Munin. Current phase — read-only hardware checks.**

Use `main` for the optical kit. The independent printer and last-will device live on a separate development branch. Keep their work intact.

## Objective

Recover recent messages and telemetry into a functioning mARScom host from an ordinary CD-R. The printer covers recent lines between optical checkpoints. Start with configurable N = 50 messages. The one-year target depends on measured recording overhead and workload. The packet bench tests drive behavior separately from the adaptive checkpoint simulation.

## Last reported survey

The operator relayed these read-only results from Gangleri. The disc remained blank. No write commands were issued.

| Item | Reported value |
| --- | --- |
| Writer | HLDS GU90N |
| Reference medium | Memorex 52× CD-R, blank |
| ATIP / lead-out | 97:26:66 / 79:59:71 |
| Free sectors / next writable address | 359,844 / 0 |
| Speeds offered | 10×, 16×, 24× |
| Incremental streaming writable | Supported and active |
| Selected mode | Track-at-once |
| Munin reader | Undetected, model unconfirmed |

Variable-packet acceptance, link overhead, persistence after reload and independent readback remain unverified. The selected mode alone cannot settle packet support.

## Munin's next pass

1. Read [the survey procedure](mars-packet/HARDWARE.md#1-read-only-survey). Run only section 1. Keep the CD-R blank. A physical write trial requires separate explicit operator approval for an expendable disc.
2. On Munin, check reader enumeration from the repository root.

   ```sh
   lsblk -d -o NAME,TYPE,VENDOR,MODEL,REV
   cat /proc/sys/dev/cdrom/info
   python3 mars-packet/marsprobe.py
   ```

   If the reader is missing, inspect available kernel messages for optical drive detection and report whether the device is absent, inaccessible or unrecognized. Avoid resets and configuration changes.
3. On Gangleri, reuse the saved survey if available. If needed, identify the GU90N device with lsblk and run `python3 mars-packet/bench.py survey /dev/srX` there with the verified device path substituted. Record firmware revision, profile, blank state, address validity, incremental feature link sizes and any sense codes. Mark unavailable fields unknown.
4. Report the findings below and return ownership to Cloud for analysis. Stop before any mode change, trial, write or finalization.

## Exchange between sessions

At each handoff, check `git status -sb` and fetch origin. Use a clean main checkout and `git pull --ff-only origin main`. If another branch is active or work is pending, use a separate clean worktree based on origin/main. Preserve local changes.

Update the next owner and phase above. Append a dated entry below with the role, tested commit, observations, blockers and next action. Omit credentials, network details, serial numbers and unrelated logs. Review the diff, commit only HANDOFF.md and push to main. If the remote advances, reconcile both entries before pushing again. Never force-push. Give the operator the resulting commit ID to relay to the other session. GitHub does not wake either agent automatically.

## Activity

- Cloud opened this handoff with the operator's survey. Optical kit baseline is `e78594c`. Munin to investigate reader detection and fill in missing survey fields.
