from fastapi import HTTPException
from sqlalchemy import select

from .alerts import evaluate
from .config import allowed, limits
from .db import (
    Alert,
    Building,
    Camera,
    CameraReading,
    Capability,
    Credential,
    Department,
    Device,
    Disk,
    DiskReading,
    Recording,
    Result,
    Snapshot,
    Storage,
    now,
)
from .hik.storage import forecast
from .security import seal, unseal


def get_device(db, id):
    d = db.get(Device, id)
    if not d or d.alias:
        raise HTTPException(404, "missing")
    return d


def group(db, table, name):
    if not name.strip():
        return None
    row = db.scalar(select(table).filter_by(name=name.strip()))
    if not row:
        row = table(name=name.strip())
        db.add(row)
        db.flush()
    return row.id


def fields(db, d):
    return dict(
        d.options,
        name=d.name,
        ip=d.ip,
        port=d.port,
        protocol=d.protocol,
        enabled=d.enabled,
        building=db.get(Building, d.building_id).name if d.building_id else "",
        department=db.get(Department, d.department_id).name if d.department_id else "",
    )


def origin(d):
    return f"{d.protocol}://{d.ip}:{d.port}"


def credentials(db, f, d=None):
    user = f.username.get_secret_value() if f.username else ""
    password = f.password.get_secret_value() if f.password else ""
    if (
        d
        and origin(f) == origin(d)
        and f.ca == d.options.get("ca")
        and not user
        and not password
    ):
        return unseal(origin(d), db.get(Credential, d.id).secret)
    if (
        not (user and password)
        or ":" in user
        or any(ord(c) < 32 for c in user + password)
    ):
        raise HTTPException(422, "credentials")
    return user, password


def validate(form, cfg):
    if not allowed(form.ip, cfg):
        raise HTTPException(422, "range")
    a, b, c = limits(form.model_dump(), cfg)
    if not a < b < c:
        raise HTTPException(422, "limits")


def save(db, form, cfg, d=None):
    validate(form, cfg)
    duplicate = db.scalar(select(Device).filter_by(ip=form.ip, port=form.port, alias=0))
    if duplicate and duplicate != d:
        raise HTTPException(409, "duplicate")
    secret = credentials(db, form, d)
    if d and (d.ip != form.ip or d.port != form.port) and latest(db, Result, d.id):
        # Preserve previous observations against their original network endpoint.
        d.alias = d.id
        d.enabled = False
        db.delete(db.get(Credential, d.id))
        db.flush()
        d = None
    if d is None:
        d = Device()
        db.add(d)
    data = form.model_dump(exclude={"username", "password"})
    d.building_id = group(db, Building, data.pop("building"))
    d.department_id = group(db, Department, data.pop("department"))
    for k in ("name", "ip", "port", "protocol", "enabled"):
        setattr(d, k, data.pop(k))
    d.options = data
    db.flush()
    db.merge(Credential(device_id=d.id, secret=seal(origin(d), *secret)))
    return d


def latest(db, table, id):
    return db.scalar(
        select(table).filter_by(device_id=id).order_by(table.id.desc()).limit(1)
    )


