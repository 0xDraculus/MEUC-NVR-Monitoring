# Troubleshooting

|Observation|What to check|
|---|---|
|No matching wheel|Use CPython 3.13 x64 for the bundled package. For another supported interpreter run prepare-offline.bat with the matching version on a connected Windows machine. Recreate the venv by installing into a fresh folder.|
|Missing or changed asset|Restore the distribution files. Do not disable hash validation to bypass an unexpected change.|
|Port already in use|Keep the other application running. Run set-port.bat with NVR Watch stopped and choose another port such as 18423. Then run start.bat.|
|Already running|Use the existing tab or stop.bat. Wait for the server to finish shutting down. Never start multiple Uvicorn workers.|
|Browser cannot connect|Check the console URL, port and protocol. Use 127.0.0.1 rather than localhost with default settings. LAN access requires the exact configured private IP and HTTPS.|
|First account or login trouble|Complete first setup locally. Usernames use letters, numbers, dots, @, hyphens and underscores. Passwords need 12 characters. Wait five minutes after login throttling.|
|Address rejected|Review Settings → Network and monitoring. Enter an authorized RFC 1918 subnet boundary in CIDR or a specific /32. Use the NVR web port. The SDK and RTSP ports serve different purposes.|
|Offline or timeout|Verify device power and the configured address, route, VLAN, firewall and web port using the IT inventory. The timeout applies per request, with an overall device budget. Review the latest diagnostic outcome before retrying.|
|Authentication failed|Stop retries. Verify account status and Digest support with the device administrator. A 401 after a Digest exchange is distinct from a network failure.|
|Permission denied or partial|Check the specific capability. An account may read identity but lack disk or recording search access. Request only the needed monitoring privilege.|
|Certificate error or redirect|Set the correct HTTPS port directly. Verify the trust chain, clock, expiry and IP SAN. Add only the approved issuer PEM if necessary. Redirect targets are ignored.|
|Unsupported, XML, JSON or schema error|Confirm exact model and firmware support. An HTML login page, different root, unauthorized namespace, invalid times or unsupported search dialect will not produce invented values. Check Diagnostics and the hardware guide.|
|Storage history remains visible after failure|Stale values are retained for context. Resolve communication and run a new check. No new zero measurement is inserted. Verify the GB/GiB display preference and the device's MB convention separately.|
|No recording data|Check actual track mapping, permissions and clock offsets. A lack of recent indexed video is not a definitive stopped-recording signal. Review motion-based schedules on the device console.|
|No daily report|Check scheduled time, timezone, filesystem permissions, free space and the Activity logs. The report process needs an active application, existing account and writable subfolder. It never refreshes the NVR.|
|Cannot unlock credentials|Use the Windows account that enrolled the device, or enter both credentials again. Never share DPAPI data or raw diagnostic captures.|

Use **NVR devices → View details → Diagnostics → Download** for a limited JSON export. This omits IP, serial, usernames, passwords, request headers, cookies and tokens. Reports contain infrastructure details and require appropriate access controls.
