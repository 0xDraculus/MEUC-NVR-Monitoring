"""Single-process Windows launcher and local database maintenance."""

import asyncio
import contextlib
import hashlib
import ipaddress
import msvcrt
import os
import sqlite3
import sys
import time
import webbrowser
from pathlib import Path

from sqlalchemy import select

from app.config import PRIVATE, settings
from app.db import DB, HOME, PROFILE, ROOT, SIM, Session, Setting, User, engine, migrate
from app.maintenance import backup

STOP = HOME / "stop.request"


@contextlib.contextmanager
def exclusive():
    with (HOME / "server.lock").open("a+b") as f:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise SystemExit(
                "NVR Watch is running. Use stop.bat and wait before trying again."
            )
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def verify():
    for line in (ROOT / "assets.sha256").read_text().splitlines():
        hash_, filename = line.split("  ")
        if (
            hashlib.sha256((ROOT / "static" / filename).read_bytes()).hexdigest()
            != hash_
        ):
            raise SystemExit("Missing or changed asset: " + filename)
    from app.security import seal, unseal

    assert unseal("install", seal("install", "check", "verify")) == ["check", "verify"]
    from app.main import app
    from app.reports import build

    if not app.routes or not callable(build):
        raise RuntimeError("Incomplete installation")
    migrate()
    with Session() as db:
        cfg = settings(db)
        if db.connection().exec_driver_sql("PRAGMA quick_check").scalar() != "ok":
            raise SystemExit("Database check failed")
        print("Assets, DPAPI and database verified. Work directory:", HOME)
        return cfg


def restore(source):
    if not source.is_file() or source.resolve() == DB.resolve():
        raise SystemExit("Choose a different, trusted NVR Watch .sqlite backup.")
    with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as src:
        if src.execute("PRAGMA application_id").fetchone()[0] != PROFILE:
            raise SystemExit(
                "Database mode mismatch. Production and simulation backups must stay separate."
            )
        if (
            src.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or src.execute("PRAGMA foreign_key_check").fetchone()
            or src.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            != "0001"
        ):
            raise SystemExit("Wrong or damaged backup")
        if not src.execute(
            'select count(*) from users where enabled and role="ADMIN"'
        ).fetchone()[0]:
            raise SystemExit("Backup has no enabled administrator")
        if (
            os.getenv("MEUC_CONFIRM_RESTORE") != "YES"
            and input("Replace this local database? Type RESTORE: ") != "RESTORE"
        ):
            raise SystemExit("Cancelled")
        engine.dispose()
        if DB.exists():
            print(
                "Safety backup:",
                backup(time.strftime("before-restore-%Y%m%d-%H%M%S.sqlite")),
            )
        with sqlite3.connect(DB) as dst:
            src.backup(dst)
            dst.execute("DELETE FROM sessions")
            dst.execute(
                "UPDATE application_settings SET data=json_set(data,'$.automatic',json('false'))"
            )
        dst.close()
    src.close()
    verify()
    print("Restored. Automatic monitoring disabled. Recheck credentials and ranges.")


def serve(cfg):
    import uvicorn

    from app.main import HOST, LAN, app

    port = cfg.port if not SIM else 8011
    ssl = {}
    if LAN:
        if SIM or not any(ipaddress.IPv4Address(HOST) in p for p in PRIVATE):
            raise SystemExit("Bind only to a single private IPv4 interface.")
        with Session() as db:
            if not db.scalar(select(User.id)):
                raise SystemExit("Finish first-run setup on loopback first.")
        ssl = {
            "ssl_certfile": os.environ["MEUC_CERT"],
            "ssl_keyfile": os.environ["MEUC_KEY"],
        }
    url = f"{'https' if LAN else 'http'}://{HOST}:{port}/"
    config = uvicorn.Config(
        app,
        host=HOST,
        port=port,
        workers=1,
        access_log=False,
        proxy_headers=False,
        server_header=False,
        **ssl,
    )
    server = uvicorn.Server(config)
    STOP.unlink(missing_ok=True)

    async def watch():
        opened = False
        while not server.should_exit:
            if STOP.exists():
                server.should_exit = True
                STOP.unlink(missing_ok=True)
                break
            if server.started and not opened:
                opened = True
                print("Dashboard:", url, flush=True)
                if not os.getenv("MEUC_NO_BROWSER"):
                    webbrowser.open(url)
            await asyncio.sleep(0.4)

    async def run():
        task = asyncio.create_task(watch())
        try:
            await server.serve()
        finally:
            task.cancel()

    asyncio.run(run())


def main():
    cmd = sys.argv[1]
    if cmd == "stop":
        try:
            with exclusive():
                print("Already stopped.")
        except SystemExit:
            STOP.touch()
            print("Stop requested. Wait for shutdown before restoring.")
        return
    if cmd == "backup":
        print("Backup:", backup())
        return
    with exclusive():
        if cmd == "restore":
            name = (
                sys.argv[2]
                if len(sys.argv) > 2
                else input("Full path of trusted NVR Watch backup: ").strip().strip('"')
            )
            restore(Path(name))
            return
        cfg = verify()
        if cmd == "port":
            port = int(
                sys.argv[2]
                if len(sys.argv) > 2
                else input("New TCP port (1024 to 65535): ")
            )
            if not 1024 <= port <= 65535:
                raise SystemExit("Invalid port")
            with Session.begin() as db:
                db.get(Setting, 1).data = cfg.model_dump() | dict(port=port)
            print("Saved port", port)
        if cmd == "start":
            try:
                serve(cfg)
            except SystemExit as e:
                if e.code:
                    print(
                        "If this port is busy, run set-port.bat to choose another port."
                    )
                raise


if __name__ == "__main__":
    main()
