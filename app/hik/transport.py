"""Fixed request surface. Only the content search accepts a body."""

import asyncio
import json
import ssl
from xml.etree.ElementTree import Element, SubElement

import httpx
from defusedxml.ElementTree import fromstring

from ..config import allowed

NS = "http://www.isapi.org/ver20/XMLSchema"
PATHS = {
    "identity": ("System/deviceInfo", "DeviceInfo"),
    "capabilities": ("System/capabilities", "DeviceCap"),
    "status": ("System/status", "DeviceStatus"),
    "storage": ("ContentMgmt/Storage", "storage"),
    "disks": ("ContentMgmt/Storage/hdd", "hddList"),
    "cameras": ("ContentMgmt/InputProxy/channels", "InputProxyChannelList"),
    "connectivity": (
        "ContentMgmt/InputProxy/channels/status",
        "InputProxyChannelStatusList",
    ),
    "tracks": ("ContentMgmt/record/tracks", "TrackList"),
    "search": ("ContentMgmt/search", "CMSearchResult"),
}


class Issue(Exception):
    pass


def decode(data, expected):
    as_json = data.lstrip().startswith((b"{", b"["))
    try:
        if as_json:
            doc = json.loads(data)
            if len(doc) != 1 or not isinstance(doc, dict):
                raise ValueError()
            root = Element(next(iter(doc)))

            def populate(parent, obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        for item in v if isinstance(v, list) else [v]:
                            populate(SubElement(parent, k), item)
                elif obj is not None:
                    parent.text = str(obj)

            populate(root, doc[root.tag])
        else:
            root = fromstring(data, forbid_dtd=True)
            for el in root.iter():
                if el.tag.startswith("{"):
                    ns, el.tag = el.tag[1:].split("}", 1)
                    if ns.rstrip("/") not in (
                        NS,
                        "http://www.hikvision.com/ver20/XMLSchema",
                    ):
                        raise ValueError()
    except Exception:
        raise Issue("bad_json" if as_json else "bad_xml") from None
    if root.tag == "ResponseStatus":
        code = (root.findtext("subStatusCode") or "").lower()
        if code in ("notsupport", "notsupported", "methodnotsupported"):
            raise Issue("unsupported")
        if code in ("noauth", "nopermission", "notauthorized"):
            raise Issue("denied")
        raise Issue("unavailable")
    if root.tag != expected:
        raise Issue("schema")
    return root


def client(form, cfg, credentials, transport=None):
    if not allowed(form.ip, cfg):
        raise Issue("range")
    tls = ssl.create_default_context()
    if form.ca:
        tls.load_verify_locations(cadata=form.ca)
    return httpx.AsyncClient(
        base_url=f"{form.protocol}://{form.ip}:{form.port}/ISAPI/",
        timeout=form.timeout or cfg.timeout,
        auth=httpx.DigestAuth(*credentials),
        follow_redirects=False,
        trust_env=False,
        verify=tls,
        transport=transport,
        headers={
            "Accept": "application/xml, application/json",
            "Accept-Encoding": "identity",
        },
    )


async def request(http, key, timeout, body=None):
    path, root = PATHS[key]
    if (key == "search") != (body is not None):
        raise ValueError()
    method = "POST" if key == "search" else "GET"
    try:
        async with asyncio.timeout(timeout * 2):
            async with http.stream(
                method,
                path,
                content=body,
                headers={"Content-Type": "application/xml"} if body else {},
            ) as response:
                code = response.status_code
                if code == 401:
                    raise Issue(
                        "auth"
                        if "digest"
                        in response.headers.get("www-authenticate", "").lower()
                        or "Authorization" in response.request.headers
                        else "protocol_error"
                    )
                if code == 403:
                    raise Issue("denied")
                if code in (404, 405, 501):
                    raise Issue("unsupported")
                if 300 <= code < 400:
                    raise Issue("redirect")
                if code != 200:
                    raise Issue("unavailable")
                data = bytearray()
                async for part in response.aiter_bytes():
                    if len(data) + len(part) > 2_097_152:
                        raise Issue("too_large")
                    data.extend(part)
                parsed = decode(bytes(data), root)
                if response.request.headers.get("Authorization", "").startswith(
                    "Digest "
                ):
                    http.meuc_digest = True
                return parsed
    except (httpx.TimeoutException, TimeoutError):
        raise Issue("timeout") from None
    except httpx.ConnectError as exc:
        raise Issue(
            "certificate" if "CERTIFICATE" in str(exc).upper() else "offline"
        ) from None
    except (httpx.HTTPError, ValueError, KeyError, NotImplementedError):
        raise Issue("protocol_error") from None


def field(el, name):
    if el is None:
        return None
    value = (el.findtext(name) or "").strip()
    return value[:180] if value else None


def flag(s):
    return {"true": True, "false": False, "1": True, "0": False}.get(str(s).lower())
