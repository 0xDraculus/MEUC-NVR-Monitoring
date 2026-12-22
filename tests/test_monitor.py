import asyncio
import io
import sqlite3
import time

import httpx
import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app import jobs
from app.config import DeviceForm, Options, allowed
from app.db import DB, Credential, Report, Session
from app.hik.probe import inspect_device
from app.hik.record import period, segments
from app.hik.storage import amount, forecast, inventory, summarize, usage
from app.hik.transport import NS, PATHS, Issue, decode
from app.maintenance import backup, maintain
from app.security import unseal
from dev.simulator import transport_for


def form(n=1, **kw):
    return dict(
        name="Campus " + str(n),
        ip="10.0.0." + str(n),
        username="monitor",
        password="never_store_me_111",
        **kw,
    )


def add(c, n=1, **kw):
    r = c.post("/api/device", json=form(n, **kw))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def wait(c):
    for i in range(200):
        j = c.get("/api/job").json()
        if j["state"] != "running":
            return j
        time.sleep(0.04)
    pytest.fail("job did not complete")


def refresh(c, ids=None):
    assert (
        c.post(
            "/api/refresh",
            content="null" if ids == None else None,
            json=ids,
            headers={"Content-Type": "application/json"},
        ).status_code
        == 200
    )
    return wait(c)


def state(c):
    return c.get("/api/state").json()


def test_usage():
    assert usage(100, 12)["pct"] == 88 and usage(100, 12)["free_pct"] == 12
    assert usage(9, 0)["pct"] == 100


@pytest.mark.parametrize("total,free", [(None, 0), (0, 0), (2, 3), (2, None), (2, -1)])
def test_incomplete(total, free):
    assert usage(total, free)["used"] is None


@pytest.mark.parametrize(
    "s,unit,expected",
    [
        ("1", "MB", 1000000),
        ("1", "MiB", 1048576),
        ("0.25", "MB", 250000),
        ("-2", "MB", None),
        ("NaN", "MB", None),
        ("invalid", "MB", None),
    ],
)
def test_units(s, unit, expected):
    assert amount(s, unit) == expected


def disk(kind="SATA", access="RW", status="ok"):
    return inventory(
        decode(
            f'<hddList xmlns="{NS}"><hdd><id>1</id><hddType>{kind}</hddType><property>{access}</property><capacity>100</capacity><freeSpace>25</freeSpace><status>{status}</status></hdd></hddList>'.encode(),
            "hddList",
        ),
        "MB",
    )[0]


def test_multiple_disks():
    assert summarize([disk(), disk()])["used"] == 150000000


def test_raid():
    s = summarize([disk(), disk(), disk("Virtual Disk")])
    assert s["physical"] == 200000000 and s["total"] == 100000000 and s["count"] == 2


def test_bad_disks():
    assert summarize([disk(access="RO")])["total"] is None
    assert summarize([disk(status="unformatted")])["free"] is None
    assert summarize([disk(kind="unknown")])["used"] is None


@pytest.mark.parametrize(
    "xml",
    [
        b"<broken",
        b'<storage xmlns="foo"/>',
        b'<!DOCTYPE s [<!ENTITY bad "X">]><storage>&bad;</storage>',
        b"{bad",
    ],
)
def test_malformed(xml):
    with pytest.raises(Issue):
        decode(xml, "storage")


def test_json():
    assert (
        decode(b'{"DeviceInfo":{"model":"NVR"}}', "DeviceInfo").findtext("model")
        == "NVR"
    )


def test_networks():
    for ip in ["127.0.0.1", "169.254.169.254", "8.8.8.8", "192.168.1.2", "10.0.0.255"]:
        assert not allowed(ip, Options(ranges="10.0.0.0/24"))
    with pytest.raises(ValueError):
        Options(ranges="0.0.0.0/0")
    with pytest.raises(ValueError):
        DeviceForm(**{**form(), "ip": "localhost"})
    with pytest.raises(ValueError):
        Options(folder="../outside")


