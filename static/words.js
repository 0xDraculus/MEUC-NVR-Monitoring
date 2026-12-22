const labels = Object.fromEntries(
  `
dashboard|Dashboard|لوحة المعلومات
devices|NVR devices|أجهزة التسجيل
storage|Storage monitoring|مراقبة التخزين
disks|HDD health|سلامة الأقراص
cameras|Cameras|الكاميرات
retention|Recording retention|مدة الاحتفاظ بالتسجيلات
analytics|Analytics|التحليلات
alerts|Alerts|التنبيهات
reports|Reports|التقارير
reportType|Report type|نوع التقرير
allDevices|All devices|جميع الأجهزة
fileFormat|File format|صيغة الملف
selectRecorder|Select a device for the individual report.|اختر جهازاً لتصدير التقرير الفردي.
invalidRange|The end date must be on or after the start date.|يجب أن يكون تاريخ النهاية مساوياً لتاريخ البداية أو بعده.
exportFailed|Could not create the report. Check the connection to NVR Watch and try again.|تعذّر إنشاء التقرير. تحقّق من اتصالك بالتطبيق وحاول مجدداً.
downloadStarted|Download started|بدأ تنزيل الملف
logs|Activity logs|سجل النشاط
users|User management|إدارة المستخدمين
settings|Settings|الإعدادات
monitor|Monitoring|المراقبة
insights|Insights|التحليل والتقارير
admin|Administration|الإدارة
title|Storage & recording|مراقبة التخزين والتسجيل
tagline|Campus recording infrastructure|منظومة التسجيل الجامعية
login|Sign in|تسجيل الدخول
setup|Create administrator|إنشاء حساب المسؤول
welcome|Welcome back|مرحباً بعودتك
first|Set up your workspace|إعداد بيئة العمل
firstHint|Create the first administrator account on this workstation.|أنشئ حساب المسؤول الأول على هذا الحاسوب.
loginHint|Sign in to manage your recording infrastructure.|سجّل الدخول لمتابعة منظومة التسجيل.
username|Username|اسم المستخدم
password|Password|كلمة المرور
confirm|Confirm password|تأكيد كلمة المرور
weak|Use at least 12 characters.|استخدم ١٢ حرفاً على الأقل.
match|Passwords do not match.|كلمتا المرور غير متطابقتين.
local|Local installation|تثبيت محلي
manual|Manual monitoring|مراقبة يدوية
automatic|Automatic monitoring|مراقبة تلقائية
secure|Windows credential protection|حماية بيانات الاعتماد في ويندوز
logout|Sign out|تسجيل الخروج
search|Search devices|البحث عن جهاز
filter|Filters|عوامل التصفية
all|All|الكل
name|Name|الاسم
device|Device|الجهاز
ip|IP address|عنوان IP
port|Web port|منفذ الويب
protocol|Protocol|البروتوكول
building|Building|المبنى
department|Department|القسم
floor|Floor|الطابق
location|Physical location|الموقع الفعلي
description|Description|الوصف
notes|Notes|الملاحظات
enabled|Enabled|مفعّل
disabled|Disabled|معطّل
timeout|Connection timeout|مهلة الاتصال
archived|Archived|مؤرشف
too_large|Response too large|حجم الاستجابة كبير جداً
maintenance_failed|Scheduled maintenance failed|فشلت الصيانة المجدولة
login_failed|Failed sign-in|فشل تسجيل الدخول
user|User account|حساب المستخدم
scheduler|Scheduler|المجدول
system|System|النظام
csrf|Reload and retry|أعد تحميل الصفحة وحاول مجدداً
seconds|seconds|ثوانٍ
warning|Warning|تحذير
critical|Critical|حرج
high|High|مرتفع
minimum|Minimum retention (days)|الحد الأدنى للاحتفاظ (أيام)
overwrite|Overwrite|الكتابة فوق التسجيلات
on|Enabled manually|مفعّلة حسب تحقق المسؤول
off|Disabled manually|معطّلة حسب تحقق المسؤول
unknown|Unknown|غير معروف
add|Add device|إضافة جهاز
edit|Edit device|تعديل الجهاز
save|Save changes|حفظ التغييرات
saved|Saved|تم الحفظ
cancel|Cancel|إلغاء
remove|Remove device|إزالة الجهاز
purge|Delete local history too|حذف السجل المحلي أيضاً
archive|Keep history|الاحتفاظ بالسجل
removeHint|Remove from monitoring and erase saved credentials. Recordings on the NVR are unaffected.|ستُزال بيانات الاعتماد المحفوظة ويتوقف رصد الجهاز. لن تتأثر التسجيلات على الجهاز.
test|Test connection|اختبار الاتصال
refresh|Refresh|تحديث
refreshAll|Refresh all devices|تحديث كل الأجهزة
selected|Refresh selected|تحديث المحدد
completed|Completed|مكتمل
cancelled|Cancelled|ملغى
running|Refreshing devices|جارٍ تحديث الأجهزة
interrupted|Interrupted|توقف قبل الاكتمال
cancelJob|Cancel refresh|إلغاء التحديث
left|remaining|متبقٍ
progress|Refresh results|نتائج التحديث
last|Last refresh|آخر تحديث
never|No checks yet|لم يتم الفحص بعد
attempt|Last attempt|آخر محاولة
at|Last success|آخر نجاح
age|Reading age|عمر القراءة
duration|Duration|المدة
freshness|Freshness|حداثة البيانات
current|Current|حديثة
partial|Partial|جزئية
stale|Outdated reading|قراءة قديمة
unchecked|Not yet verified|لم يتم التحقق
status|Status|الحالة
online|Online|متصل
offline|Offline|غير متصل
auth|Authentication failed|فشلت المصادقة
denied|Permission denied|صلاحيات غير كافية
unsupported|Not supported|غير مدعوم
unavailable|Data unavailable|البيانات غير متاحة
bad_xml|Invalid XML|استجابة XML غير صالحة
bad_json|Invalid JSON|استجابة JSON غير صالحة
schema|Unexpected response structure|بنية استجابة غير متوقعة
protocol_error|Check protocol, web port and Digest support.|تحقق من البروتوكول والمنفذ ودعم مصادقة Digest.
certificate|Certificate validation failed|تعذّر التحقق من الشهادة
redirect|Redirect blocked|تم منع إعادة التوجيه
connection|Connection failed|فشل الاتصال
digest|Digest authentication|مصادقة Digest
working|Supported and working|مدعوم ويعمل
identity|Device information|معلومات الجهاز
capabilities|Capabilities|الإمكانات
connectivity|Channel status|حالة القنوات
tracks|Recording tracks|مسارات التسجيل
metadata|Recording metadata|بيانات التسجيل الوصفية
unknown_count|Unknown status|حالة غير معروفة
total|Total capacity|السعة الكلية
used|Used|مستخدم
free|Free|متاح
pct|Utilization|نسبة الاستخدام
physical|Physical disks|الأقراص الفعلية
workMode|Storage mode|وضع التخزين
scope|Storage scope|نطاق التخزين
virtual|Virtual disks|الأقراص الافتراضية
auto|Automatic|تلقائي
scale|Device MB convention|وحدة السعة على الجهاز
mapping|Channel to track IDs (1=101,2=201)|القناة ومعرّف المسار (1=101,2=201)
ca|Trusted CA certificate (PEM)|شهادة موثوقة (PEM)
limits|Set warning below high and high below critical.|يجب أن تكون عتبة التحذير أقل من المرتفعة والمرتفعة أقل من الحرجة.
ranges|Authorized private IPv4 ranges (CIDR)|نطاقات IPv4 الخاصة المصرح بها (CIDR)
range|Authorize the device's VLAN in Settings first.|أضف نطاق شبكة الجهاز المصرح به في الإعدادات أولاً.
credentials|Enter both device credentials for a new or changed destination.|أدخل اسم المستخدم وكلمة المرور للجهاز الجديد أو عند تغيير الوجهة.
keep|Leave both fields blank to keep credentials. Changing the IP or port archives existing checks and requires both credentials.|اترك الحقلين فارغين للاحتفاظ ببيانات الاعتماد. تغيير العنوان أو المنفذ يؤرشف الفحوص السابقة ويتطلب إدخال بيانات الاعتماد.
vault|Windows could not unlock credentials. Re-enter them.|تعذّر فك بيانات الاعتماد في ويندوز. أعد إدخالها.
duplicate|Already registered.|مسجّل مسبقاً.
identity_locked|Archive this recorder before changing its address or port to preserve history.|أرشف الجهاز قبل تغيير العنوان أو المنفذ للحفاظ على السجل.
busy|A device check is already running.|يجري فحص جهاز حالياً.
no_enabled|No enabled devices selected.|لم يتم اختيار أجهزة مفعّلة.
invalid|Check the highlighted settings and field formats.|تحقق من الإعدادات وتنسيق الحقول.
internal|The operation failed. Check local application logs.|تعذّر تنفيذ العملية. راجع سجل التطبيق المحلي.
rate|Too many attempts. Try again in five minutes.|محاولات كثيرة. أعد المحاولة بعد خمس دقائق.
incorrect|Incorrect username or password.|اسم المستخدم أو كلمة المرور غير صحيحة.
expired|Session expired. Sign in again.|انتهت الجلسة. سجّل الدخول مجدداً.
self|Keep your own administrator account active.|أبقِ حساب المسؤول الخاص بك مفعّلاً.
role|Role|الدور
ADMIN|Administrator|مسؤول
VIEWER|Viewer|مشاهد
newUser|Add user|إضافة مستخدم
actor|User|المستخدم
action|Action|الإجراء
target|Target|الهدف
time|Timestamp|التوقيت
date|Date|التاريخ
overview|Overview|نظرة عامة
details|View details|عرض التفاصيل
history|History|السجل
diagnostics|Diagnostics|التشخيص
download|Download|تنزيل
export|Export report|تصدير تقرير
model|Model|الطراز
serialNumber|Serial number|الرقم التسلسلي
firmwareVersion|Firmware|البرنامج الثابت
deviceName|Device name|اسم الجهاز
currentDeviceTime|Device clock|ساعة الجهاز
deviceUpTime|Uptime (s)|مدة التشغيل (ث)
loop|Track loop setting|إعداد التكرار للمسار
yes|Yes|نعم
no|No|لا
verified|Verified spans|الفترات المتحقّقة
slot|Disk ID|معرّف القرص
kind|Type|النوع
property|Access|الصلاحية
group|Group|المجموعة
temperature|Temperature|الحرارة
health|Health|السلامة
healthy|Healthy|سليم
faulty|Faulty|معطّل
abnormal|Abnormal disk|قرص غير طبيعي
missing|Missing|مفقود
failure|Disk failure|عطل قرص
count|HDDs|الأقراص
channel|Channel|القناة
codec|Codec|الترميز
bitrate|Bitrate|معدل البت
resolution|Resolution|الدقة
error|Error|الخطأ
camera_count|Configured cameras|الكاميرات المهيأة
oldest|Oldest in search|الأقدم ضمن البحث
latest|Latest in search|الأحدث ضمن البحث
recording|Recorded ≤15 min|سُجّل خلال آخر ١٥ دقيقة
stopped|No recent recording|لا تسجيل حديث
gaps|Gaps|الفجوات
span|Recording span (days)|الفترة المسجّلة (أيام)
daily_growth|Daily growth|النمو اليومي
remaining|Estimated days left|الأيام المتبقية تقديرياً
insufficient|Insufficient historical data for estimation.|البيانات التاريخية غير كافية للتقدير.
coverage|Search covers up to 365 days. A span does not prove uninterrupted coverage. Recent segments are evidence at the check time only.|يشمل البحث حتى ٣٦٥ يوماً. لا تثبت الفترة استمرارية التسجيل. المقاطع الحديثة دليل على حالة وقت الفحص فقط.
summary|Storage overview|ملخص التخزين
registered|Registered NVRs|أجهزة التسجيل المسجّلة
contrib|contributing devices|أجهزة مساهمة
checkHint|Device incidents are detected during refresh. Totals exclude disabled, stale and unavailable readings.|تُكتشف حوادث الأجهزة عند التحديث. تُستبعد الأجهزة المعطلة والقراءات القديمة وغير المتاحة من الإجماليات.
active|Active alerts|التنبيهات النشطة
info|Information|معلومات
ack|Acknowledge|تأكيد الاطلاع
read|Acknowledged|تم الاطلاع
seen|Last observed|آخر رصد
resolved|Resolved|تم الحل
severity|Severity|الخطورة
camera|Camera offline|الكاميرا غير متصلة
short|Retention below minimum|فترة الاحتفاظ أقل من المطلوب
silent|No recording indexed in 15 minutes|لا تسجيل مفهرس خلال ١٥ دقيقة
low|Low free storage|مساحة التخزين منخفضة
full|Critical storage usage|استخدام التخزين حرج
storage_missing|Storage data unavailable|بيانات التخزين غير متاحة
empty|No matching records|لا سجلات مطابقة
start|Connect your first recorder|أضف جهاز التسجيل الأول
startHint|Authorize the VLAN, then add an NVR to start collecting storage readings.|صرّح بنطاق الشبكة ثم أضف جهاز تسجيل لبدء جمع قراءات التخزين.
table|Table|جدول
cards|Cards|بطاقات
sort|Sort by|ترتيب حسب
theme|Theme|المظهر
language|Language|اللغة
university|University|الجامعة
logo|Logo (PNG)|الشعار (PNG)
timezone|Time zone|المنطقة الزمنية
units|Display units|وحدات العرض
dark|Dark|داكن
light|Light|فاتح
concurrency|Concurrent devices|الأجهزة المتزامنة
staleHours|Stale after (hours)|تُعدّ قديمة بعد (ساعات)
folder|Report subfolder|المجلد الفرعي للتقارير
daily|Daily summary|الملخص اليومي
report_time|Daily report time|وقت التقرير اليومي
historyDays|Keep history (days)|الاحتفاظ بالسجل (أيام)
backup|Daily backup|نسخ احتياطي يومي
copies|Backup copies|عدد النسخ
interval|Refresh interval (minutes)|فاصل التحديث (دقائق)
appPort|Application port after restart|منفذ التطبيق بعد إعادة التشغيل
general|General|عام
advanced|Advanced|متقدم
network|Network and monitoring|الشبكة والمراقبة
thresholds|Thresholds|العتبات
today|Today|اليوم
days|days|أيام
custom|Custom range|فترة مخصصة
from|From|من
to|To|إلى
compare|Compare devices|مقارنة الأجهزة
connectionResults|Connection results|نتائج الاتصال
sample|Readings at recorded checks. No continuous uptime is inferred.|تعرض القراءات وقت الفحص ولا تثبت التشغيل المستمر.
complete|NVR infrastructure|البنية التحتية لأجهزة التسجيل
individual|Individual recorder|جهاز تسجيل واحد
capacity|Storage capacity|سعة التخزين
issues|Critical issues|المشكلات الحرجة
consumption|Historical storage consumption|سجل استهلاك التخزين
dailyHint|Scheduled reports use stored data. Keep NVR Watch running at the scheduled time.|تعتمد التقارير المجدولة على البيانات المحفوظة. أبقِ التطبيق قيد التشغيل في الموعد المحدد.
previous|Previous valid storage|آخر قراءة تخزين صالحة
help|Verify the web port, ISAPI access and permissions. For HTTPS, check trust and the IP on the certificate.|تحقق من منفذ الويب وصلاحيات ISAPI. عند استخدام HTTPS تحقق من الثقة بالشهادة وعنوان IP فيها.
storageHint|Totals use healthy writable volumes. Verify MB versus MiB and disk scope with the NVR. Recording-only quota, RAID topology, SMART details and temperature are unavailable in this profile.|تشمل الإجماليات وحدات التخزين السليمة القابلة للكتابة. تحقق من الوحدة ونطاق الأقراص على الجهاز. لا تتوفر حصة التسجيل المنفصلة وبنية RAID وتفاصيل SMART والحرارة في هذا الملف.
`
    .trim()
    .split("\n")
    .map((row) => {
      let [k, ...v] = row.split("|");
      return [k, v];
    }),
);
