# NVR Watch delivery and validation status

**Windows installation and simulator verification passed. Physical-recorder acceptance is pending.** The installer creates an empty local database using Alembic. No deployment data is stored in this repository. No physical hardware, real credentials or VLAN access were supplied. This build should be commissioned with a single authorized recorder before wider deployment.

## Delivered

- Windows scripts, 45 offline CPython 3.13 x64 wheels, pinned dependencies, private local data directories, SQLAlchemy models and initial Alembic migration, WAL database, backup and restore tools.
- Local first-run setup, ADMIN and VIEWER roles, Argon2id, server-side expiring sessions, CSRF checks, login throttling, audit history, DPAPI device vault, literal private IPv4 allowlisting, verified HTTPS and read-only operation allowlist.
- Real HTTPX ISAPI client and separate in-memory development simulator. Explicit connection tests, registered device management, bounded manual refresh, cancellation, opt-in polling and a capability matrix. Changing an endpoint with recorded checks archives those checks against the old address.
- English and Arabic UI, local fonts and libraries, light and dark modes, dashboard, list and card views, device detail tabs, health and storage information, recording metadata, history charts, local alerts and diagnostics.
- Ten report types, each available as PDF and XLSX in both languages. Reports share a common monitoring appendix and prioritize the requested subject. Offline and critical reports restrict the recorder set. Daily generation uses stored readings. Report directories are limited to the local profile tree.
- [English setup](README.md), [Arabic setup](README_AR.md), [compatibility checklist](docs/HARDWARE.md), [backup guide](docs/RECOVERY.md), [troubleshooting](docs/TROUBLESHOOTING.md) and [interface notes](dev/design.md). Screenshots show [English light](docs/dashboard-simulator.png) and [Arabic dark](docs/dashboard-ar-simulator.png) simulator sessions.

## Browser export regression

The device filter used to mask the form ID in Chromium. The export button submitted to device registration and was rejected. A dedicated export handler now uses a separate device selector, performs local validation, checks the returned file type and displays a download confirmation. Only historical consumption accepts date ranges. Seven actual browser downloads passed, including both formats, both languages, all-device and individual scopes, and the dialog. No POST was sent during those exports. Run dev/test-exports.cjs with Node, playwright-core and Edge for a local simulator-only check.

The database is initialized at installation time. Existing installations retain their original paths and internal configuration names so credentials, sessions and old daily reports continue to work. Keep the existing data directory when upgrading.

## Verification performed

|Check|Observed result|
|---|---|
|Final pytest run in the installed offline environment|69 passed, 0 failed, 0 skipped in 23.54 seconds. One Starlette warning about future changes to the HTTPX TestClient integration.|
|Clean installation in an isolated Windows workspace|Passed with CPython 3.13.17 x64. pip used the packaged wheels with no index. pip check, DPAPI round trip, assets and database checks passed.|
|Windows launch cycle|Port 8000 was occupied by a pre-existing process. Used set-port.bat with 18423. Verified startup, empty dashboard API, account creation, duplicate prevention, hot backup, stop, restore, restart and sign-in. Browser auto-open was suppressed during this scripted check. The test instance was stopped.|
|Headless Microsoft Edge|Verified setup, range settings, pre-save connection test, registration, five-device simulated refresh, detail analytics and navigation. Checked Arabic dark layout for document overflow at widths 320, 768, 1024 and 1440. No console errors in the final run.|
|Reports|Generated all 40 combinations of type, format and language in tests. Checked embedded fonts, XLSX worksheets, RTL, filters, numeric types and formula safety. Rendered an English and an Arabic multi-page report for visual review. No exhaustive print or screen-reader audit was performed.|
|Simulated ISAPI|Verified Digest challenge handling, authentication rejection after public identity, unavailable endpoints, permission denial, unreachable recorder, timeout, malformed XML and JSON, storage and RAID accounting, two-disk snapshots, channel availability, time spans and recent segment evidence. HTTPX MockTransport does not establish that a particular physical NVR will accept the credentials or schemas.|
|Containment and recovery|Tested read-only method and path expectations, blocked redirects, private subnet restrictions, permissions, CSRF, credential protection, manual default, refresh exclusion and cancellation, stale data, alerts and recovery, report scheduling, backup profile and local history deletion.|
|Physical Hikvision recorders|0 tested. Hardware acceptance remains open, including actual storage retrieval, firmware compatibility, real recording coverage, certificate chains, privilege scope and throughput.|

## Limits requiring attention

1. The supported ISAPI profile is intentionally narrow. Storage values represent selected writable volumes. Reserved or picture space may be included. Verify MB versus MiB, disk membership and usable recording scope on each device. The app does not reconstruct controller RAID levels, storage pools, exact recording-only quotas or reserved bytes.
2. Full SMART attributes, disk temperature and high-temperature alarms, drive model and serial, and camera model are unavailable in this verified schema. Explicit SMART failure states are recognized. Camera codec, resolution and bitrate depend on metadata in a track description.
3. InputProxy cameras and mapped video tracks are covered. A track loop flag is separate from administrator-verified global overwrite. Recent indexed video within 15 minutes is a proxy for recording activity. Instantaneous record state and definitive interruption alarms are unavailable. Motion-based schedules can explain missing recent segments. Spans are bounded to a 365-day search window and cannot prove continuous retention. Dense or incompatible search results can leave gaps and time bounds unknown.
4. The transport supports Digest and equivalent JSON field layouts. Basic-only authentication, IPv6, DNS destinations, firmware-specific encrypted request profiles and undocumented proprietary extensions are outside this adapter. Use only verified monitoring accounts. HTTP does not encrypt telemetry. Prefer HTTPS.
5. LAN TLS deployment, logon task registration, large-fleet performance, all printer layouts and every Windows 10/11 edition have not been validated. The system is a single-workstation, single-process application. No independent penetration test or production certification was performed.

## Launch on this workstation

Extract the ZIP to a fresh, private directory. Do not extract an upgrade over a working database. Install Python 3.13 x64 first. From Command Prompt in the extracted NVR-Watch directory, run these commands in order. The alternative port below was available during testing.

```bat
install.bat
set-port.bat 18423
start.bat
```

Open [the local dashboard](http://127.0.0.1:18423), create the first administrator, authorize a VLAN or a single device /32 in Settings, then add, test and manually refresh one recorder. Use stop.bat when finished. Omit the port command on a machine where the default 8000 is free. Run the test suite with `.venv\Scripts\python.exe -m pytest -q`.
