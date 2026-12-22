# MEUC NVR Monitoring System

[البرومت الكامل ومواصفات المشروع](docs/MEUC-NVR-Prompt.txt)

الهدف هو عرض المساحة المتبقية لكل جهاز Hikvision في الكلية، مع وقت آخر قراءة ناجحة وحالة الأقراص والتسجيل. يطلب مسؤول تقنية المعلومات التحديث يدوياً لجهاز واحد أو لكل الأجهزة.

**حالة المشروع** — يحتوي هذا الإصدار على المواصفات فقط. لم تُضف ملفات التطبيق أو التثبيت بعد.

## Project scope

The [original build prompt](docs/MEUC-NVR-Prompt.txt) contains 24 sections covering a local Windows dashboard for tracking Hikvision NVR storage, drive health, recording retention and camera status.

- Add authorized devices manually and use read-only device operations.
- Keep the last successful reading visible when a new check fails. Mark stale data clearly.
- Generate daily PDF and Excel reports from stored readings without polling recorders.
- Support Arabic and English, light and dark themes, and offline operation.

## Implementation status

This revision contains the specification only. There is no runnable application or verified hardware compatibility yet. Section 24 defines the acceptance checks.

Keep real device credentials, device inventories, databases, reports and diagnostic logs out of version control.
