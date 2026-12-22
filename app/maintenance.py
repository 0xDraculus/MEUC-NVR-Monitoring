import asyncio
import datetime as dt
import sqlite3
import time
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import delete, select

from . import jobs
from .alerts import update
from .config import settings
from .db import (
    DB,
    HOME,
    Alert,
    Device,
    Job,
    Login,
    Report,
    Result,
    Session,
    Snapshot,
    Storage,
    User,
    log,
    now,
)
from .repository import latest


def backup(name=None):
    folder = HOME / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / (name or time.strftime("manual-%Y%m%d-%H%M%S.sqlite"))
    with (
        sqlite3.connect(DB) as src,
        sqlite3.connect(target.with_suffix(".part")) as out,
    ):
        src.backup(out)
        if out.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("backup failed")
    src.close()
    out.close()
    target.with_suffix(".part").replace(target)
    return target


def maintain():
    with Session.begin() as db:
        cfg = settings(db)
        if not db.scalar(select(User.id)):
            return
        local = dt.datetime.now(ZoneInfo(cfg.timezone))
        today = local.strftime("%Y-%m-%d")
        db.execute(delete(Login).where(Login.expires < now()))
        for d in db.scalars(select(Device).filter_by(enabled=True, alias=0)):
            snap = latest(db, Snapshot, d.id)
            if snap and now() - snap.at > cfg.stale * 3600:
                update(db, d.id, {"stale": "info"})
        cutoff = now() - cfg.history * 86400
        # Keep the newest success and attempt even after expiration.
        keep = set()
        for d in db.scalars(select(Device)):
            s = latest(db, Snapshot, d.id)
            r = latest(db, Result, d.id)
            if r:
                keep.add(r.id)
            if s:
                keep.add(s.result_id)
            valid = db.scalar(
                select(Snapshot.result_id)
                .join(Storage)
                .where(Snapshot.device_id == d.id, Storage.total != None)
                .order_by(Snapshot.id.desc())
                .limit(1)
            )
            if valid:
                keep.add(valid)
        db.execute(delete(Result).where(Result.at < cutoff, ~Result.id.in_(keep)))
        db.execute(
            delete(Job).where(Job.at < cutoff, ~Job.id.in_(select(Result.job_id)))
        )
        db.execute(delete(Alert).where(Alert.resolved < cutoff))
    if cfg.backup:
        folder = HOME / "backups"
        name = "auto-" + today + ".sqlite"
        if not (folder / name).exists():
            backup(name)
            for old in sorted(folder.glob("auto-????-??-??.sqlite"))[: -cfg.copies]:
                old.unlink()
    if cfg.daily and local.strftime("%H:%M") >= cfg.report_time:
        for fmt in ["pdf", "xlsx"]:
            with Session.begin() as db:
                key = today + "-" + fmt
                if db.scalar(select(Report).filter_by(daily=key)):
                    continue
                from .reports import build

                folder = cfg.report_dir()
                folder.mkdir(parents=True, exist_ok=True)
                path = folder / f"NVR-Watch-{today}.{fmt}"
                data = build(db, "daily", fmt, cfg.language)
                path.with_suffix(".part").write_bytes(data)
                path.with_suffix(".part").replace(path)
                db.add(
                    Report(
                        kind="daily",
                        format=fmt,
                        language=cfg.language,
                        daily=key,
                        location=str(path),
                    )
                )
                log(db, "system", "daily", fmt)


last = 0


async def tick(start=False):
    global last
    if not start:
        with Session() as db:
            cfg = settings(db)
        if cfg.automatic and now() - last >= cfg.interval * 60:
            try:
                jobs.launch(None, "scheduler")
                last = now()
            except HTTPException:
                pass
    else:
        last = now()
    try:
        await asyncio.to_thread(maintain)
    except Exception:
        with Session.begin() as db:
            log(db, "system", "maintenance_failed")