def test_forecast():
    p = [(0, 1, "a"), (86400, 6, "a"), (172800, 11, "a")]
    assert forecast(p, 20, "off")["remaining"] == 4
    for x in [p[:2], p + [(173000, 1, "a")], p + [(180000, 12, "b")]]:
        assert forecast(x, 20, "off")["remaining"] is None
    for mode in ["on", "unknown"]:
        assert forecast(p, 20, mode)["remaining"] is None


def test_retention():
    r = period([(0, 20), (30, 86400)], True, 86400)
    assert r["retention"] == 1 and r["gaps"] == 1
    assert period([(0, 20)], False, 86400)["retention"] == None
    with pytest.raises(Issue):
        segments(
            decode(
                b"<CMSearchResult><responseStatusStrg>OK</responseStatusStrg><matchList><matchElement><trackID>1</trackID></matchElement></matchList></CMSearchResult>",
                "CMSearchResult",
            ),
            "1",
        )


@pytest.mark.parametrize(
    "n,code",
    [
        (1, "online"),
        (2, "offline"),
        (3, "timeout"),
        (4, "auth"),
        (5, "partial"),
        (6, "partial"),
    ],
)
def test_probe(n, code):
    f = DeviceForm(**form(n))
    result = asyncio.run(
        inspect_device(
            f,
            Options(ranges="10.0.0.0/24"),
            ("user", "pwd"),
            transport=transport_for(f.ip),
        )
    )
    assert result["outcome"] == code
    if n == 1:
        assert result["summary"]["total"] == 12 * 10**12 and len(result["cameras"]) == 4
    if n == 5:
        assert result["features"]["storage"] == "denied"
    if n == 6:
        assert (
            result["features"]["storage"] == "bad_xml"
            and result["features"]["disks"] == "unsupported"
        )


def test_digest_allowlist():
    seen = []

    async def transport(req):
        seen.append(req)
        if len(seen) == 1:
            return httpx.Response(
                401,
                headers={
                    "www-authenticate": 'Digest realm="d", nonce="demo", qop="auth"'
                },
            )
        return httpx.Response(302, headers={"Location": "https://example.invalid/"})

    f = DeviceForm(**form())
    r = asyncio.run(
        inspect_device(
            f,
            Options(ranges="10.0.0.0/24"),
            ("user", "pwd"),
            transport=httpx.MockTransport(transport),
        )
    )
    assert r["outcome"] == "redirect" and len(seen) == 2
    assert (
        seen[1].headers["Authorization"].startswith("Digest ")
        and seen[1].method == "GET"
    )
    assert all("format" not in p.lower() for p, _ in PATHS.values())


def test_credential_encryption(admin):
    i = add(admin)
    with Session() as db:
        c = db.get(Credential, i)
        assert b"never_store" not in c.secret
        assert unseal("https://10.0.0.1:443", c.secret)[0] == "monitor"
    assert "never_store" not in admin.get("/api/state").text
    assert admin.post("/api/device", json=form()).status_code == 409
    assert (
        admin.post(
            "/api/device?id=" + str(i), json={**form(2), "password": "", "username": ""}
        ).status_code
        == 422
    )


def test_no_automatic_access(admin, monkeypatch):
    assert state(admin)["devices"] == []

    async def fail(*a, **k):
        raise AssertionError("automatic network")

    monkeypatch.setattr(jobs, "probe", fail)
    add(admin)
    for path in [
        "/",
        "/api/state",
        "/api/job",
        "/api/history",
        "/api/export/complete/xlsx",
        "/api/export/complete/pdf",
    ]:
        assert admin.get(path).status_code == 200
    maintain()
    assert state(admin)["job"] == {} and state(admin)["devices"][0]["attempt"] == None


def test_manual_refresh_and_archive(admin):
    i = add(admin)
    add(admin, 2, enabled=False)
    assert (
        admin.post(
            "/api/test?id=" + str(i),
            content="null",
            headers={"Content-Type": "application/json"},
        ).json()["outcome"]
        == "online"
    )
    assert state(admin)["job"] == {}
    j = refresh(admin)
    assert (
        j["total"] == 1
        and j["state"] == "completed"
        and j["items"][0]["outcome"] == "online"
    )
    assert state(admin)["devices"][0]["summary"]["camera_count"] == 4
    assert len(admin.get("/api/history").json()) == 1
    admin.post("/api/remove/" + str(i), json={})
    assert len(state(admin)["archived"]) == 1
    with Session() as db:
        assert not db.get(Credential, i)


