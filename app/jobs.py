import asyncio
import time

from fastapi import HTTPException
from sqlalchemy import select, update

from .config import DeviceForm, settings
from .db import SIM, Device, Job, Result, Session, log, now
from .hik.probe import inspect_device
from .hik.transport import Issue
from .repository import credentials, fields, persist

active = None
workers = set()
testing = False


def busy():
    if testing or active and not active.done():
        raise HTTPException(409, "busy")


def recover():
    with Session.begin() as db:
        db.execute(
            update(Job)
            .where(Job.state == "running")
            .values(state="interrupted", finished=now())
        )


async def probe(form, cfg, auth, test=False):
    transport = None
    if SIM:
        from dev.simulator import transport_for

        transport = transport_for(form.ip)
    try:
        async with asyncio.timeout(240):
            return await inspect_device(form, cfg, auth, test, transport)
    except Issue as exc:
        return dict(outcome=str(exc), features={})
    except TimeoutError:
        return dict(outcome="timeout", features={})
    except Exception:
        return dict(outcome="protocol_error", features={})


async def one(id, job, sem, cfg):
    started = None
    try:
        async with sem:
            started = time.monotonic()
            with Session() as db:
                d = db.get(Device, id)
                form = DeviceForm(**fields(db, d))
                auth = credentials(db, form, d)
            result = await probe(form, cfg, auth)
    except asyncio.CancelledError:
        result = {"outcome": "cancelled"}
    except HTTPException as exc:
        result = {"outcome": exc.detail}
    except Exception:
        result = {"outcome": "internal"}
    with Session.begin() as db:
        persist(
            db,
            db.get(Device, id),
            job,
            time.monotonic() - started if started else 0,
            result,
            cfg,
        )


async def run(ids, job, cfg):
    sem = asyncio.Semaphore(cfg.concurrency)
    workers.update(asyncio.create_task(one(id, job, sem, cfg)) for id in ids)
    results = await asyncio.gather(*workers, return_exceptions=True)
    workers.clear()
    with Session.begin() as db:
        row = db.get(Job, job)
        cancelled = db.scalar(select(Result).filter_by(job_id=job, outcome="cancelled"))
        row.state = (
            "interrupted"
            if any(isinstance(x, BaseException) for x in results)
            else "cancelled"
            if cancelled
            else "completed"
        )
        row.finished = now()


def launch(ids, actor):
    global active
    busy()
    with Session.begin() as db:
        cfg = settings(db)
        query = select(Device.id).filter_by(enabled=True, alias=0)
        if ids is not None:
            query = query.where(Device.id.in_(ids))
        targets = list(db.scalars(query))
        if not targets:
            raise HTTPException(422, "no_enabled")
        job = Job(total=len(targets), source=actor, state="running")
        db.add(job)
        db.flush()
        log(db, actor, "refresh", job.id)
    active = asyncio.create_task(run(targets, job.id, cfg))
    return dict(id=job.id)


def cancel():
    for w in workers:
        w.cancel()


def progress(db):
    job = db.scalar(select(Job).order_by(Job.id.desc()).limit(1))
    if not job:
        return {}
    items = [
        dict(name=name, outcome=r.outcome, duration=r.duration, at=r.at)
        for r, name in db.execute(
            select(Result, Device.name)
            .join(Device)
            .where(Result.job_id == job.id)
            .order_by(Result.id)
        )
    ]
    return dict(
        id=job.id,
        at=job.at,
        total=job.total,
        state=job.state,
        items=items,
        finished=job.finished,
    )
