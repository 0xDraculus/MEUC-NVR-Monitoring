function totals() {
  const enabled = data.devices.filter((d) => d.enabled),
    fresh = enabled.filter((d) => ["current", "partial"].includes(d.freshness)),
    checked = enabled.filter(
      (d) => d.attempt && data.now - d.attempt <= data.settings.stale * 3600,
    ),
    alerts = data.alerts.filter((x) => !x.archived && !x.resolved);
  function sum(key, subset = fresh) {
    const rows = subset.filter((d) => d.summary[key] != null);
    return [
      rows.length ? rows.reduce((v, d) => v + d.summary[key], 0) : null,
      rows.length,
    ];
  }
  const [total, n] = sum("total"),
    [used] = sum("used"),
    [free] = sum("free"),
    p = total ? (100 * used) / total : null;
  const count = (states) =>
    checked.length
      ? checked.filter((x) => states.includes(x.status)).length
      : null;
  const line = (k, x, c) =>
    `<div class="statline"><span>${tr(k)} ${c != null ? `<small title="${tr("contrib")}">(${c} NVR)</small>` : ""}</span><b>${num(x)}</b></div>`;
  const tile = (k, ico, val, sub, n, cls) =>
    `<article class="panel metric ${cls}"><div class="flex items-center justify-between"><b>${tr(k)}</b>${icon(ico)}</div><strong>${num(val)}</strong><small>${n} ${tr("contrib")}</small>${sub}</article>`;
  const issues = (level) => alerts.filter((x) => x.severity == level);
  return `<div class="metrics"><article class="capacity"><div class="flex items-center gap-2">${icon("database")}<b>${tr("summary")}</b></div><div class="total">${bytes(total)}</div><small>${n} / ${data.devices.length} ${tr("contrib")}</small><div class="track"><div style="width:${p ?? 0}%"></div></div><div class="flex justify-between"><span>${tr("used")} · ${bytes(used)}</span><b>${num(p)}${p == null ? "" : "%"}</b></div><div>${tr("free")} · ${bytes(free)}</div></article>
${tile("registered", "devices", data.devices.length, line("online", count(["online", "partial"]), checked.length) + line("offline", count(["offline", "timeout"]), checked.length) + line("auth", count(["auth"]), checked.length), data.devices.length, "")}
${tile("count", "disks", sum("count")[0], line("healthy", ...sum("healthy")) + line("faulty", ...sum("faulty")), sum("count")[1], "blue")}
${tile("cameras", "cameras", sum("camera_count")[0], line("online", ...sum("online")) + line("offline", ...sum("offline")) + line("recording", ...sum("recording")), sum("camera_count")[1], "")}
${tile("active", "bell-ring", alerts.length, ["critical", "warning", "info"].map((k) => line(k, issues(k).length, new Set(issues(k).map((x) => x.device_id)).size)).join(""), new Set(alerts.map((x) => x.device_id)).size, "amber")}</div>`;
}
function tools() {
  const values = (k) =>
    [...new Set(data.devices.map((d) => d[k]).filter(Boolean))].sort();
  return `<div class="filters"><label class="search">${icon("search")}<input id="query" value="${esc(query)}" placeholder="${tr("search")}" aria-label="${tr("search")}"></label>
${["status", "building", "department"].map((k) => select(k, [["", tr(k)], ...values(k).map((x) => [x, k == "status" ? tr(x) : x])], filters[k])).join("")}
${select("sort", ["name", "free", "pct", "status", "location", "building", "department", "at"], order)}${ib("reverse", reverse ? "arrow-down-wide-narrow" : "arrow-up-narrow-wide", "sort")}
<div class="segments">${ib("table", "list", "table", card ? "icon" : "icon active")}${ib("cards", "layout-grid", "cards", card ? "icon active" : "icon")}</div></div>`;
}
function rows() {
  const val = (d) => d[order] ?? d.summary[order];
  return data.devices
    .filter(
      (d) =>
        [d.name, d.ip, d.building, d.department, d.location, d.info.model]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase()) &&
        Object.keys(filters).every((k) => !filters[k] || filters[k] == d[k]),
    )
    .sort((a, b) => {
      let x = val(a),
        y = val(b);
      return x == null
        ? 1
        : y == null
          ? -1
          : (reverse ? -1 : 1) *
            (typeof x == "string" ? x.localeCompare(y) : x - y);
    });
}
function rowActions(d) {
  return `<div class="row-actions">${ib("details:" + d.id, "eye", "details")}${data.admin ? ib("refresh:" + d.id, "refresh-cw", "refresh") + ib("device:" + d.id, "pencil", "edit") + ib("test:" + d.id, "plug", "test") : ""}${ib("history:" + d.id, "history", "history")}${ib("export:" + d.id, "file-down", "export")}</div>`;
}
const label = (d) =>
  `<div class="device">${icon("server")}<div>${a("details:" + d.id, d.name, "", "link")}<small><bdi>${esc(d.ip)}</bdi></small></div></div>`;
