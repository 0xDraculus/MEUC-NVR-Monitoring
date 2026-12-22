from sqlalchemy import select

from .config import limits
from .db import Alert, Disk, now


def update(db, device_id, checks):
    active = {
        a.key: a
        for a in db.scalars(
            select(Alert).where(Alert.device_id == device_id, Alert.resolved == None)
        )
    }
    for key, value in checks.items():
        if value is None:
            continue
        row = active.get(key)
        if value:
            if row:
                row.seen = now()
                row.severity = value
            else:
                db.add(Alert(device_id=device_id, key=key, severity=value, seen=now()))
        elif row:
            row.resolved = now()


def evaluate(db, d, cfg, outcome, summary, disks, cameras, caps):
    ok = outcome in ("online", "partial")
    checks = {}
    if ok:
        for key in (
            "offline",
            "timeout",
            "auth",
            "denied",
            "certificate",
            "protocol_error",
            "connection",
            "stale",
        ):
            checks[key] = False
        if caps.get("digest") != "working":
            checks.pop("auth", None)
        if "auth" in caps.values():
            checks["auth"] = "critical"
        if "denied" in caps.values():
            checks["denied"] = "warning"
        if "timeout" in caps.values():
            checks["timeout"] = "warning"
    else:
        checks[
            outcome
            if outcome
            in ("offline", "timeout", "auth", "denied", "certificate", "protocol_error")
            else "connection"
        ] = "critical"
        if outcome in ("auth", "denied"):
            checks.update(offline=False, timeout=False)
        update(db, d.id, checks)
        return
    pct = summary.get("pct")
    checks["storage_missing"] = "warning" if pct is None else False
    if pct is not None and summary["overwrite"] == "off":
        warning, _, critical = limits(d.options, cfg)
        checks["low"] = "warning" if warning <= pct < critical else False
        checks["full"] = "critical" if pct >= critical else False
    elif pct is not None and summary["overwrite"] == "on":
        checks.update(low=False, full=False)
    if caps.get("disks") == "working":
        previous = set(db.scalars(select(Disk.slot).where(Disk.device_id == d.id)))
        present = {x["slot"] for x in disks if x["health"] != "missing"}
        for slot in previous:
            checks["missing:" + slot] = "critical" if slot not in present else False
        for row in disks:
            h = row["health"]
            key = row["slot"]
            if h not in ("unknown", "missing"):
                checks["failure:" + key] = "critical" if h == "faulty" else False
                if row.get("property") or h == "abnormal":
                    checks["abnormal:" + key] = (
                        "warning"
                        if h == "abnormal" or row["property"] in ("RO", "readonly")
                        else False
                    )
    for c in cameras:
        ch = c["channel"]
        if c.get("online") is not None:
            checks["camera:" + ch] = False if c["online"] else "warning"
        if c.get("recording") is not None:
            checks["silent:" + ch] = False if c["recording"] else "warning"
        if c.get("retention") is not None:
            minimum = d.options.get("minimum") or cfg.minimum
            if minimum < 365 or c["retention"] >= minimum:
                checks["short:" + ch] = "warning" if c["retention"] < minimum else False
    update(db, d.id, checks)
