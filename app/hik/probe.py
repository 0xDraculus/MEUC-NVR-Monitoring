from ..db import now
from .record import metadata, tracks
from .storage import inventory, summarize
from .transport import PATHS, Issue, client, field, flag, request


def system(identity, status):
    info = {
        k: field(identity, k)
        for k in ("model", "firmwareVersion", "serialNumber", "deviceName")
    }
    info.update({k: field(status, k) for k in ("currentDeviceTime", "deviceUpTime")})
    return info


def channels(config, status):
    cameras = {}
    for root, tag in [
        (config, "InputProxyChannel"),
        (status, "InputProxyChannelStatus"),
    ]:
        if root is None:
            continue
        if len(root) and not root.findall(tag):
            raise Issue("schema")
        seen = set()
        for el in root.findall(tag):
            ch = field(el, "id")
            if not ch or ch in seen:
                raise Issue("schema")
            seen.add(ch)
            row = cameras.setdefault(ch, dict(channel=ch))
            if root is config:
                row.update(
                    name=field(el, "name"),
                    ip=field(el, "sourceInputPortDescriptor/ipAddress"),
                )
            else:
                row.update(
                    online=flag(field(el, "online")),
                    error=field(el, "chanDetectResult"),
                )
    return cameras


def count(rows, key, value):
    if not rows or any(row.get(key) is None for row in rows):
        return None
    return sum(row.get(key) == value for row in rows)


async def inspect_device(form, cfg, credentials, test=False, transport=None):
    caps = {key: "unchecked" for key in PATHS}
    caps["digest"] = "unchecked"
    summary = dict(overwrite=form.overwrite)
    result = dict(features=caps, info={}, summary=summary, disks=[], cameras=[])
    failed = False
    async with client(form, cfg, credentials, transport) as http:

        async def call(key, body=None):
            nonlocal failed
            if failed:
                return None
            try:
                root = await request(http, key, form.timeout or cfg.timeout, body)
                caps[key] = "working"
                if getattr(http, "meuc_digest", False):
                    caps["digest"] = "working"
                return root
            except Issue as exc:
                caps[key] = str(exc)
                if str(exc) == "auth":
                    caps["digest"] = "auth"
                if str(exc) in (
                    "auth",
                    "offline",
                    "timeout",
                    "certificate",
                    "redirect",
                ):
                    failed = True

        identity = await call("identity")
        if identity is None:
            return dict(result, outcome=caps["identity"])
        if not any(field(identity, k) for k in ["model", "serialNumber", "deviceName"]):
            caps["identity"] = "schema"
            return dict(result, outcome="schema")
        storage = await call("storage")
        summary["workMode"] = field(storage, "workMode")
        container = storage.find("hddList") if storage is not None else None
        if container is None:
            container = await call("disks")
        else:
            caps["disks"] = "working"
        if container is not None:
            try:
                result["disks"] = inventory(container, form.scale)
                summary.update(summarize(result["disks"], form.scope))
            except Issue as exc:
                caps["disks"] = str(exc)
        await call("capabilities")
        result["info"] = system(identity, await call("status"))
        config = await call("cameras")
        status = await call("connectivity")
        try:
            cams = channels(config, status)
        except Issue:
            cams = {}
            caps["cameras"] = "schema"
        track_list = None if test else await call("tracks")
        mapped = tracks(track_list, cams, form.mapping)
        if not test:
            end = now()
            search_issue = None
            for channel, track in mapped.items():
                if channel not in cams:
                    continue
                try:
                    cams[channel].update(await metadata(call, track, end), track=track)
                except Issue as exc:
                    search_issue = (
                        str(exc) if caps["search"] == "working" else caps["search"]
                    )
                    if failed or search_issue in ("unsupported", "denied"):
                        break
            if search_issue:
                caps["search"] = search_issue
        if caps["digest"] == "auth":
            # Public identity metadata cannot turn a rejected challenge into a success.
            return dict(result, outcome="auth")
        rows = result["cameras"] = list(cams.values())
        spans = [c["retention"] for c in rows if c.get("retention") is not None]
        summary.update(
            camera_count=len(rows) if caps["cameras"] == "working" else None,
            online=count(rows, "online", True),
            offline=count(rows, "online", False),
            recording=count(rows, "recording", True),
            stopped=count(rows, "recording", False),
            unknown_count=sum(
                c.get("online") is None or c.get("recording") is None for c in rows
            )
            if rows
            else None,
            retention=min(spans, default=None),
            verified=len(spans),
        )
        partial = (
            caps["digest"] != "working"
            or not summary.get("total")
            or any(
                caps[k] != "working"
                for k in ("status", "cameras", "connectivity", "capabilities")
            )
            or (not test and len(spans) < len(rows))
        )
        return dict(result, outcome="partial" if partial else "online")