const check = (d) =>
  data.admin
    ? `<input type="checkbox" aria-label="${esc(d.name)}" data-id="${d.id}" ${selected.has(d.id) ? "checked" : ""} ${d.enabled ? "" : "disabled"}>`
    : "";
function deviceRows() {
  let list = rows();
  if (!data.devices.length)
    return `<div class="intro"><img src="/static/rack.svg" alt=""><div><h2>${tr("start")}</h2><p>${tr("startHint")}</p>${data.admin ? a(data.settings.ranges ? "device:0" : "ranges", data.settings.ranges ? "add" : "network", "plus", "primary") : ""}</div></div>`;
  if (!list.length) return empty();
  if (card)
    return `<div class="cards">${list.map((d) => `<article>${check(d)}${label(d)}${status(d.status)} ${status(d.freshness)}${kv({ ...d, ...d.summary }, ["building", "total", "used", "free", "at", "attempt"])}${pct(d.summary, d.limits)}${rowActions(d)}</article>`).join("")}</div>`;
  const keys = [
    "total",
    "used",
    "count",
    "healthy",
    "faulty",
    "online",
    "recording",
    "retention",
    "remaining",
    "overwrite",
    "building",
    "department",
    "model",
    "at",
    "attempt",
    "age",
    "duration",
  ];
  return table(
    [
      "",
      "device",
      "status",
      "free",
      "pct",
      "freshness",
      ...keys.map((k) => (k == "retention" ? "span" : k)),
      "action",
    ],
    list.map((d) => {
      const s = d.summary;
      return [
        check(d),
        label(d),
        status(d.status),
        bytes(s.free),
        pct(s, d.limits),
        status(d.freshness),
        ...keys.map((k) =>
          k == "age" ? age(d) : value(d[k] ?? s[k] ?? d.info[k], k),
        ),
        rowActions(d),
      ];
    }),
    "inventory",
  );
}
function dashboard() {
  const last = data.job.finished;
  return (
    title(
      view,
      refreshButtons(),
      `${status(data.settings.automatic ? "automatic" : "manual")} · ${tr("last")} ${last ? date(last) : tr("never")}`,
    ) +
    (view == "dashboard" ? totals() : "") +
    `<p class="hint">${icon("info")}${tr("checkHint")}</p>` +
    section(
      "devices",
      tools() + '<div id="rows">' + deviceRows() + "</div>",
      data.admin
        ? a(
            "refresh:selected",
            "selected",
            "list-checks",
            "ghost",
            'id="selected" ' + (!selected.size ? "disabled" : ""),
          )
        : "",
    )
  );
}
function measurements(page, list) {
  const isDisk = page == "disks",
    isRec = page == "retention";
  const keys = isDisk
    ? [
        "slot",
        "name",
        "kind",
        "model",
        "serialNumber",
        "total",
        "used",
        "free",
        "pct",
        "status",
        "health",
        "property",
        "group",
        "temperature",
        "smart",
      ]
    : isRec
      ? [
          "channel",
          "name",
          "loop",
          "recording",
          "oldest",
          "latest",
          "retention",
          "gaps",
        ]
      : [
          "channel",
          "name",
          "ip",
          "model",
          "online",
          "recording",
          "resolution",
          "bitrate",
          "codec",
          "oldest",
          "latest",
          "retention",
          "error",
        ];
  const summary =
    page == "storage"
      ? [
          "total",
          "physical",
          "used",
          "free",
          "pct",
          "workMode",
          "scope",
          "overwrite",
          "daily_growth",
          "remaining",
        ]
      : isDisk
        ? ["count", "healthy", "faulty"]
        : isRec
          ? [
              "retention",
              "verified",
              "recording",
              "stopped",
              "daily_growth",
              "remaining",
              "overwrite",
            ]
          : [
              "camera_count",
              "online",
              "offline",
              "recording",
              "stopped",
              "unknown_count",
            ];
  const cols = (arr) =>
    arr.map((k) => (k == "retention" ? "span" : k == "smart" ? "SMART" : k));
  return (
    `<p class="hint">${icon("info")}${tr(page == "storage" || isDisk ? "storageHint" : "coverage")}</p>` +
    section(
      page,
      table(
        ["device", "freshness", "at", ...cols(summary)],
        list.map((d) => [
          label(d),
          status(d.freshness),
          date(d.at),
          ...summary.map((k) =>
            k == "pct" ? pct(d.summary, d.limits) : value(d.summary[k], k),
          ),
        ]),
      ),
    ) +
    (page == "storage"
      ? ""
      : section(
          isDisk ? "count" : "channel",
          table(
            ["device", "freshness", "at", ...cols(keys)],
            list.flatMap((d) =>
              d[isDisk ? "disks" : "cameras"].map((x) => [
                esc(d.name),
                status(d.freshness),
                date(d.at),
                ...keys.map((k) =>
                  k == "pct"
                    ? pct({ ...x, overwrite: d.summary.overwrite }, d.limits)
                    : value(x[k], k),
                ),
              ]),
            ),
          ),
        )) +
    list
      .map((d) =>
        d.previous
          ? section(
              d.name + " · " + tr("previous"),
              kv(d.previous, ["at", "total", "used", "free", "pct"]),
            )
          : "",
      )
      .join("") +
    (list.some(
      (d) => d.summary.overwrite == "off" && d.summary.remaining == null,
    )
      ? `<p>${tr("insufficient")}</p>`
      : "")
  );
}
function diagnostics(x) {
  return (
    kv(x.info || {}, [
      "deviceName",
      "model",
      "serialNumber",
      "firmwareVersion",
      "currentDeviceTime",
      "deviceUpTime",
    ]) +
    `<p class="hint">${tr("help")}</p>` +
    table(
      ["capabilities", "status"],
      Object.entries(x.features || {}).map(([k, v]) => [
        tr(k == "search" ? "metadata" : k),
        status(v),
      ]),
    )
  );
}
const deviceOptions = () => data.devices.map((d) => [d.id, d.name]);
function details(d) {
  const tabs = [
    "overview",
    "storage",
    "disks",
    "cameras",
    "retention",
    "analytics",
    "alerts",
    "diagnostics",
    ...(data.admin ? ["settings"] : []),
  ];
  return (
    title(
      d.name,
      (data.admin
        ? a("test:" + d.id, "test", "plug") +
          a("refresh:" + d.id, "refresh", "refresh-cw", "primary")
        : "") + ib("export:" + d.id, "export", "export"),
      esc([d.ip, d.building, d.department].filter(Boolean).join(" · ")),
    ) +
    `<div class="tabs">${tabs.map((k) => a("tab:" + k, k, "", mode == k ? "active" : "")).join("")}</div>` +
    section(
      "",
      kv({ ...d, age: age(d) }, [
        "status",
        "freshness",
        "at",
        "attempt",
        "age",
        "duration",
      ]),
    ) +
    (mode == "overview"
      ? section(
          "identity",
          kv(d.info, [
            "deviceName",
            "model",
            "serialNumber",
            "firmwareVersion",
            "currentDeviceTime",
            "deviceUpTime",
          ]),
        ) +
        section(
          "summary",
          kv(d.summary, [
            "total",
            "used",
            "free",
            "pct",
            "count",
            "healthy",
            "faulty",
            "camera_count",
            "online",
            "offline",
            "recording",
            "stopped",
            "retention",
            "overwrite",
            "remaining",
          ]),
        ) +
        section("capabilities", diagnostics(d))
      : mode == "diagnostics"
        ? section(
            "diagnostics",
            diagnostics(d),
            data.admin
              ? `<a href="/api/diagnostics/${d.id}">${tr("download")}</a>`
              : "",
          )
        : mode == "settings" && data.admin
          ? section(
              "settings",
              kv(d, [
                "location",
                "floor",
                "description",
                "notes",
                "enabled",
                "timeout",
                "minimum",
                "overwrite",
              ]),
              a("device:" + d.id, "edit", "pencil") +
                a("remove:" + d.id, "remove", "trash-2", "danger"),
            )
          : mode == "alerts"
            ? alertView(d.id)
            : mode == "analytics"
              ? analytics(d.id)
              : measurements(mode, [d]))
  );
}
function alertView(id) {
  const items = data.alerts.filter(
    (x) =>
      (!id || x.device_id == id) &&
      (!filters.device || x.device_id == filters.device) &&
      (!filters.severity || x.severity == filters.severity) &&
      (!filters.date || iso(x.at) == filters.date),
  );
  return (
    `<p class="hint">${tr("checkHint")}</p><div class="filters">${select("severity", [["", tr("all")], "info", "warning", "critical"], filters.severity)}${id ? "" : select("device", [["", tr("all")], ...deviceOptions()], filters.device)}<input type="date" data-change="date" aria-label="${tr("date")}" value="${filters.date || ""}"></div>` +
    section(
      "alerts",
      table(
        ["device", "description", "severity", "time", "seen", "status"],
        items.map((x) => {
          let [k, arg] = x.key.split(":");
          return [
            esc(x.name),
            esc(tr(k) + (arg ? " · " + arg : "")),
            status(x.severity),
            date(x.at),
            date(x.seen),
            x.archived
              ? status("archived")
              : x.resolved
                ? status("resolved") + date(x.resolved)
                : x.ack
                  ? status("read")
                  : data.admin
                    ? a("ack:" + x.id, "ack", "check")
                    : "—",
          ];
        }),
      ),
    )
  );
}
function iso(t) {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: data.settings.timezone,
  }).format(new Date(t * 1000));
}
function midnight(s) {
  let t = Date.parse(s + "T00:00:00Z");
  for (let i = 0; i < 2; i++) {
    const z = new Date(t)
      .toLocaleString("sv-SE", { timeZone: data.settings.timezone })
      .replace(" ", "T");
    t += Date.parse(s + "T00:00:00Z") - Date.parse(z + "Z");
  }
  return Math.floor(t / 1000);
}
function dates() {
  const today = iso(data.now),
    custom = period == "custom";
  return [
    midnight(
      custom ? range.from || today : iso(data.now - (+period - 1) * 86400),
    ),
    midnight(custom ? range.to || today : today) + 86399,
  ];
}
function dateControls() {
  return (
    select(
      "period",
      [
        [1, tr("today")],
        ...[7, 30, 90, 365].map((v) => [v, v + " " + tr("days")]),
        "custom",
      ],
      period,
      "date",
    ) +
    (period == "custom"
      ? ["from", "to"]
          .map(
            (k) =>
              `<label>${tr(k)}<input type="date" data-change="${k}" value="${range[k] || iso(data.now)}"></label>`,
          )
          .join("")
      : "")
  );
}
function analytics(id) {
  return `<div class="filters">${dateControls()}${id ? "" : `<label>${tr("compare")}<select multiple data-change="compare">${options([...deviceOptions(), ...data.archived.map((d) => [d.id, d.name + " · " + tr("archive")])], "").replace(/value="(\d+)"/g, (s, v) => s + (compare.includes(+v) ? " selected" : ""))}</select></label>`}</div><p class="hint">${tr("sample")}</p><div class="chartgrid" id="plots" aria-busy="true"></div>`;
}
async function plots() {
  const container = $("#plots"),
    [start, end] = dates();
  const devices = [...data.devices, ...data.archived].filter((d) =>
    deviceId ? d.id == deviceId : !compare.length || compare.includes(d.id),
  );
  const results = (await api("history?start=" + start + "&end=" + end)).filter(
    (x) => devices.some((d) => d.id == x.device_id),
  );
  if (!container.isConnected) return;
  container.ariaBusy = "false";
  if (!results.length) {
    container.innerHTML = empty();
    return;
  }
  const colors = [
    "#0b9c87",
    "#548ee5",
    "#e49931",
    "#d55b60",
    "#8b69c8",
    "#328697",
  ];
  Chart.defaults.color = getComputedStyle(root).getPropertyValue("--muted");
  const divisor = data.settings.units == "GB" ? 1e9 : 2 ** 30;
  for (const key of [
    "used",
    "free",
    "daily_growth",
    "compare",
    "disks",
    "online",
    "span",
    "connectionResults",
  ]) {
    const line = ["used", "free", "daily_growth", "online"].includes(key),
      units = ["used", "free", "daily_growth", "compare"].includes(key);
    let get = (x) =>
      x[key == "span" ? "retention" : key == "compare" ? "pct" : key];
    const stats =
      key == "disks"
        ? ["healthy", "faulty"]
        : key == "connectionResults"
          ? [...new Set(results.map((x) => x.outcome))]
          : [key];
    const datasets = (line ? devices : stats).map((item, i) => {
      const values = line
        ? results
            .filter((x) => x.device_id == item.id && get(x) != null)
            .map((x) => ({ x: x.at * 1000, y: get(x) / (units ? divisor : 1) }))
        : devices.map((d) => {
            const rows = results.filter((x) => x.device_id == d.id),
              last = rows.at(-1);
            return key == "connectionResults"
              ? rows.filter((x) => x.outcome == item).length
              : !last
                ? null
                : key == "disks"
                  ? last[item]
                  : get(last);
          });
      return {
        label: line ? item.name : tr(item),
        data: values,
        borderColor: colors[i % 6],
        backgroundColor: colors[i % 6],
        borderWidth: 2,
        pointRadius: 4,
        showLine: false,
      };
    });
    const h =
      tr(key) +
      (units ? " · " + (key == "compare" ? "%" : data.settings.units) : "");
    container.insertAdjacentHTML(
      "beforeend",
      section(h, '<div class="plot"><canvas></canvas></div>'),
    );
    const ctx = container.lastElementChild.querySelector("canvas");
    ctx.setAttribute("aria-label", h);
    if (!datasets.some((d) => d.data.some((x) => x != null))) {
      ctx.parentElement.innerHTML = empty();
      continue;
    }
    charts.push(
      new Chart(ctx, {
        type: line ? "scatter" : "bar",
        data: {
          labels: line ? undefined : devices.map((d) => d.name),
          datasets,
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          locale: lang,
          plugins: {
            tooltip: {
              callbacks: {
                label: (p) =>
                  p.dataset.label +
                  " · " +
                  num(p.parsed.y) +
                  (line
                    ? " · " +
                      new Date(p.parsed.x).toLocaleString(lang, {
                        timeZone: data.settings.timezone,
                      })
                    : ""),
              },
            },
          },
          scales: {
            x: line
              ? {
                  type: "linear",
                  min: start * 1000,
                  max: end * 1000,
                  ticks: {
                    maxTicksLimit: 4,
                    callback: (t) =>
                      new Date(t).toLocaleString(lang, {
                        timeZone: data.settings.timezone,
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      }),
                  },
                }
              : {},
            y: { beginAtZero: true },
          },
        },
      }),
    );
  }
  container.insertAdjacentHTML(
    "afterend",
    section(
      "history",
      table(
        ["device", "time", "status", "used", "free", "pct", "span"],
        results
          .slice()
          .reverse()
          .map((x) => [
            esc(devices.find((d) => d.id == x.device_id).name),
            date(x.at),
            status(x.outcome),
            bytes(x.used),
            bytes(x.free),
            value(x.pct, "pct"),
            num(x.retention),
          ]),
      ),
    ),
  );
  draw();
}
