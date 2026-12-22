const $ = (s) => document.querySelector(s),
  root = document.documentElement,
  app = $("#app"),
  dlg = $("dialog"),
  setup = document.body.dataset.setup == "yes";
let lang = localStorage.lang || root.lang,
  theme = localStorage.theme || root.dataset.theme,
  data,
  view = "dashboard",
  deviceId = 0,
  selected = new Set(),
  query = "",
  filters = {},
  order = "name",
  reverse = false,
  card = false,
  charts = [],
  polling,
  toastTimer,
  mode = "overview",
  period = "30",
  compare = [],
  range = {},
  settingsTab = "general";
const pages = {
  monitor: ["dashboard", "devices", "storage", "disks", "cameras", "retention"],
  insights: ["analytics", "alerts", "reports"],
  admin: ["logs", "users", "settings"],
};
const icons = {
  dashboard: "layout-dashboard",
  devices: "server",
  storage: "database",
  disks: "hard-drive",
  cameras: "cctv",
  retention: "history",
  analytics: "chart-no-axes-combined",
  alerts: "bell",
  reports: "files",
  logs: "scroll-text",
  users: "users",
  settings: "settings-2",
  overview: "panels-top-left",
  diagnostics: "stethoscope",
};
const tr = (k) => labels[k]?.[+(lang == "ar")] ?? k,
  esc = (v) =>
    String(v ?? "—").replace(
      /[&<>"']/g,
      (x) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[x],
    );
const icon = (k) => `<i aria-hidden="true" data-lucide="${icons[k] || k}"></i>`;
const a = (action, label, symbol = "", cls = "", attr = "") =>
  `<button type="button" data-act="${esc(action)}" class="${cls}" ${attr}>${symbol ? icon(symbol) : ""}${esc(tr(label))}</button>`;
const ib = (act, k, title, cls = "icon") =>
  a(
    act,
    "",
    k,
    cls,
    `title="${esc(tr(title))}" aria-label="${esc(tr(title))}"`,
  );
const draw = () => lucide.createIcons({ attrs: { "stroke-width": 1.8 } });
const num = (n) =>
  n == null
    ? "—"
    : Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(n);
function bytes(v) {
  if (v == null) return "—";
  const m = data.settings.units == "GB" ? 1000 : 1024,
    l = v >= m ** 4;
  return `<bdi>${num(v / m ** (l ? 4 : 3))} ${l ? (m == 1000 ? "TB" : "TiB") : data.settings.units}</bdi>`;
}
function date(v, timeOnly = false) {
  return !v
    ? "—"
    : `<bdi>${new Date(v * 1000).toLocaleString(lang == "ar" ? "ar-IQ" : "en-GB", { timeZone: data.settings.timezone, ...(timeOnly ? {} : { month: "short", day: "numeric", year: "numeric" }), hour: "2-digit", minute: "2-digit", hour12: false })}</bdi>`;
}
function age(d) {
  return d.at
    ? num(Math.max(0, Math.floor((Date.now() / 1000 - d.at) / 60))) +
        " " +
        (lang == "ar" ? "د" : "min")
    : "—";
}
function status(k) {
  let level = [
    "online",
    "healthy",
    "current",
    "working",
    "completed",
    "resolved",
    "enabled",
  ].includes(k)
    ? "good"
    : [
          "auth",
          "offline",
          "faulty",
          "critical",
          "timeout",
          "missing",
          "certificate",
          "connection",
        ].includes(k)
      ? "bad"
      : ["stale", "partial", "warning", "abnormal", "denied"].includes(k)
        ? "warn"
        : "neutral";
  return `<span class="badge ${level}">${esc(tr(k || "unknown"))}</span>`;
}
const value = (x, k) =>
  ["total", "used", "free", "physical", "daily_growth"].includes(k)
    ? bytes(x)
    : ["at", "attempt", "oldest", "latest", "seen", "resolved"].includes(k)
      ? date(x)
      : x == null
        ? "—"
        : k == "pct"
          ? num(x) + "%"
          : typeof x == "boolean" && k == "loop"
            ? tr(x ? "yes" : "no")
            : typeof x == "boolean" && k == "enabled"
              ? status(x ? "enabled" : "disabled")
              : typeof x == "boolean"
                ? status(
                    x
                      ? k == "online"
                        ? "online"
                        : "recording"
                      : k == "online"
                        ? "offline"
                        : "stopped",
                  )
                : typeof x == "number"
                  ? num(x)
                  : [
                        "status",
                        "health",
                        "freshness",
                        "overwrite",
                        "scope",
                        "severity",
                      ].includes(k)
                    ? status(x)
                    : esc(x);
function pct(s, limits) {
  if (s.pct == null) return "—";
  let color =
    s.overwrite != "off"
      ? "teal"
      : s.pct >= limits[2]
        ? "red"
        : s.pct >= limits[1]
          ? "orange"
          : s.pct >= limits[0]
            ? "yellow"
            : "green";
  return `<div class="meter"><div><span style="width:${s.pct}%;background:var(--${color})"></span></div>${num(s.pct)}%</div>`;
}
function table(headers, rows, cls = "") {
  return `<div class="scroll ${cls}"><table><thead><tr>${headers.map((k) => `<th>${tr(k)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((x) => `<td>${x ?? "—"}</td>`).join("")}</tr>`).join("")}</tbody></table>${rows.length ? "" : empty()}</div>`;
}
const empty = () => `<div class="empty">${icon("inbox")}${tr("empty")}</div>`;
const section = (title, body, extra = "") =>
  `<section class="panel">${title ? `<div class="bar"><h2>${esc(tr(title))}</h2>${extra}</div>` : ""}${body}</section>`;
const kv = (x, keys) =>
  `<dl>${keys.map((k) => `<div><dt>${tr(k)}</dt><dd>${value(x[k], k)}</dd></div>`).join("")}</dl>`;
function options(items, current) {
  return items
    .map((item) => {
      const [v, l] = Array.isArray(item) ? item : [item, tr(item)];
      return `<option value="${esc(v)}" ${String(v) == String(current) ? "selected" : ""}>${esc(l)}</option>`;
    })
    .join("");
}
const select = (key, items, current, label = key) =>
  `<select data-change="${key}" aria-label="${esc(tr(label))}">${options(items, current)}</select>`;
function toast(msg) {
  clearTimeout(toastTimer);
  $("#toast").textContent = msg;
  $("#toast").classList.add("visible");
  toastTimer = setTimeout(() => $("#toast").classList.remove("visible"), 4700);
}
async function api(path, body) {
  const res = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-MEUC": "1",
            "X-CSRF": data?.csrf || "",
          },
          body: JSON.stringify(body),
        },
  );
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status == 401 && data) {
      location.reload();
      return;
    }
    throw new Error(
      tr(json.detail || "internal") +
        (json.fields?.length ? " · " + json.fields.map(tr).join(", ") : ""),
    );
  }
  return json;
}
async function load() {
  data = await api("state");
  if (data.job.state == "running") poll();
  return data;
}
function go(page, id = 0, tab = "overview") {
  query = "";
  filters = {};
  selected.clear();
  compare = [];
  deviceId = +id;
  view = page;
  mode = tab;
  location.hash = [page, id, tab].join("/");
  render();
}
function prefs() {
  root.dir = lang == "ar" ? "rtl" : "ltr";
  root.lang = lang;
  root.dataset.theme = theme;
}
const toggles = () =>
  a("lang", lang == "ar" ? "English" : "العربية", "languages", "ghost") +
  ib("theme", theme == "dark" ? "sun" : "moon", "theme");
