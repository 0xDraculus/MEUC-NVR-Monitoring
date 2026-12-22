"""Time spans are evidence of indexed segments only. Never retain playback URIs."""

import datetime as dt
import re
import uuid
from xml.etree.ElementTree import Element, SubElement, tostring

from .transport import NS, Issue, field, flag


def tracks(root, cameras, mapping):
    mapped = dict(x.split("=") for x in mapping.split(",") if x)
    candidates = {}
    by_id = {}
    if root is not None:
        for el in root.findall("Track"):
            ident = field(el, "id")
            channel = field(el, "SourceDescriptor/SrcChannel")
            desc = field(el, "Description") or ""
            if ident:
                by_id[ident] = el
            if channel and ident and ident.isdecimal() and "contentType=video" in desc:
                candidates.setdefault(channel, []).append(ident)
                if channel in cameras:
                    for key, pattern in [
                        ("codec", r"codecType=([\w.-]+)"),
                        ("resolution", r"resolution=(\d+x\d+)"),
                        ("bitrate", r"bitrate=(\d+ ?[kM]?bps)"),
                    ]:
                        if m := re.search(pattern, desc):
                            cameras[channel][key] = m[1]
    for k, v in candidates.items():
        if len(v) == 1:
            mapped.setdefault(k, v[0])
    for channel, ident in mapped.items():
        if channel in cameras and ident in by_id:
            cameras[channel]["loop"] = flag(field(by_id[ident], "LoopEnable"))
    return mapped


def query(track, start, end):
    doc = Element("CMSearchDescription", version="2.0", xmlns=NS)
    SubElement(doc, "searchID").text = str(uuid.uuid4())
    SubElement(SubElement(doc, "trackIDList"), "trackID").text = track
    span = SubElement(SubElement(doc, "timeSpanList"), "timeSpan")
    for key, value in [("startTime", start), ("endTime", end)]:
        SubElement(span, key).text = dt.datetime.fromtimestamp(value, dt.UTC).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    SubElement(SubElement(doc, "contentTypeList"), "contentType").text = "video"
    SubElement(doc, "maxResults").text = "256"
    return tostring(doc, encoding="utf-8")


def segments(root, track):
    status = field(root, "responseStatusStrg")
    if status == "NO MATCHES" and field(root, "numOfMatches") == "0":
        return [], True
    if status not in ("OK", "MORE") or flag(field(root, "responseStatus")) is False:
        raise Issue("unavailable")
    rows = []
    for el in root.findall("matchList/*"):
        if (
            el.tag not in ["searchMatchItem", "matchElement"]
            or field(el, "trackID") != track
        ):
            raise Issue("schema")
        try:
            a, b = [
                dt.datetime.fromisoformat(field(el, "timeSpan/" + k))
                for k in ("startTime", "endTime")
            ]
            if a.tzinfo is None or b.tzinfo is None or a > b:
                raise ValueError()
            rows.append((int(a.timestamp()), int(b.timestamp())))
        except (TypeError, ValueError, OverflowError):
            raise Issue("time") from None
    if not rows:
        raise Issue("schema")
    return sorted(rows), status == "OK" and field(root, "numOfMatches") == str(
        len(rows)
    ) and len(rows) < 256


def period(rows, complete, end):
    if not rows:
        return dict(recording=False if complete else None, complete=complete, gaps=None)
    first, last = rows[0]
    gaps = 0
    for a, b in rows[1:]:
        if a > last + 1:
            gaps += 1
        last = max(last, b)
    if last > end + 300:
        raise Issue("time")
    return dict(
        oldest=first if complete else None,
        latest=last if complete else None,
        retention=(last - first) / 86400 if complete else None,
        complete=complete,
        recording=(last >= end - 900) if complete else None,
        gaps=gaps if complete else None,
    )


async def metadata(call, track, end):
    # Narrow both edges if a long search exceeds the firmware's result limit.
    start = end - 365 * 86400

    async def search(a, b):
        root = await call("search", query(track, a, b))
        if root is None:
            raise Issue("unavailable")
        return segments(root, track)

    rows, complete = await search(start, end)
    if complete:
        return period(rows, True, end)
    recent, ok = await search(end - 900, end)
    result = period(recent, ok, end)
    result.update(complete=False, oldest=None, retention=None, gaps=None)
    # Locate the first day with matches, without assuming sort order or pagination dialect.
    lo, hi = start, end
    for _ in range(10):
        mid = (lo + hi) // 2
        left, done = await search(lo, mid)
        if not left:
            lo = mid
        elif done:
            result["oldest"] = left[0][0]
            break
        else:
            hi = mid
    if (
        result.get("latest")
        and result.get("oldest")
        and result["latest"] >= result["oldest"]
    ):
        result["retention"] = (result["latest"] - result["oldest"]) / 86400
    return result
