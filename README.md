# NVR Watch

**Read-only monitoring for Hikvision network video recorders on Windows.**

Check free storage, disk health, camera status and recording history from one workstation. Review the last successful reading for each recorder, refresh selected devices on demand and export reports in English or Arabic.

[Arabic guide](README_AR.md) · [Hardware checklist](docs/HARDWARE.md) · [Validation results](STATUS.md) · [Backup and recovery](docs/RECOVERY.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

![NVR Watch simulator showing the storage total, disk and camera counts, active alerts and individual recorders](docs/dashboard-simulator.png)

*Simulator data. Two of the five recorders in this example supplied a usable storage reading. [View the Arabic dashboard in dark mode](docs/dashboard-ar-simulator.png).*

> **Validation status**  
> The [test report](STATUS.md) covers Windows installation and the simulator. Physical recorder validation is pending. Check one authorized device against its own console before using these readings for operational decisions.

## Install on Windows 10 or 11

1. Install **64-bit CPython 3.13** with pip, venv and the Python launcher or PATH enabled. The included [offline wheels](wheels/) target this interpreter and platform.
2. Clone the repository or extract the complete ZIP to a private, writable folder such as `C:\NVR Watch`. Run the application under the Windows account that will operate it. Keep data off network drives and shared folders.
3. Run `install.bat` and wait for **Installation complete**. It prepares the virtual environment, installs dependencies, checks the assets and Windows credential protection, and initializes SQLite.

## Explore the simulator

Run `simulate.bat` and open [the simulator](http://127.0.0.1:8011). Confirm the simulator banner. This mode has its own database and supplies responses through an in-process HTTPX transport.

Create a simulator administrator. Under **Settings → Network and monitoring**, allow `10.0.0.0/24` in this test profile. Add a recorder with a fixture address and fictional, nonempty credentials. Choose **Refresh** to save a reading.

| Simulator address | Expected behavior |
| --- | --- |
| `10.0.0.1` | Two healthy disks |
| `10.0.0.2` or `10.0.0.3` | Connection failure or timeout |
| `10.0.0.4` or `10.0.0.5` | Rejected credentials or limited permissions |
| `10.0.0.6` or `10.0.0.7` | Malformed storage response or slow response |
| `10.0.0.8` | Disk and camera faults |
| `10.0.0.9` | High utilization and short retention |

Use these addresses only in the marked simulator. Run `stop-simulator.bat` to finish.

## Connect an authorized recorder

1. Run `start.bat` and keep its window open. Visit [the local dashboard](http://127.0.0.1:8000). If port 8000 is occupied, stop the app and use `set-port.bat` to select a free port.
2. Create the first administrator immediately on a trusted workstation. Choose a password of at least 12 characters. The installer leaves the database empty.
3. In **Settings → Network and monitoring**, authorize the approved private IPv4 subnet in CIDR notation. Use `/32` to restrict it to a single device. The list starts empty. Leave automatic monitoring off for manual operation.
4. Select **NVR devices → Add device**. Supply a literal IPv4 address, web port, protocol and dedicated read-only credentials. Prefer HTTPS with a certificate valid for the device IP. If needed, provide the issuing CA's public certificate in PEM format. Keep private keys out of the form.
5. Choose **Test connection** and review the model, firmware, storage and camera access. Save the device, then choose **Refresh**. A connection test is temporary. Refresh writes the observation to history.
6. Compare the readings with the recorder console using the [hardware checklist](docs/HARDWARE.md). Confirm the capacity unit, storage scope and overwrite policy for each model.

For more devices, repeat registration and select the rows to refresh. Disabled devices are skipped. Cancelling preserves completed observations. Archiving or removing a local entry leaves the physical recorder unchanged. Use `stop.bat` and wait for shutdown before moving files, changing the port, updating or restoring the installation.

## Interpret a reading

| Indicator | Meaning |
| --- | --- |
| Capacity | Dashboard totals count only enabled devices with a current value for that metric. Stale or failed readings remain visible with their age. A dash means unavailable. |
| Storage scope | Writable volume capacity can include pictures and reserved space. Physical disks and virtual arrays are counted separately to avoid double counting. |
| Usage alerts | Default bands start at 75%, 90% and 95%. The red usage band requires a verified overwrite-off policy. Growth estimates need a stable period without overwriting. |
| Recording activity | A recent indexed clip is evidence of activity at check time. The first and last indexed clips cannot establish uninterrupted recording. |
| Incidents | Device conditions are evaluated on refresh. A local timer can flag stale data. Acknowledged alerts remain until a check confirms that the condition cleared. |

Open **Diagnostics** for failures. Under **Analytics**, Ctrl-click devices to compare actual check times. Archived devices remain available for historical analysis.

## Reporting and access

- **Reports** offers ten views, including capacity, disk health, offline devices and daily summaries. Each supports PDF and Excel in both languages. Page loads and report generation use stored observations. Automatic polling is a separate option.
- **Daily summaries** default to 08:00 in `Asia/Baghdad`. The running scheduler catches up the current day once per format. Older missed days are skipped. The application stores timestamps in UTC.
- **ADMIN** manages settings, users, devices and checks. **VIEWER** reads results and exports reports. Sessions expire after eight hours. Editing an account ends its sessions.
- **Credentials** use Windows DPAPI under the operating account. Protect that account, exported reports and backups. Re-enter both credential fields to rotate a stored device login. See [backup and recovery](docs/RECOVERY.md) before moving machines.
- **Startup** is optional. Run `startup.bat` to register a logon task or `startup.bat remove` to unregister it. The task runs in the signed-in user's profile.

<details>
<summary>Optional access from a management LAN</summary>

Complete local setup first and stop the app. Copy `.env.example` to `.env`. Set `MEUC_HOST` to a private interface IPv4 address, `MEUC_CERT` to the server certificate chain and `MEUC_KEY` to the protected private key file. Use an IP SAN certificate trusted by clients. Limit incoming TCP traffic to authorized management clients in Windows Firewall. Restart and use HTTPS on that address. Restore the loopback address to disable LAN access.

</details>

## Architecture and development

A single Uvicorn process serves FastAPI, handles scheduled jobs and manages the refresh queue. SQLAlchemy and Alembic manage the local SQLite database in WAL mode. The browser uses bundled assets. Normal operation needs no cloud account, CDN, Docker or Node.js.

- [Recorder adapter](app/hik/) handles ISAPI requests, disk accounting and recording metadata.
- [Report generation](app/reports.py) builds Excel and PDF exports from saved checks.
- [Simulator](dev/simulator.py) supplies synthetic recorder responses.
- [Design references](docs/MEUC-NVR-Prompt.txt) describe the original scope. Use the [validation report](STATUS.md) for implemented behavior and limits.

For a different supported Python version (3.11 or newer), run `prepare-offline.bat` on a connected Windows x64 machine with the matching interpreter. Copy the application, migrations, static files, templates and wheels to the destination. Exclude `data`, `.env` and `.venv`.

Run tests from the project in Command Prompt with `.venv\Scripts\python.exe -m pytest -q`. Test data is temporary. Frontend source is in static and templates. For CSS development, compile dev/tailwind.css with Tailwind CLI 3.4.19 against templates/*.html, static/core.js and static/views.js. Regenerate assets.sha256 after intentional asset changes and review the changes before installing. No build step is required for normal use.

The design uses [Microsoft DPAPI](https://learn.microsoft.com/en-us/windows/desktop/api/dpapi/nf-dpapi-cryptprotectdata), an explicit address allowlist and [OWASP SSRF prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).
