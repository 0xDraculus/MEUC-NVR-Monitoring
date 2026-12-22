// Run with a development copy of playwright-core, Edge, and the installed Python environment.
const { chromium } = require("playwright-core");
const path = require("node:path"),
  fs = require("node:fs"),
  { spawn } = require("node:child_process"),
  assert = require("node:assert/strict");
const root = path.join(__dirname, "..");
const out = fs.mkdtempSync(path.join(process.env.TEMP, "nvr-watch-ui-"));
const python =
  process.env.TEST_PYTHON || path.join(root, ".venv", "Scripts", "python.exe");
const before = process.argv.includes("--baseline");
const port = process.env.TEST_PORT || "18429";
const base = "http://127.0.0.1:" + port;
async function run() {
  const srv = spawn(
    python,
    [
      "-B",
      "-m",
      "uvicorn",
      "app.main:app",
      "--host",
      "127.0.0.1",
      "--port",
      port,
      "--no-access-log",
    ],
    {
      cwd: root,
      env: {
        ...process.env,
        MEUC_HOME: out,
        MEUC_HOST: "127.0.0.1",
        MEUC_SIMULATOR: "1",
      },
      windowsHide: true,
    },
  );
  let browser;
  try {
    await new Promise((ok, fail) => {
      const timer = setTimeout(
        () => fail(new Error("Simulator startup timed out")),
        30000,
      );
      srv.once("exit", () => {
        clearTimeout(timer);
        fail(Error("Simulator exited early"));
      });
      srv.stderr.on("data", (buf) => {
        if (String(buf).includes("Uvicorn running")) {
          clearTimeout(timer);
          ok();
        }
      });
    });
    browser = await chromium.launch({ channel: "msedge", headless: true });
    const page = await browser.newPage({
      viewport: { width: 1440, height: 920 },
      acceptDownloads: true,
    });
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on("pageerror", (err) => errors.push(String(err)));
    await page.goto(base);
    assert.equal(await page.locator("body").getAttribute("data-sim"), "yes");
    await page.fill('#auth [name="name"]', "reviewer");
    const pw = require("node:crypto").randomBytes(24).toString("hex");
    for (const key of ["password", "confirm"])
      await page.fill('#auth [name="' + key + '"]', pw);
    await page.click("#auth .primary");
    await page.waitForSelector("#rows");
    await page.evaluate(async () => {
      await api("settings", {
        ranges: "10.0.0.0/24",
        daily: false,
        backup: false,
      });
      for (const n of [1, 2, 4, 8, 9])
        await api("device", {
          name: [
            "",
            "Science Hall",
            "Library",
            "",
            "Engineering",
            "",
            "",
            "",
            "Administration",
            "Campus West",
          ][n],
          ip: "10.0.0." + n,
          username: "simulation",
          password: "training-only",
          overwrite: "off",
        });
      await api("refresh", null);
      while ((await api("job")).state == "running")
        await new Promise((ok) => setTimeout(ok, 100));
    });
    await page.reload();
    await page.waitForSelector(".inventory");
    const click = (k) =>
      page
        .locator('[data-act="' + k + '"]')
        .first()
        .click();
    if (!before && process.env.SHOTS) {
      await page.screenshot({
        path: path.join(process.env.SHOTS, "dashboard-simulator.png"),
      });
      await click("theme");
      await click("lang");
      await page.waitForTimeout(400);
      await page.screenshot({
        path: path.join(process.env.SHOTS, "dashboard-ar-simulator.png"),
      });
      await click("lang");
    }
    await click("nav:reports");
    await page.waitForSelector("#report");
    let calls = [];
    page.on("request", (r) => {
      const p = new URL(r.url());
      if (p.pathname.startsWith("/api/"))
        calls.push([r.method(), p.pathname, p.search]);
    });
    if (before) {
      await page.click("#report .primary");
      await page.waitForSelector("#report .error:not(:empty)");
      console.log(
        "Original browser submission",
        calls,
        await page.textContent("#report .error"),
      );
      assert(calls.some((r) => r[1] === "/api/device"));
      return;
    }
    assert.match(await page.title(), /NVR Watch/);
    assert.equal(await page.locator("aside .brand b").innerText(), "NVR Watch");
    async function download(kind, fmt, lang, id) {
      const f = page.locator("#report");
      await f.locator("[name=kind]").selectOption(kind);
      await f.locator("[name=fmt]").selectOption(fmt);
      await f.locator("[name=lang]").selectOption(lang);
      await f.locator("[name=deviceId]").selectOption(String(id));
      const [dl] = await Promise.all([
        page.waitForEvent("download", { timeout: 20000 }),
        f.locator("button.primary").click(),
      ]);
      assert.equal(await dl.failure(), null);
      assert(dl.suggestedFilename().startsWith("NVR-Watch-"));
      const bytes = fs.readFileSync(await dl.path());
      const head = fmt === "xlsx" ? "PK" : "%PDF-";
      assert.equal(bytes.subarray(0, head.length).toString(), head);
      assert.equal(await f.locator(".error").innerText(), "");
      const last = calls.filter((r) => r[1].startsWith("/api/export/")).at(-1);
      assert.equal(last[0], "GET");
      assert.equal(last[1], "/api/export/" + kind + "/" + fmt);
      const q = new URLSearchParams(last[2]);
      assert.equal(q.get("id"), String(id));
      assert.equal(q.get("lang"), lang);
      if (kind === "consumption") assert(+q.get("end") > +q.get("start"));
      console.log("Downloaded", dl.suggestedFilename(), bytes.length, "bytes");
    }
    await download("complete", "pdf", "en", 0);
    await download("complete", "xlsx", "ar", 0);
    await page.selectOption("#report [name=kind]", "individual");
    await page.click("#report .primary");
    await page.waitForSelector("#report .error:not(:empty)");
    await download("individual", "pdf", "ar", 1);
    await page.selectOption("#report [name=kind]", "consumption");
    await page.selectOption("#report [data-change=period]", "custom");
    await page.fill("#report [data-change=from]", "2026-01-01");
    await page.fill("#report [data-change=to]", "2026-12-31");
    await download("consumption", "xlsx", "en", 0);
    await click("lang");
    await page.waitForSelector("#report");
    await download("complete", "pdf", "ar", 0);
    await click("nav:devices");
    await click("export:1");
    assert.equal(await page.inputValue("dialog [name=deviceId]"), "1");
    await download("individual", "xlsx", "en", 1);
    await download("capacity", "pdf", "en", 1);
    assert.equal(calls.filter((r) => r[0] !== "GET").length, 0);
    assert.equal(
      calls.filter((r) => r[1].startsWith("/api/export/")).length,
      7,
    );
    assert.deepEqual(errors, []);
    console.log(
      "Seven browser downloads passed. No device or other POST requests during exports.",
    );
  } finally {
    if (browser) await browser.close();
    srv.kill();
  }
}
run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
