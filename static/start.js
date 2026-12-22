function render() {
  prefs();
  if (!data) return auth();
  charts.forEach((c) => c.destroy());
  charts = [];
  if (
    !Object.values(pages).flat().includes(view) ||
    (!data.admin && pages.admin.includes(view))
  )
    view = "dashboard";
  shell();
  const main = $("#main"),
    d = data.devices.find((x) => x.id == deviceId);
  main.innerHTML =
    `<div id="job">${job()}</div>` +
    (d
      ? details(d)
      : ["dashboard", "devices"].includes(view)
        ? dashboard()
        : view == "settings"
          ? settingsPage()
          : view == "analytics"
            ? title(view) + analytics()
            : view == "alerts"
              ? title(view) + alertView()
              : ["storage", "disks", "cameras", "retention"].includes(view)
                ? title(view) + measurements(view, data.devices)
                : '<div id="extra" class="skeleton"></div>');
  if ($("#extra")) extra(view, $("#extra")).catch((e) => toast(e.message));
  if ($("#plots")) plots().catch((e) => toast(e.message));
  draw();
}
function route() {
  const [p, id, tab] = location.hash.slice(1).split("/");
  view = p || "dashboard";
  deviceId = +id || 0;
  mode = tab || "overview";
  render();
}
window.onhashchange = route;
function redraw() {
  if ($("#rows")) {
    $("#rows").innerHTML = deviceRows();
    draw();
  } else render();
}
function error(e, f) {
  const el = f?.querySelector(".error");
  if (el) el.textContent = e.message;
  else toast(e.message);
}
document.addEventListener("input", (e) => {
  if (e.target.id == "query") {
    query = e.target.value;
    redraw();
  }
});
document.addEventListener("change", (e) => {
  const t = e.target,
    k = t.dataset.change;
  const report = t.closest("#report");
  if (report) {
    report.querySelector(".error").textContent = "";
    report.querySelector(".download-status").textContent = "";
    if (t.name === "kind") {
      report.querySelector(".period-picker").hidden = t.value !== "consumption";
    }
  }
  if (t.name == "protocol")
    t.form.elements.port.value = t.value == "https" ? 443 : 80;
  if (t.dataset.id) {
    const i = +t.dataset.id;
    t.checked ? selected.add(i) : selected.delete(i);
    $("#selected").disabled = !selected.size;
  }
  if (!k) return;
  if (k == "sort") order = t.value;
  else if (k == "period") {
    period = t.value;
    if (t.closest("#report")) {
      t.closest(".filters").innerHTML = dateControls();
      return;
    }
  } else if (["from", "to"].includes(k)) {
    range[k] = t.value;
    if (t.closest("#report")) return;
  } else if (k == "compare")
    compare = Array.from(t.selectedOptions, (x) => +x.value);
  else filters[k] = t.value;
  redraw();
});
async function action(btn) {
  const [k, id] = btn.dataset.act.split(":");
  switch (k) {
    case "menu":
      document.body.classList.toggle("menu");
      return;
    case "lang":
      lang = localStorage.lang = lang == "ar" ? "en" : "ar";
      return render();
    case "theme":
      theme = localStorage.theme = theme == "dark" ? "light" : "dark";
      return render();
    case "logout":
      await api("logout", {});
      location.href = "/";
      return;
    case "nav":
      document.body.classList.remove("menu");
      return go(id);
    case "details":
    case "history":
      return go("devices", id, k == "history" ? "analytics" : "overview");
    case "tab":
      return go("devices", deviceId, id);
    case "device":
      return deviceForm(id);
    case "user":
      return userForm(id);
    case "ranges":
      settingsTab = "network";
      return go("settings");
    case "settingsTab":
      settingsTab = id;
      document
        .querySelectorAll("[data-part]")
        .forEach((x) => (x.hidden = x.dataset.part != id));
      document
        .querySelectorAll("#config .tabs button")
        .forEach((x) => x.classList.toggle("active", x == btn));
      return;
    case "close":
      dlg.close();
      return;
    case "try":
    case "test": {
      let body = null;
      if (k == "try") {
        const f = $("#deviceForm");
        if (!f.reportValidity()) return;
        body = collect(f);
      }
      const x = await api("test?id=" + id, body);
      const markup =
        status(x.outcome) +
        diagnostics(x) +
        kv(x.summary || {}, ["total", "used", "free", "count", "camera_count"]);
      if (k == "try") {
        $("#testresult").innerHTML = markup;
        $("#testresult").scrollIntoView();
      } else modal("test", markup);
      return;
    }
    case "remove":
      return modal(
        "remove",
        `<p>${tr("removeHint")}</p><div class="footer actions">${a("close", "cancel")}${a("archive:" + id, "archive")}${a("purge:" + id, "purge", "trash-2", "danger")}</div>`,
      );
    case "archive":
    case "purge":
      await api("remove/" + id + "?purge=" + (k == "purge"), {});
      dlg.close();
      await load();
      return go("devices");
    case "refresh":
      await api(
        "refresh",
        id == "all" ? null : id == "selected" ? [...selected] : [+id],
      );
      selected.clear();
      await load();
      return render();
    case "cancel":
      await api("cancel", {});
      return;
    case "ack":
      await api("ack/" + id, {});
      await load();
      return render();
    case "export":
      return modal("export", exportForm(id));
    case "table":
    case "cards":
      card = k == "cards";
      return render();
    case "reverse":
      reverse = !reverse;
      return redraw();
  }
}
document.addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-act]");
  if (!btn) return;
  btn.disabled = true;
  btn.setAttribute("aria-busy", "true");
  try {
    await action(btn);
  } catch (err) {
    error(err, btn.form);
  } finally {
    btn.disabled = false;
    btn.removeAttribute("aria-busy");
  }
});
async function exportReport(form, fields) {
  const { kind, fmt, lang: language, deviceId } = fields;
  const status = form.querySelector(".download-status");
  status.textContent = "";
  if (!/^\d+$/.test(deviceId) || (kind === "individual" && deviceId === "0"))
    throw Error(tr("selectRecorder"));
  const args = new URLSearchParams({ id: deviceId, lang: language });
  if (kind === "consumption") {
    const [start, end] = dates();
    if (!Number.isFinite(start) || !Number.isFinite(end) || start > end)
      throw Error(tr("invalidRange"));
    args.set("start", start);
    args.set("end", end);
  }
  const url = `/api/export/${encodeURIComponent(kind)}/${encodeURIComponent(fmt)}?${args}`;
  const response = await fetch(url);
  if (response.status === 401) throw Error(tr("expired"));
  if (response.status === 403) throw Error(tr("denied"));
  if (!response.ok) throw Error(tr("exportFailed"));
  const blob = await response.blob();
  const expected =
    fmt === "pdf"
      ? "application/pdf"
      : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  if (!blob.size || !blob.type.startsWith(expected))
    throw Error(tr("exportFailed"));
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `NVR-Watch-${kind}-${language}.${fmt}`;
  link.hidden = true;
  form.append(link);
  try {
    link.click();
    status.textContent = tr("downloadStarted") + " · " + link.download;
  } finally {
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
}

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target,
    // Form controls can shadow properties such as HTMLFormElement.id.
    formId = f.getAttribute("id"),
    x = collect(f),
    button = e.submitter || f.querySelector(".primary");
  if (!button || button.disabled) return;
  const message = f.querySelector(".error");
  if (message) message.textContent = "";
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  try {
    if (formId === "auth") {
      if (setup && x.confirm != x.password) throw Error(tr("match"));
      delete x.confirm;
      await api("auth/" + (setup ? "setup" : "login"), x);
      await load();
      route();
      return;
    }
    if (formId === "report") {
      await exportReport(f, x);
      return;
    }
    if (formId === "config") {
      const file = f.elements.logo.files[0];
      if (file && file.size > 220000) throw Error(tr("logo") + " < 220 KB");
      x.logo = file
        ? await new Promise((ok, fail) => {
            const reader = new FileReader();
            reader.onload = () => ok(reader.result.split(",")[1]);
            reader.onerror = fail;
            reader.readAsDataURL(file);
          })
        : x.clearLogo
          ? ""
          : data.settings.logo;
      delete x.clearLogo;
      await api("settings", x);
    } else if (formId === "userForm" || formId === "deviceForm") {
      if (!/^\d+$/.test(f.dataset.record)) throw Error(tr("invalid"));
      const saved = await api(
        (formId === "userForm" ? "users" : "device") +
          "?id=" +
          f.dataset.record,
        x,
      );
      if (formId === "deviceForm" && deviceId && saved.id != deviceId) {
        deviceId = saved.id;
        location.hash = "devices/" + deviceId + "/overview";
      }
    } else throw Error(tr("invalid"));
    dlg.close();
    await load();
    render();
    toast(tr("saved"));
  } catch (err) {
    error(err, f);
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
});
dlg.addEventListener("close", () => dlg.replaceChildren());
document.addEventListener("keydown", (e) => {
  if (e.key == "Escape") document.body.classList.remove("menu");
});
setInterval(() => {
  if (
    data &&
    !dlg.open &&
    !document.hidden &&
    !$("#config") &&
    !$("#report") &&
    !document.activeElement.matches("input,textarea,select")
  )
    load()
      .then(() => {
        if (!dlg.open && !$("#config") && !$("#report")) render();
      })
      .catch(() => {});
}, 60000);
if (document.body.dataset.session == "yes") load().then(route).catch(auth);
else auth();