def test_concurrency_cancel(admin):
    first = add(admin, 7)
    second = add(admin)
    assert admin.post("/api/refresh", json=[first, second]).status_code == 200
    assert admin.post("/api/refresh", json=[first]).status_code == 409
    time.sleep(0.12)
    admin.post("/api/cancel", json={})
    assert wait(admin)["state"] == "cancelled"


def test_recovery(admin, monkeypatch):
    i = add(admin, 9, overwrite="off")
    refresh(admin)
    refresh(admin)
    assert len([x for x in state(admin)["alerts"] if x["key"] == "full"]) == 1

    async def offline(*a):
        return {"outcome": "offline"}

    monkeypatch.setattr(jobs, "probe", offline)
    refresh(admin)
    d = state(admin)["devices"][0]
    assert d["freshness"] == "stale" and d["summary"]["free"] > 0
    assert not any(x["resolved"] for x in state(admin)["alerts"])
    monkeypatch.undo()
    admin.post("/api/device?id=" + str(i), json=form(9, overwrite="on"))
    refresh(admin)
    assert all(
        x["resolved"] for x in state(admin)["alerts"] if x["key"] in ("full", "offline")
    )


def test_disk_alerts(admin):
    add(admin, 8)
    refresh(admin)
    assert {"failure:2", "camera:3", "silent:3"}.issubset(
        set(x["key"] for x in state(admin)["alerts"])
    )


def test_roles(admin):
    u = dict(name="reader", password="reader-test-123")
    assert admin.post("/api/users", json={**u, "role": "VIEWER"}).is_success
    admin.post("/api/auth/login", json=u)
    admin.headers["X-CSRF"] = state(admin)["csrf"]
    assert not state(admin)["admin"]
    assert admin.post("/api/device", json=form()).status_code == 403
    assert admin.get("/api/logs").status_code == 403
    assert admin.get("/api/export/complete/xlsx").is_success


def test_csrf(admin):
    assert (
        admin.post("/api/device", json=form(), headers={"X-CSRF": "wrong"}).status_code
        == 403
    )
    assert (
        admin.post(
            "/api/device", json=form(), headers={"Origin": "https://example.invalid"}
        ).status_code
        == 403
    )
    assert admin.get("/api/state", headers={"Host": "untrusted"}).status_code == 403


def test_rate_limit(client):
    for i in range(6):
        assert (
            client.post(
                "/api/auth/login", json=dict(name="test", password="wrong")
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/auth/login", json=dict(name="test", password="wrong")
        ).status_code
        == 429
    )


def test_arabic(admin):
    assert admin.post("/api/settings", json=dict(language="ar")).is_success
    assert 'dir="rtl"' in admin.get("/").text
    assert "مراقبة التخزين" in admin.get("/static/words.js").text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_reports(admin, lang):
    i = add(admin)
    admin.post("/api/device?id=" + str(i), json={**form(), "name": "=1+1 كلية العلوم"})
    refresh(admin)
    r = admin.get("/api/export/complete/pdf?lang=" + lang)
    assert r.content[:4] == b"%PDF" and b"/FontFile2" in r.content
    book = load_workbook(
        io.BytesIO(admin.get("/api/export/capacity/xlsx?lang=" + lang).content)
    )
    assert (
        book.worksheets[1]["A6"].data_type == "s"
        and book.worksheets[1]["C6"].data_type == "n"
    )
    assert bool(book.worksheets[0].sheet_view.rightToLeft) == (lang == "ar")
    assert book.worksheets[0].freeze_panes == "A6"


def test_scheduler(admin):
    admin.post("/api/settings", json=dict(report_time="00:00", backup=False))
    maintain()
    maintain()
    with Session() as db:
        assert len(list(db.scalars(select(Report)))) == 2
    assert not state(admin)["job"]


def test_wal_backup(admin):
    add(admin)
    with sqlite3.connect(DB) as c:
        assert c.execute("pragma journal_mode").fetchone()[0] == "wal"
    with sqlite3.connect(backup()) as c:
        assert c.execute("select count(*) from devices").fetchone()[0] == 1
