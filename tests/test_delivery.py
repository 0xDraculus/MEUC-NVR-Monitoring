import asyncio
import sqlite3
from io import BytesIO

import httpx
import pytest
from openpyxl import load_workbook
from sqlalchemy import select
from test_monitor import add, disk, form, refresh, state

from app import jobs
from app.alerts import evaluate
from app.config import DeviceForm, Options
from app.db import PROFILE, Alert, Device, Disk, Session, Snapshot, now
from app.hik.probe import inspect_device
from app.hik.record import metadata, tracks
from app.hik.storage import summarize
from app.hik.transport import decode
from app.maintenance import backup, maintain
from app.reports import KINDS
from dev.simulator import transport_for


@pytest.mark.parametrize("kind", list(KINDS))
def test_all_exports(admin, kind):
    ident = add(admin)
    refresh(admin)
    for lang in ("en", "ar"):
        for fmt in ("pdf", "xlsx"):
            res = admin.get(f"/api/export/{kind}/{fmt}?lang={lang}&id={ident}")
            assert res.status_code == 200
            if fmt == "pdf":
                assert res.content.startswith(b"%PDF") and b"/FontFile2" in res.content
            else:
                book = load_workbook(BytesIO(res.content))
                assert len(book.worksheets) >= 8
                assert all(w.auto_filter.ref for w in book.worksheets)


def test_backup_profile(admin):
    with sqlite3.connect(backup()) as db:
        assert db.execute("PRAGMA application_id").fetchone()[0] == PROFILE


def test_range_revalidated(admin, monkeypatch):
    add(admin)
    assert admin.post("/api/settings", json=dict(ranges="192.168.0.0/24")).is_success
    assert refresh(admin)["items"][0]["outcome"] == "range"


def test_stale_does_not_zero(admin):
    add(admin)
    refresh(admin)
    with Session.begin() as db:
        db.scalar(select(Snapshot)).at = now() - 26 * 3600
    maintain()
    assert state(admin)["devices"][0]["freshness"] == "stale"
    assert state(admin)["devices"][0]["summary"]["free"] > 0
    assert state(admin)["alerts"][0]["key"] == "stale"


def test_missing_disk_lifecycle(admin):
    ident = add(admin)
    refresh(admin)
    with Session.begin() as db:
        d = db.get(Device, ident)

        def step(items, flag):
            evaluate(
                db,
                d,
                Options(),
                "partial",
                {"overwrite": "unknown"},
                items,
                [],
                dict(disks=flag),
            )
            db.flush()

        step([], "working")
        step([], "denied")
        a = db.scalar(select(Alert).filter_by(key="missing:1"))
        assert a and not a.resolved
        step([disk()], "working")
        assert a.resolved


def test_hard_purge(admin):
    ident = add(admin)
    refresh(admin)
    assert admin.post("/api/remove/" + str(ident) + "?purge=true", json={}).is_success
    assert not admin.get("/api/history").json()
    with Session() as db:
        assert not db.scalar(select(Disk))


def test_cancellation_bound(admin, monkeypatch):
    ids = [add(admin, i) for i in (10, 11, 12, 13)]
    admin.post("/api/settings", json={"concurrency": 2, "ranges": "10.0.0.0/24"})
    num = peak = 0

    async def fake(*args):
        nonlocal num, peak
        num += 1
        peak = max(peak, num)
        await asyncio.sleep(0.15)
        num -= 1
        return {"outcome": "offline"}

    monkeypatch.setattr(jobs, "probe", fake)
    assert refresh(admin, ids)["state"] == "completed" and peak == 2


def test_diagnostics(admin):
    ident = add(admin)
    refresh(admin)
    out = admin.get(f"/api/diagnostics/{ident}").json()
    assert "features" in out
    assert not any(
        k in str(out).lower()
        for k in (
            "authorization",
            "password",
            "cookie",
            "serialnumber",
            "never_store",
            "username",
        )
    )


def test_track_loop_scope():
    cameras = {"1": {}}
    source = decode(
        b"<TrackList><Track><id>101</id><LoopEnable>true</LoopEnable><Description>contentType=video</Description><SourceDescriptor><SrcChannel>1</SrcChannel></SourceDescriptor></Track></TrackList>",
        "TrackList",
    )
    assert tracks(source, cameras, "") == {"1": "101"}
    assert cameras["1"]["loop"] and "overwrite" not in cameras["1"]


def test_observed_readwrite():
    s = summarize([disk(status="readwrite", access="Record")])
    assert s["used"] == 75000000 and s["healthy"] is None


def test_redirects_and_search_contract():
    f = DeviceForm(**form())
    base = transport_for(f.ip)
    seen = []

    async def handle(req):
        seen.append((req.method, req.url.path))
        if req.method == "POST":
            assert req.url.path == "/ISAPI/ContentMgmt/search"
            doc = decode(req.content, "CMSearchDescription")
            assert doc.findtext("contentTypeList/contentType") == "video"
        else:
            assert req.method == "GET"
        return await base.handle_async_request(req)

    r = asyncio.run(
        inspect_device(
            f,
            Options(ranges="10.0.0.0/24"),
            ("a", "b"),
            transport=httpx.MockTransport(handle),
        )
    )
    assert r["outcome"] == "online"
    assert len([x for x in seen if x[0] == "POST"]) == 4


def test_manual_default(admin, monkeypatch):
    calls = []

    def launch(*args):
        calls.append(args)

    monkeypatch.setattr(jobs, "launch", launch)
    add(admin)
    from app.maintenance import tick

    asyncio.run(tick(start=True))
    asyncio.run(tick())
    assert not calls


def test_unavailable_long_search():
    async def call(key, body):
        return decode(
            b"<CMSearchResult><responseStatus>false</responseStatus><responseStatusStrg>NO MATCHES</responseStatusStrg><numOfMatches>0</numOfMatches></CMSearchResult>",
            "CMSearchResult",
        )

    result = asyncio.run(metadata(call, "101", now()))
    assert result.get("retention") is None and result["recording"] == False


def test_edit_destination_isolates_history(admin):
    first = add(admin)
    refresh(admin)
    change = admin.post("/api/device?id=" + str(first), json=form(8))
    assert change.status_code == 200 and change.json()["id"] != first
    assert state(admin)["devices"][0]["at"] is None
    assert state(admin)["archived"][0]["id"] == first


def test_no_auth_challenge_unverified():
    async def handle(req):
        if req.url.path.endswith("deviceInfo"):
            return httpx.Response(
                200, content=b"<DeviceInfo><model>Test</model></DeviceInfo>"
            )
        return httpx.Response(404)

    r = asyncio.run(
        inspect_device(
            DeviceForm(**form()),
            Options(ranges="10.0.0.0/24"),
            ("a", "b"),
            transport=httpx.MockTransport(handle),
        )
    )
    assert r["features"]["digest"] == "unchecked" and r["outcome"] == "partial"


def test_public_identity_does_not_hide_rejected_credentials():
    async def handle(req):
        if req.url.path.endswith("deviceInfo"):
            return httpx.Response(
                200, content=b"<DeviceInfo><model>Public</model></DeviceInfo>"
            )
        return httpx.Response(
            401,
            headers={"WWW-Authenticate": 'Digest realm="r", nonce="test", qop="auth"'},
        )

    result = asyncio.run(
        inspect_device(
            DeviceForm(**form()),
            Options(ranges="10.0.0.0/24"),
            ("user", "password"),
            transport=httpx.MockTransport(handle),
        )
    )
    assert result["outcome"] == "auth"
    assert result["features"]["digest"] == "auth"
