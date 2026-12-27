# mARScom-log roadmap

Automate weekly full backups of the mARScom SQLite database to write-once optical media using standard Linux tools. Each backup must restore a complete database on its own, without the original host, its WAL files or earlier backups.

## Operating profiles

| Setting | General stations | Aggregate stations |
|---|---|---|
| Recommended media | 700 MB CD-R | 4.7 GB DVD-R |
| Default interval | 7 days | 7 days |
| Compression | Enabled | Enabled |
| Estimated media use | 2 CD-Rs/year | 2–6 DVD-Rs/year |

These estimates assume 52 full backups per year. Actual consumption depends on database size, compression and multisession overhead. Both media types still need physical testing to confirm session capacity and reliable retrieval.

## Four phases

1. **SQLite backup and recovery.** Build two shell scripts. Use SQLite’s native backup facility in `mARScom-backup` to capture a consistent snapshot of the live database. Use `mARScom-restore` to restore a selected snapshot to a separate file so the current database stays intact during verification.
2. **Compression and integrity.** Extend both scripts with `zstd`, `sha256sum` and SQLite’s `PRAGMA integrity_check`. Verify that decompression reproduces the original snapshot and that the restored database passes SQLite’s structural checks.
3. **Optical recording and retrieval.** Use `xorriso` to check capacity, append a new session and read back the backup before reporting success. Support listing and retrieving earlier backups. Test both CD-R and DVD-R after ejecting and reloading the disc, including recovery from an earlier session.
4. **Automation and deployment.** Set station profiles and compression in `mARScom-log.conf`. Run `mARScom-backup.service` on a configurable schedule through `mARScom-backup.timer`. Prevent overlapping runs with `flock`, record results in the system journal and notify the operator of failures or media replacement needs. Document installation, configuration, disc rotation and offline recovery.

## Scope

The package consists of the two scripts, one configuration file, two systemd units and operator documentation. Raspberry Pi replication is deferred. The line printer and Last Will remain separate projects.
