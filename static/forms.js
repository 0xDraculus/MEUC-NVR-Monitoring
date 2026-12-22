function field(obj, k, type = "text", label = k, required = false) {
  const val = obj[k] ?? "",
    attrs = `name="${k}" ${required ? "required" : ""}`;
  if (type == "checkbox")
    return `<label class="toggle"><input type="checkbox" ${attrs} ${val ? "checked" : ""}>${tr(label)}</label>`;
  const input = Array.isArray(type)
    ? `<select ${attrs}>${options(type, val)}</select>`
    : type == "area"
      ? `<textarea ${attrs}>${esc(val)}</textarea>`
      : `<input type="${type}" ${attrs} value="${type == "password" || type == "file" ? "" : esc(val)}" ${type == "password" ? 'autocomplete="new-password"' : ""} ${type == "file" ? 'accept="image/png"' : ""}>`;
  return `<label>${tr(label)}${input}</label>`;
}
function collect(f) {
  const obj = {};
  for (const e of f.elements)
    if (e.name && e.type != "file")
      obj[e.name] =
        e.type == "checkbox"
          ? e.checked
          : e.type == "number"
            ? e.value === ""
              ? null
              : +e.value
            : e.value;
  return obj;
}
function modal(title, body) {
  dlg.innerHTML = `<div class="bar"><h2 id="dialog-title">${esc(tr(title))}</h2>${ib("close", "x", "cancel")}</div><div class="modalcontent">${body}</div>`;
  if (!dlg.open) dlg.showModal();
  draw();
}
const submit = (extra) =>
  `<div class="error" role="alert"></div><div class="actions footer">${extra || ""}${a("close", "cancel")}<button class="primary">${icon("check")}${tr("save")}</button></div>`;
