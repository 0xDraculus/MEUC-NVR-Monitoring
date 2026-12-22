"""Read-only report projections over committed device history."""

import base64
import io
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import settings
from .db import ROOT, SIM, now
from .repository import alarms, devices, history

KINDS = {
    "complete": ("NVR infrastructure", "البنية التحتية لأجهزة التسجيل"),
    "individual": ("Individual recorder", "تقرير جهاز التسجيل"),
    "capacity": ("Storage capacity", "سعة التخزين"),
    "disks": ("Disk health", "سلامة الأقراص"),
    "cameras": ("Camera status", "حالة الكاميرات"),
    "retention": ("Recording retention", "مدة الاحتفاظ بالتسجيلات"),
    "offline": ("Offline devices at last check", "الأجهزة غير المتصلة عند آخر فحص"),
    "issues": ("Critical issues", "المشكلات الحرجة"),
    "consumption": ("Storage history", "سجل التخزين"),
    "daily": ("Daily summary", "الملخص اليومي"),
}
AR = {
    "healthy": "سليم",
    "faulty": "معطّل",
    "missing": "مفقود",
    "abnormal": "غير طبيعي",
    "partial": "جزئي",
    "current": "حديث",
    "stale": "قديم",
    "disabled": "معطّل",
    "unchecked": "لم يُفحص",
    "online": "متصل",
    "offline": "غير متصل",
    "timeout": "انتهت المهلة",
    "denied": "صلاحيات غير كافية",
    "auth": "فشل التحقق",
    "warning": "تحذير",
    "critical": "حرج",
    "info": "معلومات",
    "unknown": "غير معروف",
    "on": "مفعّل يدوياً",
    "off": "معطّل يدوياً",
    "yes": "نعم",
    "no": "لا",
    "short": "احتفاظ غير كافٍ",
    "camera": "كاميرا غير متصلة",
    "low": "المساحة منخفضة",
    "full": "المساحة حرجة",
    "silent": "غياب تسجيل حديث",
    "failure": "عطل قرص",
    "storage_missing": "بيانات التخزين غير متاحة",
    "certificate": "شهادة غير موثوقة",
    "cancelled": "أُلغي",
    "connection": "فشل الاتصال",
}
EN = {
    "auth": "Authentication failed",
    "short": "Short retention",
    "silent": "No recent segment",
    "camera": "Camera offline",
    "low": "Low free space",
    "full": "Critical usage",
    "failure": "Disk failure",
    "storage_missing": "Storage unavailable",
    "on": "Manual on",
    "off": "Manual off",
}


def clean(x):
    if not isinstance(x, str):
        return x
    return re.sub(r"[\x00-\x1f]", " ", x)


