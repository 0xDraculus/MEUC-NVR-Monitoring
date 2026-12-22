import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import Field, SecretStr
from sqlalchemy import delete, select

from . import jobs
from . import repository as repo
from .config import DeviceForm, Options, Strict, limits, settings
from .db import (
    ROOT,
    SIM,
    Alert,
    Audit,
    Credential,
    Device,
    Login,
    Report,
    Setting,
    User,
    log,
    migrate,
    now,
)
from .security import (
    admin,
    attempts,
    check_limit,
    database,
    digest,
    hasher,
    signed,
    verify,
)

HOST = os.getenv("MEUC_HOST", "127.0.0.1")
LAN = HOST != "127.0.0.1"
templates = Jinja2Templates(directory=ROOT / "templates")


@asynccontextmanager
async def lifecycle(app):
    from .maintenance import tick

    migrate()
    jobs.recover()
    scheduler = AsyncIOScheduler()
    scheduler.add_job(tick, "interval", seconds=60, coalesce=True, max_instances=1)
    scheduler.start()
    await tick(start=True)
    yield
    scheduler.shutdown(wait=False)
    jobs.cancel()
    if jobs.active:
        await jobs.active


app = FastAPI(lifespan=lifecycle, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "invalid",
            "fields": [str(e["loc"][-1]) for e in exc.errors() if e["loc"]],
        },
        422,
    )


@app.exception_handler(Exception)
async def problem(request, exc):
    return JSONResponse({"detail": "internal"}, 500)


@app.middleware("http")
async def protect(req: Request, call_next):
    host = req.headers.get("host", "")
    if host.partition(":")[0] != HOST or LAN and req.url.scheme != "https":
        return Response(status_code=403)
    if req.method != "GET":
        if (
            req.headers.get("x-meuc") != "1"
            or req.headers.get("origin", f"{req.url.scheme}://{host}")
            != f"{req.url.scheme}://{host}"
        ):
            return Response(status_code=403)
        if not req.headers.get("content-type", "").startswith("application/json"):
            return Response(status_code=415)
        if int(req.headers.get("content-length") or 0) > 512000:
            return Response(status_code=413)
    res = await call_next(req)
    res.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'",
        }
    )
    return res


@app.get("/")
def page(req: Request, db=Depends(database)):
    cfg = settings(db)
    return templates.TemplateResponse(
        request=req,
        name="index.html",
        context=dict(
            session=bool(req.cookies.get("meuc")),
            setup=not db.scalar(select(User.id)),
            language=cfg.language,
            theme=cfg.theme,
            sim=SIM,
            university=cfg.university,
        ),
    )


class Account(Strict):
    name: str = Field(min_length=2, max_length=64, pattern=r"^[\w.@-]+$")
    password: SecretStr


class Manage(Account):
    role: Literal["ADMIN", "VIEWER"]
    enabled: bool = True


def new_hash(p):
    if len(p.strip()) < 12 or len(p) > 256:
        raise HTTPException(422, "weak")
    return hasher.hash(p)


@app.post("/api/auth/{mode}")
async def login(
    mode: Literal["setup", "login"],
    body: Account,
    req: Request,
    response: Response,
    db=Depends(database),
):
    ip = req.client.host
    check_limit(ip)
    name = body.name.casefold()
    p = body.password.get_secret_value()
    if mode == "setup":
        if LAN or db.scalar(select(User.id)):
            raise HTTPException(409, "configured")
        user = User(name=name, password=new_hash(p), role="ADMIN")
        db.add(user)
        db.flush()
    else:
        user = db.scalar(select(User).filter_by(name=name))
        if not verify(user, p):
            log(db, "-", "login_failed")
            db.commit()
            raise HTTPException(401, "incorrect")
    attempts[ip].clear()
    token = secrets.token_urlsafe(48)
    db.add(
        Login(
            digest=digest(token),
            user_id=user.id,
            csrf=secrets.token_urlsafe(),
            expires=now() + 8 * 3600,
        )
    )
    log(db, name, mode)
    db.commit()
    response.set_cookie(
        "meuc", token, httponly=True, samesite="strict", secure=LAN, max_age=8 * 3600
    )
    return {"ok": True}


@app.post("/api/logout")
async def logout(req: Request, res: Response, u=Depends(signed), db=Depends(database)):
    db.delete(req.state.login)
    log(db, u.name, "logout")
    db.commit()
    res.delete_cookie("meuc")


@app.get("/api/state")
def overview(req: Request, u=Depends(signed), db=Depends(database)):
    cfg = settings(db)
    priv = u.role == "ADMIN"
    options = cfg.model_dump()
    if not priv:
        options = {
            k: options[k]
            for k in (
                "language",
                "theme",
                "timezone",
                "units",
                "minimum",
                "stale",
                "automatic",
                "university",
                "department",
            )
        }
    return dict(
        user=u.name,
        admin=priv,
        csrf=req.state.login.csrf,
        now=now(),
        settings=options,
        devices=repo.devices(db, cfg, priv),
        alerts=repo.alarms(db),
        job=jobs.progress(db),
        archived=[
            dict(id=d.id, name=d.name)
            for d in db.scalars(select(Device).where(Device.alias != 0))
        ],
    )


@app.post("/api/settings")
async def configure(body: Options, u=Depends(admin), db=Depends(database)):
    jobs.busy()
    for d in db.scalars(select(Device).filter_by(alias=0)):
        a, b, c = limits(d.options, body)
        if not a < b < c:
            raise HTTPException(422, "limits")
    db.get(Setting, 1).data = body.model_dump()
    log(db, u.name, "settings")
    db.commit()


