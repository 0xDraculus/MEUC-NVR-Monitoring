from decimal import Decimal, InvalidOperation

from .transport import Issue, field


def amount(s, unit):
    if not s:
        return None
    try:
        v = Decimal(s)
        if not v.is_finite() or v < 0 or v > 10**10:
            return None
        return round(v * {"MB": 1000000, "MiB": 1048576}[unit])
    except (InvalidOperation, ValueError):
        return None


def usage(total, free):
    if not total or free is None or not 0 <= free <= total:
        return dict(total=total or None, free=None, used=None, pct=None, free_pct=None)
    return dict(
        total=total,
        free=free,
        used=total - free,
        pct=(total - free) * 100 / total,
        free_pct=free * 100 / total,
    )


def inventory(root, scale):
    disks = []
    for node in root.findall("hdd"):
        get = lambda k: field(node, k)
        slot = get("id")
        if not slot or any(d["slot"] == slot for d in disks):
            raise Issue("schema")
        status = (get("status") or "unknown").lower()
        health = (
            "healthy"
            if status in ["ok", "idle"]
            else "faulty"
            if status in ["error", "smartfailed", "offline", "mismatch"]
            else "missing"
            if status == "notexist"
            else "abnormal"
            if status
            in ["unformatted", "reparing", "formating", "formatting", "repairing"]
            else "unknown"
        )
        disks.append(
            dict(
                slot=slot,
                name=get("hddName"),
                kind=get("hddType"),
                status=status,
                health=health,
                property=get("property"),
                group=get("group"),
                smart="faulty" if status == "smartfailed" else None,
                **usage(
                    amount(get("capacity"), scale), amount(get("freeSpace"), scale)
                ),
            )
        )
    if len(root) and not disks:
        raise Issue("schema")
    return disks


def summarize(disks, scope="auto"):
    items = [d for d in disks if d["health"] != "missing"]
    phys = [
        d
        for d in items
        if (d["kind"] or "").lower()
        in ("ide", "sata", "esata", "minsas", "sas", "local", "usb")
    ]
    virt = [d for d in items if (d["kind"] or "").lower() in ("virtual disk", "vd")]
    chosen = virt if scope == "virtual" or scope == "auto" and virt else phys
    selected = [d for d in chosen if d["property"] in ("RW", "Record")]
    valid = (
        bool(selected)
        and all(
            d["property"] in ("RW", "RO", "Redund", "Record", "backups", "readonly")
            for d in chosen
        )
        and all(
            d["used"] is not None
            and (d["health"] == "healthy" or d["status"] == "readwrite")
            for d in selected
        )
    )
    complete = len(phys) + len(virt) == len(items)
    if scope == "auto" and not complete:
        valid = False
    data = (
        usage(sum(d["total"] for d in selected), sum(d["free"] for d in selected))
        if valid
        else usage(None, None)
    )
    data.update(
        physical=sum(d["total"] for d in phys)
        if phys and all(d["total"] for d in phys)
        else None,
        scope="virtual" if chosen is virt else "physical",
        count=len(phys) if complete and (phys or not items) else None,
        healthy=sum(d["health"] == "healthy" for d in phys)
        if phys and all(d["health"] != "unknown" for d in phys)
        else None,
        faulty=sum(d["health"] == "faulty" for d in phys)
        if phys and all(d["health"] != "unknown" for d in phys)
        else None,
    )
    return data


def forecast(points, free, overwrite):
    # Only the latest contiguous segment with the same inventory and configuration.
    unknown = {"daily_growth": None, "remaining": None}
    if free is None or overwrite != "off" or not points:
        return unknown
    end = first = points[-1]
    count = 1
    for p in reversed(points[:-1]):
        if (
            p[2] != end[2]
            or p[1] is None
            or p[1] > first[1]
            or p[0] >= first[0]
            or first[0] - p[0] > 7 * 86400
        ):
            break
        first = p
        count += 1
    seconds = end[0] - first[0]
    if count < 3 or seconds < 86400 or end[1] <= first[1]:
        return unknown
    rate = (end[1] - first[1]) * 86400 / seconds
    return dict(daily_growth=rate, remaining=free / rate)