def build(db, kind, fmt, lang, id=0, start=0, end=4102444800):
    cfg = settings(db)
    ar = lang == "ar"

    def t(a, b):
        return b if ar else a

    def tr(x):
        return (AR if ar else EN).get(x, x)

    def stamp(v):
        return (
            datetime.fromtimestamp(v, ZoneInfo(cfg.timezone)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if v
            else None
        )

    def yn(v):
        return tr("yes" if v else "no") if v is not None else None

    unit = cfg.units

    def size(v):
        return round(v / (1e9 if unit == "GB" else 2**30), 6) if v is not None else None

    title = KINDS[kind][int(ar)]
    at = stamp(now()) + "  " + cfg.timezone
    brand = cfg.university + "  /  " + cfg.department
    if SIM:
        brand = "SIMULATOR   |   " + brand
    ds = [x for x in devices(db, cfg) if not id or x["id"] == id]
    events = [x for x in alarms(db) if not x["resolved"] and not x["archived"]]
    if kind == "offline":
        ds = [d for d in ds if d["status"] in ("offline", "timeout")]
    if kind == "issues":
        ds = [
            d
            for d in ds
            if any(
                e["severity"] == "critical" and e["device_id"] == d["id"]
                for e in events
            )
        ]
    names = {d["id"]: d["name"] for d in ds}
    events = [x for x in events if x["device_id"] in names]
    good = [
        x["summary"]
        for x in ds
        if x["freshness"] in ("current", "partial") and x["summary"].get("total")
    ]
    free = sum(x["free"] for x in good) if good else None
    sheets = {}

    def add(key, titles, headers, rows):
        sheets[key] = (
            t(*titles),
            [t(*x.split("|")) for x in headers.split(";")],
            [[clean(x) for x in r] for r in rows],
        )

    note = (
        t(
            "Review active alerts and recheck unavailable or stale readings.",
            "راجع التنبيهات النشطة وأعد فحص القراءات غير المتاحة أو القديمة.",
        )
        if events or len(good) < len(ds)
        else t(
            "Continue checking disk health and retention.",
            "واصل فحص سلامة الأقراص ومدة الاحتفاظ.",
        )
    )
    add(
        "summary",
        ("Summary", "الملخص"),
        "Metric|المؤشر;Value|القيمة",
        [
            [t("Recorders in scope", "الأجهزة المشمولة"), len(ds)],
            [
                t("Current storage contributors", "الأجهزة ذات القراءات الحديثة"),
                len(good),
            ],
            [t("Current free space", "المساحة المتاحة حالياً") + " " + unit, size(free)],
            [t("Active alerts", "التنبيهات النشطة"), len(events)],
            [
                t("Recommendation", "التوصية"),
                note if ds else t("No matching recorders.", "لا توجد أجهزة مطابقة."),
            ],
            [
                t("Interpretation", "تفسير البيانات"),
                t(
                    "Stored checks only. Recording spans cover at most 365 days and can contain gaps. Recent means an indexed segment in the last 15 minutes at check time. A dash indicates missing data.",
                    "البيانات من الفحوص المحفوظة فقط. فترة التسجيل لا تتجاوز ٣٦٥ يوماً وقد تتخللها فجوات. يشير التسجيل الحديث إلى مقطع مفهرس خلال ١٥ دقيقة قبل الفحص. تعني الشرطة غياب البيانات.",
                ),
            ],
        ],
    )
    add(
        "list",
        ("Recorders", "الأجهزة"),
        "Device|الجهاز;IP|العنوان;Model|الطراز;Building|المبنى;Department|القسم",
        [
            [d["name"], d["ip"], d["info"].get("model"), d["building"], d["department"]]
            for d in ds
        ],
    )
    add(
        "checks",
        ("Monitoring times", "أوقات الفحص"),
        "Device|الجهاز;Status|الحالة;Freshness|الحداثة;Attempt|المحاولة;Last success|آخر نجاح",
        [
            [
                d["name"],
                tr(d["status"]),
                tr(d["freshness"]),
                stamp(d["attempt"]),
                stamp(d["at"]),
            ]
            for d in ds
        ],
    )
    add(
        "capacity",
        ("Storage " + unit, "التخزين " + unit),
        "Device|الجهاز;Freshness|الحداثة;Total|الكلي;Used|المستخدم;Free|المتاح;Usage %|النسبة %;Overwrite|الاستبدال",
        [
            [
                d["name"],
                tr(d["freshness"]),
                *[size(d["summary"].get(k)) for k in ["total", "used", "free"]],
                d["summary"].get("pct"),
                tr(d["summary"].get("overwrite")),
            ]
            for d in ds
        ],
    )
    add(
        "disks",
        ("Disks " + unit, "الأقراص " + unit),
        "Device|الجهاز;ID|الرقم;Type|النوع;Access|الوصول;Health|السلامة;Total|الكلي;Free|المتاح",
        [
            [
                d["name"],
                x["slot"],
                x["kind"],
                x["property"],
                tr(x["health"]),
                size(x["total"]),
                size(x["free"]),
            ]
            for d in ds
            for x in d["disks"]
        ],
    )
    add(
        "cameras",
        ("Cameras", "الكاميرات"),
        "Device|الجهاز;Channel|القناة;Name|الاسم;IP|العنوان;Online|متصل;Recent|تسجيل حديث",
        [
            [
                d["name"],
                x["channel"],
                x.get("name"),
                x.get("ip"),
                yn(x.get("online")),
                yn(x.get("recording")),
            ]
            for d in ds
            for x in d["cameras"]
        ],
    )
    add(
        "retention",
        ("Recording spans", "فترات التسجيل"),
        "Device|الجهاز;Channel|القناة;Oldest|الأقدم;Latest|الأحدث;Days|الأيام;Gaps|الفجوات",
        [
            [
                d["name"],
                x["channel"],
                stamp(x.get("oldest")),
                stamp(x.get("latest")),
                x.get("retention"),
                x.get("gaps"),
            ]
            for d in ds
            for x in d["cameras"]
        ],
    )

    def describe(key):
        k, _, channel = key.partition(":")
        return str(tr(k)) + " " + channel

    add(
        "issues",
        ("Active alerts", "التنبيهات النشطة"),
        "Device|الجهاز;Severity|الخطورة;Issue|المشكلة;Detected|الاكتشاف;Last seen|آخر رصد",
        [
            [
                x["name"],
                tr(x["severity"]),
                describe(x["key"]),
                stamp(x["at"]),
                stamp(x["seen"]),
            ]
            for x in events
        ],
    )
    if kind == "consumption":
        add(
            kind,
            ("History " + unit, "السجل " + unit),
            "Device|الجهاز;Time|الوقت;Result|النتيجة;Used|المستخدم;Free|المتاح;Growth per day|النمو اليومي",
            [
                [
                    names[x["device_id"]],
                    stamp(x["at"]),
                    tr(x["outcome"]),
                    size(x.get("used")),
                    size(x.get("free")),
                    size(x.get("daily_growth")),
                ]
                for x in history(db, start, end)
                if x["device_id"] in names
            ],
        )
    order = list(
        dict.fromkeys(["summary", kind if kind in sheets else "checks", *sheets])
    )
    selected = [sheets[k] for k in order]
    logo = base64.b64decode(cfg.logo) if cfg.logo else None
    return (excel if fmt == "xlsx" else pdf)(title, brand, at, ar, selected, logo)


def excel(title, brand, at, ar, tables, logo):
    wb = Workbook()
    wb.properties.creator = "NVR Watch"
    wb.properties.title = title
    wb.remove(wb.active)
    for name, headers, rows in tables:
        ws = wb.create_sheet(name)
        ws.sheet_view.rightToLeft = ar
        ws.sheet_view.showGridLines = False
        n = len(headers)
        end = get_column_letter(n)
        ws.freeze_panes = "A6"
        ws.oddFooter.left.text = "NVR Watch"
        for i, line in enumerate([brand, title + "  /  " + name, at], 1):
            ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=n)
            c = ws.cell(i, 1, clean(line))
            c.data_type = "s"
            c.font = Font(
                name="Arial", bold=i != 3, size=14 if i == 2 else 11, color="123743"
            )
            c.alignment = Alignment(
                horizontal="right" if ar else "left", wrap_text=True
            )
            ws.row_dimensions[i].height = 36
        if logo:
            img = Image(io.BytesIO(logo))
            img.width = 40
            img.height = 40
            ws.add_image(img, end + "1")
        for i, row in enumerate([headers, *rows], 5):
            ws.row_dimensions[i].height = 33 if len(headers) != 2 else 64
            for j, v in enumerate(row, 1):
                c = ws.cell(i, j, v if v != None else "—")
                if isinstance(c.value, str):
                    c.data_type = "s"
                c.font = Font(
                    name="Arial",
                    size=11,
                    bold=i == 5,
                    color="FFFFFF" if i == 5 else "18384B",
                )
                c.fill = PatternFill(
                    "solid",
                    fgColor="08695F" if i == 5 else "F0F6F7" if i % 2 else "FFFFFF",
                )
                c.alignment = Alignment(
                    vertical="center",
                    wrap_text=True,
                    horizontal="right" if ar else "left",
                )
                if isinstance(v, float):
                    c.number_format = "#,##0.00####"
        for j in range(1, n + 1):
            width = max(len(str(row[j - 1])) for row in [headers, *rows])
            ws.column_dimensions[get_column_letter(j)].width = min(
                72, max(30 if n == 2 else 19, width * 1.4 + 6)
            )
        ws.auto_filter.ref = f"A5:{end}{max(5, ws.max_row)}"
        for danger in ["Critical", "critical", "faulty", "حرج", "معطّل"]:
            ws.conditional_formatting.add(
                f"A6:{end}{max(6, ws.max_row)}",
                CellIsRule(
                    operator="equal",
                    formula=['"' + danger + '"'],
                    fill=PatternFill("solid", fgColor="FFD8DA"),
                ),
            )
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def pdf(title, brand, at, ar, tables, logo):
    align = "R" if ar else "L"

    class Document(FPDF):
        def header(self):
            self.set_fill_color(11, 52, 62)
            self.rect(0, 0, 297, 24, "F")
            self.set_text_color(255, 255, 255)
            if logo:
                self.image(
                    io.BytesIO(logo),
                    x=12 if ar else 271,
                    y=4,
                    w=14,
                    h=14,
                    keep_aspect_ratio=True,
                )
            self.set_xy(12 if not ar else 30, 3)
            self.set_font("Cairo", "B", 12)
            self.multi_cell(255, 6, clean(brand), align=align)
            self.set_xy(12 if not ar else 30, 16)
            self.set_font("Cairo", "", 10)
            self.cell(255, 5, title, align=align)
            self.set_text_color(19, 45, 56)
            self.set_y(29)

        def footer(self):
            self.set_y(-12)
            self.set_font("Cairo", "", 9)
            self.set_text_color(65, 86, 99)
            self.cell(
                0,
                6,
                "NVR Watch    /    " + at + "     •     " + str(self.page_no()),
                align=align,
            )

    doc = Document(orientation="L", format="A4")
    doc.set_margins(12, 29, 12)
    doc.set_auto_page_break(True, 17)
    for style, font in [("", "Cairo.ttf"), ("B", "CairoBold.ttf")]:
        doc.add_font("Cairo", style, ROOT / "static" / font)
    doc.set_text_shaping(True)
    doc.set_title(title)
    doc.set_creator("NVR Watch")
    doc.add_page()
    for name, headers, rows in tables:
        if doc.will_page_break(42):
            doc.add_page()
        doc.set_font("Cairo", "B", 12)
        doc.cell(0, 9, name, align=align, new_x="LMARGIN", new_y="NEXT")
        doc.set_font("Cairo", "", 9)
        widths = ((3, 1) if ar else (1, 3)) if len(headers) == 2 else None
        with doc.table(
            borders_layout="MINIMAL",
            line_height=5.4,
            padding=1.6,
            text_align=align,
            col_widths=widths,
            headings_style=FontFace(
                emphasis="B", color=(255, 255, 255), fill_color=(7, 104, 95)
            ),
            cell_fill_color=(240, 246, 248),
            cell_fill_mode="ROWS",
        ) as table:
            for values in [headers, *(rows or [["—"] * len(headers)])]:
                row = table.row()
                for v in values[::-1] if ar else values:
                    value = (
                        "—"
                        if v is None or v == ""
                        else f"{v:,.2f}"
                        if isinstance(v, float)
                        else str(v)
                    )
                    row.cell(
                        value,
                        style=FontFace(emphasis="B", color=(174, 35, 56))
                        if value in ("critical", "faulty", "حرج", "معطّل")
                        else None,
                    )
        doc.ln(5)
    return bytes(doc.output())
