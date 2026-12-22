import base64
import io
import ipaddress as ip
import re
from typing import Literal
from zoneinfo import ZoneInfo

from cryptography import x509
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .db import HOME, Setting

PRIVATE = [ip.ip_network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=1024)


class Options(Strict):
    university: str = Field("University", min_length=1, max_length=100)
    department: str = Field("IT Department", min_length=1, max_length=100)
    logo: str = Field("", max_length=300000)
    language: Literal["en", "ar"] = "en"
    theme: Literal["light", "dark"] = "light"
    timezone: str = "Asia/Baghdad"
    units: Literal["GB", "GiB"] = "GB"
    warning: int = Field(75, ge=1, le=98)
    high: int = Field(90, ge=2, le=99)
    critical: int = Field(95, ge=3, le=100)
    minimum: int = Field(30, ge=1, le=3650)
    timeout: int = Field(6, ge=1, le=60)
    concurrency: int = Field(3, ge=1, le=10)
    stale: int = Field(24, ge=1, le=8760)
    folder: str = "reports"
    daily: bool = True
    report_time: str = Field("08:00", pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")
    history: int = Field(365, ge=7, le=3650)
    backup: bool = True
    copies: int = Field(7, ge=1, le=180)
    automatic: bool = False
    interval: int = Field(60, ge=15, le=10080)
    port: int = Field(8000, ge=1024, le=65535)
    ranges: str = ""

    def networks(self):
        return [
            ip.IPv4Network(r) for r in re.split(r"[,\s]+", self.ranges.strip()) if r
        ]

    def report_dir(self):
        return (HOME / self.folder).resolve()

    @model_validator(mode="after")
    def valid(self):
        try:
            ZoneInfo(self.timezone)
            if not self.warning < self.high < self.critical:
                raise ValueError()
            if not all(any(n.subnet_of(p) for p in PRIVATE) for n in self.networks()):
                raise ValueError()
            if (
                not re.fullmatch(r"[\w -]+(?:[\\/][\w -]+)*", self.folder)
                or not self.report_dir().is_relative_to(HOME)
                or self.folder.split("/")[0].lower() == "backups"
            ):
                raise ValueError()
            if self.logo:
                with Image.open(
                    io.BytesIO(base64.b64decode(self.logo, validate=True))
                ) as im:
                    if im.format != "PNG" or max(im.size) > 1200:
                        raise ValueError()
                    im.verify()
        except Exception:
            raise ValueError("settings")
        return self


def settings(db):
    return Options(**db.get(Setting, 1).data)


class DeviceForm(Strict):
    name: str = Field(min_length=1, max_length=90)
    ip: str
    protocol: Literal["http", "https"] = "https"
    port: int = Field(443, ge=1, le=65535)
    username: SecretStr | None = None
    password: SecretStr | None = None
    building: str = Field("", max_length=90)
    department: str = Field("", max_length=90)
    floor: str = ""
    location: str = ""
    description: str = ""
    notes: str = ""
    enabled: bool = True
    timeout: int | None = Field(None, ge=1, le=60)
    warning: int | None = Field(None, ge=1, le=98)
    high: int | None = Field(None, ge=2, le=99)
    critical: int | None = Field(None, ge=3, le=100)
    minimum: int | None = Field(None, ge=1, le=3650)
    overwrite: Literal["unknown", "on", "off"] = "unknown"
    scale: Literal["MB", "MiB"] = "MB"
    scope: Literal["auto", "physical", "virtual"] = "auto"
    mapping: str = ""
    ca: str = Field("", max_length=24000)

    @model_validator(mode="after")
    def valid(self):
        ip.IPv4Address(self.ip)
        if not self.name.strip() or (
            self.mapping
            and not re.fullmatch(
                r"[1-9]\d{0,5}=[1-9]\d{0,8}(,[1-9]\d{0,5}=[1-9]\d{0,8})*", self.mapping
            )
        ):
            raise ValueError()
        if self.mapping:
            pairs = [s.split("=") for s in self.mapping.split(",")]
            if any(len(set(col)) != len(pairs) for col in zip(*pairs)):
                raise ValueError()
        if self.ca:
            if "PRIVATE" in self.ca:
                raise ValueError()
            x509.load_pem_x509_certificates(self.ca.encode())
        return self


def allowed(address, cfg):
    a = ip.IPv4Address(address)
    return any(
        a in n
        and (n.prefixlen >= 31 or a not in [n.network_address, n.broadcast_address])
        for n in cfg.networks()
    )


def limits(data, cfg):
    return [data.get(x) or getattr(cfg, x) for x in ["warning", "high", "critical"]]
