# Backup and recovery

The standard database is data/production/monitor.sqlite. SQLite uses WAL and foreign keys. Do not copy the active main database file alone. Database rows include account hashes, encrypted device credentials, sessions, network details and history. Treat every backup as confidential. Store an access-controlled external copy according to university policy.

## Routine procedure

1. Run backup.bat as the NVR Watch Windows user. It uses the SQLite online backup interface, verifies integrity and publishes the file under data/production/backups. The output names the file.
2. The daily backup is on by default once an administrator exists. The scheduler checks each minute and on startup. It keeps seven auto backups by default. Manual and pre-restore backups are kept until an operator retires them. Adjust retention in Settings.
3. Back up the .env file, server certificate and key separately and securely if LAN access is in use. Keep generated daily reports separately if retention is required. SQLite stores the report index and paths. Exported files are not part of the database backup.
4. Test restoration in a separate, secured installation. Keep this copy disconnected from the device VLAN until its allowances are reviewed.

## Restore a known-good backup

1. Use stop.bat and wait for shutdown. The launcher lock blocks restore while the application is running. Keep a separate copy of the current database backup.
2. Run restore.bat. Paste the full path of the trusted .sqlite backup when prompted or pass the quoted path as the first argument. Type RESTORE. Only use files created by this application and protected from modification.
3. The tool checks the profile marker, schema revision, SQLite integrity, foreign keys and administrator presence. It creates a safety backup before replacing a current database. Production and simulator profiles cannot restore over each other. Restore signs out all sessions and turns off automatic checks.
4. Start the app and sign in using an administrator from the restored database. Check the restored port, time zone, active devices, ranges, scheduler and report directory. Review stale readings. Test one known device before a wider refresh.
5. DPAPI credentials are bound to the Windows user and ordinarily the computer. On a new machine or inaccessible profile, edit each device and enter both credentials again. There is no exportable plaintext key. If all administrator passwords are lost, use a trusted backup with a known administrator or provision a fresh private data directory. No authentication bypass is provided.

Historical retention removes expired refresh results with dependent readings and resolved alerts. The last attempt, latest snapshot and last usable storage observation are retained for context. Archive keeps local history subject to this policy and removes the device credential row. Deleting local history does not delete external backups, audit entries, reports or recordings on any NVR.