function deviceForm(id) {
  if (!data.settings.ranges) {
    settingsTab = "network";
    go("settings");
    toast(tr("range"));
    return;
  }
  let d = data.devices.find((x) => x.id == id) || {
    port: 443,
    protocol: "https",
    enabled: true,
  };
  let f = (k, t, l, r) => field(d, k, t, l, r);
  modal(
    +id ? "edit" : "add",
    `<form id="deviceForm" data-record="${id}" autocomplete="off"><div class="formgrid">${f("name", "text", "deviceName", true)}${f("ip", "text", "ip", true)}${f("protocol", ["https", "http"])}${f("port", "number", "port", true)}${f("username", "text", "username", !+id)}${f("password", "password", "password", !+id)}</div>
<p>${+id ? tr("keep") : ""}</p><div class="formgrid">${["building", "department", "floor", "location", "description", "notes"].map((k) => f(k)).join("")}${f("enabled", "checkbox")}${f("timeout", "number", tr("timeout") + " · " + tr("seconds"))}</div>
<details><summary>${tr("thresholds")} · ${tr("advanced")}</summary><div class="formgrid">${["warning", "high", "critical", "minimum"].map((k) => f(k, "number")).join("")}${f("overwrite", ["unknown", "on", "off"])}${f("scale", ["MB", "MiB"])}${f("scope", ["auto", "physical", "virtual"])}${f("mapping")}${f("ca", "area")}</div><p>${tr("storageHint")}</p></details>
<div id="testresult"></div>${submit(a("try:" + id, "test", "plug"))}</form>`,
  );
}
function userForm(id) {
  const u = data.users.find((x) => x.id == id) || {
    role: "VIEWER",
    enabled: true,
  };
  modal(
    "users",
    `<form id="userForm" data-record="${id}"><div class="formgrid">${field(u, "name", "text", "username", true)}${field(u, "password", "password", "password", !+id)}${field(u, "role", ["VIEWER", "ADMIN"])}${field(u, "enabled", "checkbox")}</div><p>${tr("weak")}</p>${submit()}</form>`,
  );
}
function settingsPage() {
  const s = data.settings,
    f = (k, t, l) => field(s, k, t, l);
  const parts = {
    general:
      f("university") +
      f("department") +
      f("timezone") +
      f("units", ["GB", "GiB"]) +
      f("language", [
        ["en", "English"],
        ["ar", "العربية"],
      ]) +
      f("theme", ["light", "dark"]) +
      f("logo", "file") +
      (s.logo
        ? `<img alt="" width="90" src="data:image/png;base64,${s.logo}">` +
          field({}, "clearLogo", "checkbox", "× " + tr("logo"))
        : ""),
    network:
      f("ranges", "area") +
      f("port", "number", "appPort") +
      f("timeout", "number", tr("timeout") + " · " + tr("seconds")) +
      f("concurrency", "number") +
      f("automatic", "checkbox") +
      f("interval", "number"),
    thresholds:
      ["warning", "high", "critical", "minimum"]
        .map((k) => f(k, "number"))
        .join("") + f("stale", "number", "staleHours"),
    reports:
      f("daily", "checkbox") +
      f("report_time", "time") +
      f("folder") +
      f("backup", "checkbox") +
      f("copies", "number") +
      f("history", "number", "historyDays"),
  };
  return (
    title("settings") +
    section(
      "",
      `<form id="config"><div class="tabs">${Object.keys(parts)
        .map((k) =>
          a("settingsTab:" + k, k, "", settingsTab == k ? "active" : ""),
        )
        .join("")}</div>${Object.entries(parts)
        .map(
          ([k, v]) =>
            `<div data-part="${k}" ${k == settingsTab ? "" : "hidden"}><div class="formgrid">${v}</div><p>${tr(k == "network" ? "range" : k == "thresholds" ? "limits" : k == "reports" ? "dailyHint" : "local")}</p></div>`,
        )
        .join(
          "",
        )}<div class="error" role="alert"></div><div class="footer"><button class="primary">${icon("check")}${tr("save")}</button></div></form>`,
    )
  );
}
function exportForm(id) {
  const kind = +id ? "individual" : "complete";
  const reports = [
    "complete",
    "individual",
    "capacity",
    "disks",
    "cameras",
    "retention",
    "offline",
    "issues",
    "consumption",
    "daily",
  ];
  return `<form id="report">
    <div class="formgrid">
      ${field({ kind }, "kind", reports, "reportType")}
      ${field({ deviceId: id }, "deviceId", [[0, tr("allDevices")], ...deviceOptions()], "device")}
      ${field(
        { lang },
        "lang",
        [
          ["en", "English"],
          ["ar", "العربية"],
        ],
        "language",
      )}
      ${field(
        {},
        "fmt",
        [
          ["pdf", "PDF"],
          ["xlsx", "Excel (.xlsx)"],
        ],
        "fileFormat",
      )}
    </div>
    <div class="period-picker" hidden><div class="filters">${dateControls()}</div></div>
    <div class="error" role="alert"></div>
    <div class="footer"><span class="download-status" role="status"></span>
      <button class="primary" type="submit">${icon("download")}${tr("export")}</button>
    </div>
  </form>`;
}
async function extra(page, container) {
  const list = await api(page);
  if (!container.isConnected) return;
  if (page == "users") {
    data.users = list;
    container.innerHTML =
      title(page, a("user:0", "newUser", "user-plus", "primary")) +
      section(
        "",
        table(
          ["username", "role", "status", ""],
          list.map((x) => [
            esc(x.name),
            tr(x.role),
            status(x.enabled ? "enabled" : "disabled"),
            ib("user:" + x.id, "pencil", "users"),
          ]),
        ),
      );
  }
  if (page == "logs")
    container.innerHTML =
      title(page) +
      section(
        "",
        table(
          ["time", "actor", "action", "target"],
          list.map((x) => [
            date(x.at),
            esc(tr(x.actor)),
            esc(tr(x.action)),
            esc(x.target),
          ]),
        ),
      );
  if (page == "reports")
    container.innerHTML =
      title(page) +
      section("export", exportForm(0)) +
      section(
        "daily",
        '<p class="hint">' +
          tr("dailyHint") +
          "</p>" +
          table(
            ["date", "language", "download"],
            list.map((x) => [
              date(x.at),
              x.language,
              `<a href="/api/daily/${x.id}">${x.format.toUpperCase()}</a>`,
            ]),
          ),
      );
  draw();
}