const brand = () =>
  `<div class="brand"><img src="/static/mark.svg" width="40" alt=""><div><b dir="ltr">NVR Watch</b><small>${tr("title")}</small></div></div>`;
function auth() {
  prefs();
  app.innerHTML = `<main class="login"><div class="splash">${brand()}<div class="art"><img src="/static/rack.svg" alt=""></div><div class="splash-foot">${icon("shield-check")} ${tr("secure")}</div></div>
<div class="sign"><div class="tools">${toggles()}</div><form id="auth"><div class="small-brand">${brand()}</div><div class="lock">${icon(setup ? "user-round-plus" : "lock-keyhole")}</div><h1>${tr(setup ? "first" : "welcome")}</h1><p>${tr(setup ? "firstHint" : "loginHint")}</p>
<label>${tr("username")}<input required name="name" autocomplete="username" minlength="2" maxlength="64" autofocus></label>
<label>${tr("password")}<input type="password" name="password" required autocomplete="${setup ? "new" : "current"}-password" minlength="${setup ? 12 : 1}"></label>
${setup ? `<small>${tr("weak")}</small><label>${tr("confirm")}<input required type="password" name="confirm" autocomplete="new-password"></label>` : ""}
<div class="error" role="alert"></div><button class="primary">${tr(setup ? "setup" : "login")}${icon(lang == "ar" ? "arrow-left" : "arrow-right")}</button>
</form><div class="sign-foot">${icon("monitor")} ${tr("local")} · ${esc(document.body.dataset.name)}</div></div></main>`;
  draw();
}
function shell() {
  const unread = data.alerts.filter(
    (x) => !x.ack && !x.resolved && !x.archived,
  ).length;
  app.innerHTML = `<aside>${brand()}<nav>${Object.entries(pages)
    .filter(([k]) => data.admin || k != "admin")
    .map(
      ([k, list]) =>
        `<h3>${tr(k)}</h3>${list.map((p) => a("nav:" + p, p, p, view == p ? "active" : "")).join("")}`,
    )
    .join("")}</nav>
<div class="profile"><span class="avatar">${esc(data.user.slice(0, 2).toUpperCase())}</span><div><b>${esc(data.user)}</b><small>${tr(data.admin ? "ADMIN" : "VIEWER")}</small></div>${ib("logout", "log-out", "logout")}</div></aside>
<div class="workspace"><header>${ib("menu", "panel-left", "monitor")}<b>${esc(data.settings.university)}</b><span class="crumb"> / </span>${tr(view)}<div class="tools">${toggles()}<div class="bell">${ib("nav:alerts", "alerts", "alerts")}${unread ? `<sup>${unread}</sup>` : ""}</div></div></header><main id="main"></main></div>`;
}
function title(k, buttons = "", note = "") {
  return `<div class="heading"><div><h1>${esc(tr(k))}</h1>${note ? `<p>${note}</p>` : ""}</div><div class="actions">${buttons}</div></div>`;
}
const refreshButtons = () =>
  data.admin
    ? a("device:0", "add", "plus") +
      a(
        "refresh:all",
        "refreshAll",
        "refresh-cw",
        "primary",
        data.job.state == "running" ? "disabled" : "",
      )
    : "";
function job() {
  const j = data.job;
  if (!j.id) return "";
  const running = j.state == "running";
  return `<details class="job" ${running ? "open" : ""}><summary>${tr(running ? "running" : "progress")} · ${j.items.length}/${j.total} · ${running ? j.total - j.items.length + " " + tr("left") : tr(j.state)} ${running ? `<progress max="${j.total}" value="${j.items.length}"></progress>` : ""}</summary>
${running && data.admin ? a("cancel", "cancelJob", "x") : ""}${j.items.map((x) => `<span>${esc(x.name)} ${status(x.outcome)}</span>`).join("")}</details>`;
}
function poll() {
  if (polling) return;
  polling = setInterval(async () => {
    try {
      data.job = await api("job");
      if (data.job.state != "running") {
        clearInterval(polling);
        polling = null;
        await load();
        render();
        toast(tr(data.job.state));
      } else if ($("#job")) {
        $("#job").innerHTML = job();
        draw();
      }
    } catch (e) {
      clearInterval(polling);
      polling = null;
      toast(e.message);
    }
  }, 850);
}