def persist(db, d, job, duration, result, cfg):
    at = now()
    code = result["outcome"]
    features = result.get("features", {})
    attempt = Result(
        device_id=d.id,
        job_id=job,
        duration=round(duration, 2),
        outcome=code,
        features=features,
        at=at,
    )
    db.add(attempt)
    db.flush()
    if code == "cancelled":
        return
    db.merge(Capability(device_id=d.id, features=features, at=at))
    s = result.get("summary", {})
    disks = result.get("disks", [])
    cams = result.get("cameras", [])
    evaluate(db, d, cfg, code, s, disks, cams, features)
    if code not in ("online", "partial"):
        return
    signature = str(
        (
            d.options["scale"],
            s.get("scope"),
            s.get("workMode"),
            s["overwrite"],
            result["info"].get("serialNumber"),
            sorted((x["slot"], x["total"], x["property"], x["name"]) for x in disks),
        )
    )
    if s.get("used") is not None:
        prev = db.execute(
            select(Snapshot.at, Storage.used, Storage.signature)
            .join(Storage)
            .where(Snapshot.device_id == d.id, Snapshot.at >= at - 30 * 86400)
            .order_by(Snapshot.id)
        ).all()
        s.update(
            forecast([*prev, (at, s["used"], signature)], s["free"], s["overwrite"])
        )
    snap = Snapshot(
        device_id=d.id, result_id=attempt.id, info=result["info"], summary=s, at=at
    )
    db.add(snap)
    db.flush()
    db.add(
        Storage(
            snapshot_id=snap.id,
            signature=signature,
            **{k: s.get(k) for k in ("total", "used", "free", "pct", "overwrite")},
        )
    )
    for x in disks:
        disk = db.scalar(select(Disk).filter_by(device_id=d.id, slot=x["slot"]))
        if not disk:
            if x["health"] == "missing":
                continue
            disk = Disk(device_id=d.id, slot=x["slot"])
            db.add(disk)
            db.flush()
        db.add(DiskReading(disk_id=disk.id, snapshot_id=snap.id, data=x))
    for x in cams:
        camera = db.scalar(
            select(Camera).filter_by(device_id=d.id, channel=x["channel"])
        )
        if not camera:
            camera = Camera(device_id=d.id, channel=x["channel"])
            db.add(camera)
            db.flush()
        rec = {
            k: x.pop(k)
            for k in (
                "track",
                "recording",
                "loop",
                "oldest",
                "latest",
                "retention",
                "complete",
                "gaps",
            )
            if k in x
        }
        cr = CameraReading(camera_id=camera.id, snapshot_id=snap.id, data=x)
        db.add(cr)
        db.flush()
        db.add(Recording(camera_reading_id=cr.id, data=rec))


def state(db, d, cfg, private=False):
    data = fields(db, d)
    if not private:
        for k in ("notes", "description", "ca", "mapping"):
            data.pop(k, None)
    snap = latest(db, Snapshot, d.id)
    attempt = latest(db, Result, d.id)
    age = now() - snap.at if snap else None
    status = attempt.outcome if attempt else "unchecked"
    freshness = (
        "disabled"
        if not d.enabled
        else "unchecked"
        if not snap
        else "stale"
        if attempt.id != snap.result_id or age > cfg.stale * 3600
        else "partial"
        if status == "partial"
        else "current"
    )
    data.update(
        id=d.id,
        archived=bool(d.alias),
        limits=limits(d.options, cfg),
        status=status,
        age=age,
        freshness=freshness,
        attempt=attempt.at if attempt else None,
        duration=attempt.duration if attempt else None,
        features=attempt.features if attempt else {},
        at=snap.at if snap else None,
        info=snap.info if snap else {},
        summary=dict(snap.summary) if snap else {},
        disks=[],
        cameras=[],
    )
    if snap:
        data["disks"] = list(
            db.scalars(select(DiskReading.data).filter_by(snapshot_id=snap.id))
        )
        data["cameras"] = [
            dict(c, **r)
            for c, r in db.execute(
                select(CameraReading.data, Recording.data)
                .join(Recording)
                .where(CameraReading.snapshot_id == snap.id)
            )
        ]
        if not snap.summary.get("total"):
            old = db.scalar(
                select(Snapshot)
                .join(Storage)
                .where(Storage.total != None, Snapshot.device_id == d.id)
                .order_by(Snapshot.id.desc())
            )
            if old:
                data["previous"] = dict(old.summary, at=old.at)
    return data


def devices(db, cfg, private=False):
    return [
        state(db, d, cfg, private)
        for d in db.scalars(select(Device).filter_by(alias=0).order_by(Device.name))
    ]


def alarms(db):
    return [
        dict(
            id=a.id,
            device_id=d.id,
            name=d.name,
            key=a.key,
            severity=a.severity,
            at=a.at,
            seen=a.seen,
            ack=a.ack,
            resolved=a.resolved,
            archived=bool(d.alias),
        )
        for a, d in db.execute(
            select(Alert, Device).join(Device).order_by(Alert.id.desc())
        )
    ]


def history(db, start, end):
    return [
        dict(
            device_id=r.device_id,
            at=r.at,
            outcome=r.outcome,
            duration=r.duration,
            **(s.summary if s else {}),
        )
        for r, s in db.execute(
            select(Result, Snapshot)
            .outerjoin(Snapshot)
            .where(Result.at.between(start, end))
            .order_by(Result.id)
        )
    ]