@app.get("/api/users")
def users(u=Depends(admin), db=Depends(database)):
    return [
        dict(id=x.id, name=x.name, role=x.role, enabled=x.enabled)
        for x in db.scalars(select(User))
    ]


@app.post("/api/users")
async def manage(body: Manage, id: int = 0, u=Depends(admin), db=Depends(database)):
    name = body.name.casefold()
    if db.scalar(select(User).where(User.name == name, User.id != id)):
        raise HTTPException(409, "duplicate")
    if id == u.id and (not body.enabled or body.role != "ADMIN"):
        raise HTTPException(409, "self")
    x = db.get(User, id) if id else User()
    if not x:
        raise HTTPException(404, "missing")
    x.name = name
    x.role = body.role
    x.enabled = body.enabled
    if not id or body.password.get_secret_value():
        x.password = new_hash(body.password.get_secret_value())
    if id:
        db.execute(delete(Login).filter_by(user_id=id))
    db.add(x)
    log(db, u.name, "user", name)
    db.commit()


@app.get("/api/logs")
def audit(u=Depends(admin), db=Depends(database)):
    return [
        dict(at=x.at, actor=x.actor, action=x.action, target=x.target)
        for x in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(1000))
    ]


@app.post("/api/device")
async def save(body: DeviceForm, id: int = 0, u=Depends(admin), db=Depends(database)):
    jobs.busy()
    d = repo.save(db, body, settings(db), repo.get_device(db, id) if id else None)
    log(db, u.name, "edit" if id else "add", d.id)
    db.commit()
    return {"id": d.id}


@app.post("/api/remove/{id}")
async def remove(id: int, purge: bool = False, u=Depends(admin), db=Depends(database)):
    jobs.busy()
    d = repo.get_device(db, id)
    if purge:
        db.delete(d)
    else:
        d.alias = d.id
        d.enabled = False
        db.delete(db.get(Credential, id))
    log(db, u.name, "purge" if purge else "archive", id)
    db.commit()


@app.post("/api/test")
async def test(
    body: DeviceForm | None = None, id: int = 0, u=Depends(admin), db=Depends(database)
):
    jobs.busy()
    cfg = settings(db)
    d = repo.get_device(db, id) if id else None
    if not body and not d:
        raise HTTPException(422, "invalid")
    form = body or DeviceForm(**repo.fields(db, d))
    repo.validate(form, cfg)
    auth = repo.credentials(db, form, d)
    log(db, u.name, "test", id)
    db.commit()
    jobs.testing = True
    try:
        return await jobs.probe(form, cfg, auth, True)
    finally:
        jobs.testing = False


@app.post("/api/refresh")
async def refresh(ids: list[int] | None = None, u=Depends(admin)):
    return jobs.launch(ids, u.name)


@app.get("/api/job")
def progress(u=Depends(signed), db=Depends(database)):
    return jobs.progress(db)


@app.post("/api/cancel")
async def cancel(u=Depends(admin), db=Depends(database)):
    jobs.cancel()
    log(db, u.name, "cancel")
    db.commit()


@app.get("/api/history")
def measurements(
    start: int = 0, end: int = 4102444800, u=Depends(signed), db=Depends(database)
):
    return repo.history(db, start, end)


@app.post("/api/ack/{id}")
async def ack(id: int, u=Depends(admin), db=Depends(database)):
    row = db.get(Alert, id)
    if not row:
        raise HTTPException(404, "missing")
    row.ack = now()
    log(db, u.name, "ack", id)
    db.commit()


@app.get("/api/diagnostics/{id}")
def diagnostics(id: int, u=Depends(admin), db=Depends(database)):
    x = repo.state(db, repo.get_device(db, id), settings(db))
    return JSONResponse(
        {
            k: x[k]
            for k in (
                "status",
                "attempt",
                "duration",
                "features",
                "freshness",
                "at",
                "id",
            )
        }
        | {
            "model": x["info"].get("model"),
            "firmware": x["info"].get("firmwareVersion"),
            "simulation": SIM,
        },
        headers={"Content-Disposition": "attachment; filename=diagnostics.json"},
    )


@app.get("/api/reports")
def reports(u=Depends(signed), db=Depends(database)):
    return [
        dict(at=r.at, language=r.language, format=r.format, id=r.id)
        for r in db.scalars(
            select(Report)
            .where(Report.daily != None)
            .order_by(Report.id.desc())
            .limit(90)
        )
    ]


@app.get("/api/daily/{id}")
def daily(id: int, u=Depends(signed), db=Depends(database)):
    from fastapi.responses import FileResponse

    r = db.get(Report, id)
    if not r or not r.daily or not Path(r.location).is_file():
        raise HTTPException(404, "missing")
    return FileResponse(r.location, filename=Path(r.location).name)


@app.get("/api/export/{kind}/{fmt}")
def export(
    kind: str,
    fmt: Literal["pdf", "xlsx"],
    lang: Literal["ar", "en"] = "en",
    id: int = 0,
    start: int = 0,
    end: int = 4102444800,
    u=Depends(signed),
    db=Depends(database),
):
    from .reports import KINDS, build

    if kind not in KINDS or kind == "individual" and not id:
        raise HTTPException(422, "invalid")
    if id:
        repo.get_device(db, id)
    data = build(db, kind, fmt, lang, id, start, end)
    db.add(Report(kind=kind, language=lang, format=fmt))
    log(db, u.name, "export", kind)
    db.commit()
    return Response(
        data,
        media_type="application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=NVR-Watch-{kind}-{lang}.{fmt}"},
    )
