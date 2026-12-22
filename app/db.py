import os
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Float,
    LargeBinary,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy import Column as C
from sqlalchemy import ForeignKey as FK
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
SIM = os.getenv("MEUC_SIMULATOR") == "1"
HOME = Path(os.getenv("MEUC_HOME", ROOT / "data")).resolve() / (
    "simulation" if SIM else "production"
)
HOME.mkdir(parents=True, exist_ok=True)
DB = HOME / "monitor.sqlite"
PROFILE = 0x4D455553 if SIM else 0x4D455550
engine = create_engine(
    "sqlite:///" + DB.as_posix(),
    connect_args={"check_same_thread": False, "timeout": 15},
    hide_parameters=True,
)


@event.listens_for(engine, "connect")
def connect(db, _):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=15000")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def now():
    return int(time.time())


def pk():
    return C(I, primary_key=True)


def link(target="devices.id"):
    return C(I, FK(target, ondelete="CASCADE"), index=True, nullable=False)


def stamp():
    return C(I, default=now, index=True, nullable=False)


def label():
    return C(S, unique=True, nullable=False)


class Role(Base):
    __tablename__ = "roles"
    name = C(S, primary_key=True)


class User(Base):
    __tablename__ = "users"
    id = pk()
    name = label()
    role = C(FK("roles.name"), nullable=False)
    password = C(S, nullable=False)
    enabled = C(Boolean, default=True)


class Login(Base):
    __tablename__ = "sessions"
    digest = C(S, primary_key=True)
    user_id = link("users.id")
    expires = C(I)
    csrf = C(S)


class Setting(Base):
    __tablename__ = "application_settings"
    id = pk()
    data = C(JSON, nullable=False)


class Building(Base):
    __tablename__ = "buildings"
    id = pk()
    name = label()


class Department(Base):
    __tablename__ = "departments"
    id = pk()
    name = label()


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("ip", "port", "alias"),
        {"sqlite_autoincrement": True},
    )
    id = pk()
    name = C(S)
    ip = C(S)
    protocol = C(S)
    port = C(I)
    enabled = C(Boolean)
    alias = C(I, default=0)
    building_id = C(FK("buildings.id"))
    department_id = C(FK("departments.id"))
    options = C(JSON)


class Credential(Base):
    __tablename__ = "device_credentials"
    device_id = C(FK("devices.id", ondelete="CASCADE"), primary_key=True)
    secret = C(LargeBinary, nullable=False)


class Capability(Base):
    __tablename__ = "device_capabilities"
    device_id = C(FK("devices.id", ondelete="CASCADE"), primary_key=True)
    at = stamp()
    features = C(JSON)


class Job(Base):
    __tablename__ = "refresh_jobs"
    id = pk()
    at = stamp()
    state = C(S)
    total = C(I)
    finished = C(I)
    source = C(S)


class Result(Base):
    __tablename__ = "refresh_results"
    id = pk()
    job_id = link("refresh_jobs.id")
    device_id = link()
    at = stamp()
    duration = C(Float)
    outcome = C(S)
    features = C(JSON)


class Snapshot(Base):
    __tablename__ = "device_snapshots"
    id = pk()
    device_id = link()
    result_id = link("refresh_results.id")
    at = stamp()
    info = C(JSON)
    summary = C(JSON)


class Storage(Base):
    __tablename__ = "storage_history"
    snapshot_id = C(FK("device_snapshots.id", ondelete="CASCADE"), primary_key=True)
    total = C(BigInteger)
    free = C(BigInteger)
    used = C(BigInteger)
    pct = C(Float)
    signature = C(S)
    overwrite = C(S)


class Disk(Base):
    __tablename__ = "hard_disks"
    __table_args__ = (UniqueConstraint("device_id", "slot"),)
    id = pk()
    device_id = link()
    slot = C(S)


class DiskReading(Base):
    __tablename__ = "hard_disk_snapshots"
    id = pk()
    disk_id = link("hard_disks.id")
    snapshot_id = link("device_snapshots.id")
    data = C(JSON)


class Camera(Base):
    __tablename__ = "cameras"
    __table_args__ = (UniqueConstraint("device_id", "channel"),)
    id = pk()
    device_id = link()
    channel = C(S)


class CameraReading(Base):
    __tablename__ = "camera_snapshots"
    id = pk()
    camera_id = link("cameras.id")
    snapshot_id = link("device_snapshots.id")
    data = C(JSON)


class Recording(Base):
    __tablename__ = "recording_snapshots"
    id = pk()
    camera_reading_id = link("camera_snapshots.id")
    data = C(JSON)


class Alert(Base):
    __tablename__ = "alerts"
    id = pk()
    device_id = link()
    key = C(S, index=True)
    severity = C(S)
    at = stamp()
    seen = C(I)
    ack = C(I)
    resolved = C(I, index=True)


class Report(Base):
    __tablename__ = "reports"
    id = pk()
    at = stamp()
    kind = C(S)
    daily = C(S, unique=True)
    format = C(S)
    language = C(S)
    location = C(S)


class Audit(Base):
    __tablename__ = "audit_logs"
    id = pk()
    at = stamp()
    actor = C(S)
    action = C(S)
    target = C(S)


def log(db, actor, action, target=""):
    db.add(Audit(actor=actor, action=action, target=str(target)))


def migrate():
    with engine.begin() as conn:
        current = conn.exec_driver_sql("PRAGMA application_id").scalar()
        if current not in (0, PROFILE):
            raise RuntimeError(
                "Database belongs to another application or simulation mode"
            )
        if current == 0:
            conn.exec_driver_sql(f"PRAGMA application_id={PROFILE}")
    config = Config()
    config.set_main_option(
        "script_location", str(ROOT / "migrations").replace("%", "%%")
    )
    command.upgrade(config, "head")
    with Session.begin() as db:
        if not db.get(Role, "ADMIN"):
            db.add_all([Role(name="ADMIN"), Role(name="VIEWER")])
        if not db.get(Setting, 1):
            db.add(Setting(id=1, data={}))
