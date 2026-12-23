/* E34 local browser acceptance test. Use a fresh trial and pass init JSON on stdin.
   node examples/e34_browser.cjs PORT NEW_DIR HELD_REVIEW_JSON FIRST_KEY REMIX_KEY
   Only candidate votes go to the independent reviewer session. No playback of answers. */
"use strict";
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");
const [port, out, held, firstKey, remixKey] = process.argv.slice(2);
const base = `http://127.0.0.1:${port}`;
const digest = bytes => crypto.createHash("sha256").update(bytes).digest("hex");
let step = "initialization";

// Check both public order bytes and the private criteria against the frozen inventory.
function fixture(key) {
  const raw = fs.readFileSync(held);
  for (const era of ["e32", "e33"]) {
    const dir = path.join(__dirname, era);
    const batch = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json")));
    if (digest(raw) !== batch.review) continue;
    const entry = batch.orders.find(x => x.key === key);
    assert(entry);
    const bytes = fs.readFileSync(path.join(dir, key + ".json"));
    assert.equal(digest(bytes), entry.sha256);
    const order = JSON.parse(bytes), allowed = JSON.parse(raw)[key];
    assert.equal(allowed.length, order.sections.length);
    return {order, allowed, hash:entry.sha256};
  }
  throw Error("unknown inventory");
}

// Recheck the downloaded bytes outside both browser sessions, before accepting.
function inspect(bytes, order, allowed) {
  const result = spawnSync("python3", ["-I", "-B", "-c", `
import json, sys
sys.path.insert(0, sys.argv[1])
from grade_papers import inspect
order, allowed = json.loads(sys.stdin.buffer.readline())
sys.exit(0 if all(inspect(sys.stdin.buffer.read(), order, allowed)) else 1)
`, path.resolve(__dirname, "..")], {
    input: Buffer.concat([Buffer.from(JSON.stringify([order, allowed]) + "\n"), bytes]),
    timeout: 10000
  });
  assert.equal(result.status, 0);
}

async function until(page, condition, arg, timeout = 15000) {
  const start = Date.now();
  while (!await page.evaluate(condition, arg)) {
    if (Date.now() - start > timeout) throw Error("condition timeout");
    await page.waitForTimeout(150);
  }
}
const stage = (page, state) => until(page, s => draft()?.status === s && !waiting, state, 125000);
async function click(page, key) {
  const selector = key === "confirm" ? "#confirm" : `[data-do="${key}"]:visible`;
  await page.locator(selector).first().click();
  await until(page, () => !waiting);
}
async function shot(page, name) {
  assert.equal(await page.locator("#token").count(), 0);
  await page.screenshot({
    path: path.join(out, name + ".png"),
    maskColor: "#dfeae6",
    mask: [page.locator(".user, #root .code, aside .box > small")]
  });
}

(async () => {
  assert(/^\d+$/.test(port));
  const keys = JSON.parse(fs.readFileSync(0, "utf8"));
  assert(keys.alice && keys.management && keys.alice !== keys.management);
  fs.mkdirSync(out, {mode:0o700});
  const settings = {};
  if (process.env.BUNDLED_CHROMIUM === "1") {
    const bundle = require("@sparticuz/chromium");
    settings.executablePath = await bundle.executablePath();
    settings.args = bundle.args.filter(a => !["--disable-web-security", "--single-process"].includes(a));
  }
  const browser = await chromium.launch(settings);
  const errors = [];
  let denied = false, downloads = 0;
  async function login(actor, role) {
    step = "login " + role;
    const page = await browser.newPage({
      viewport:{width:1440,height:1000}, locale:"ja-JP", timezoneId:"Asia/Tokyo",
      serviceWorkers:"block"
    });
    await page.route("**/*", r => new URL(r.request().url()).origin === base ? r.continue() : r.abort());
    page.on("pageerror", () => errors.push("page"));
    page.on("response", r => {
      if (r.ok() || (r.status() === 401 && r.url() === base + "/api/session")) return;
      if (denied && role === "client" && r.status() === 409 && r.url().startsWith(base + "/api/download?")) return;
      errors.push(r.status());
    });
    page.on("download", () => downloads++);
    await page.goto(base);
    await page.selectOption("#login select[name=role]", role);
    await page.fill("#token", keys[actor]);
    await page.click("#login button");
    await stage(page, "Draft");
    assert.equal(await page.evaluate(() => auth.actor), actor);
    assert.equal(await page.evaluate(() => canReview()), role === "owner");
    return page;
  }
  try {
    const client = await login("alice", "client");
    const manager = await login("management", "owner");
    const records = [];
    async function produce(sample, key, share) {
      step = sample + " order";
      await click(client, "catalog");
      await click(client, "sample:" + sample);
      await stage(client, "Draft");
      const id = await client.evaluate(() => draft().id);
      await click(client, "check");
      await stage(client, "Ready");
      assert(await client.evaluate(() => folio(draft())));
      await click(client, "go");
      const consent = client.locator("#sheet input[name=consent]");
      assert(await consent.evaluate(c => c.required && !c.checked && !c.form.checkValidity()));
      await consent.check();
      const start = Date.now();
      await click(client, "confirm");
      step = sample + " pending";
      await stage(client, "AwaitingQA");
      const pending = Date.now();
      assert(await client.evaluate(() => !("rubrics" in data) && document.querySelector("#speak textarea").disabled));
      assert.equal(await client.locator("[data-do=download]").count(), 0);
      assert(await client.locator("[data-do=cancel]").first().isEnabled());

      step = sample + " independent review";
      await click(manager, "refreshQA");
      await until(manager, () => data.rubrics?.length === 1);
      const card = await manager.evaluate(() => data.rubrics[0]);
      const {order, allowed, hash} = fixture(key);
      for (const field of ["title", "request", "sections", "sources"]) {
        assert.deepEqual(card[field], order[field]);
      }
      const inherited = Object.keys(card.fixed).length;
      assert.equal(inherited === 0, share);
      await click(manager, "rubrics");
      await click(manager, "rubric:0");
      const votes = manager.locator("#sheet select[data-section]");
      const rows = await votes.evaluateAll(nodes => nodes.map(n => ({
        section:Number(n.dataset.section), source:n.dataset.source, empty:n.required && !n.value
      })));
      const expected = [];
      for (const [i] of order.sections.entries()) {
        const fixed = card.fixed[`q${i+1}`];
        if (fixed) {
          assert(allowed[i].includes(fixed.id));
        } else {
          assert(card.offers[i].length > 0 && card.offers[i].length <= 3);
          for (const source of card.offers[i]) expected.push({section:i, source, empty:true});
        }
      }
      assert.deepEqual(rows, expected);
      assert.equal(await manager.locator("#sheet form").evaluate(f => f.checkValidity()), rows.length === 0);
      // Capture only synthetic source material and blank controls, never the votes.
      await shot(manager, sample + "-review");
      for (const [i, row] of rows.entries()) {
        await votes.nth(i).selectOption(allowed[row.section].includes(row.source) ? "yes" : "no");
      }
      await click(manager, "confirm");
      await until(manager, () => data.rubrics.length === 0);
      step = sample + " delivery";
      await stage(client, "Delivered");
      const delivered = Date.now();
      const result = await client.evaluate(() => {
        const {sha256, calls, input_tokens, output_tokens, wall_ns} = draft().runs.at(-1);
        const tokens = input_tokens + output_tokens;
        return {sha256, calls, tokens, wall_ns};
      });
      const [file] = await Promise.all([client.waitForEvent("download"), click(client, "download")]);
      const bytes = fs.readFileSync(await file.path());
      assert.equal(digest(bytes), result.sha256);
      inspect(bytes, order, allowed);

      step = sample + " acceptance";
      await click(client, "review");
      await client.fill("#sheet [name=score]", "5");
      const box = client.locator("#sheet input[name=share]");
      if (share) {
        assert(!await box.isChecked());
        await box.check();
      } else {
        assert.equal(await box.count(), 0);
      }
      await click(client, "confirm");
      await stage(client, "Accepted");
      assert.equal(await client.evaluate(() => !!draft().share), share);
      records.push({sample, order:hash, sections:order.sections.length, inherited,
        votes:rows.length, pending_ms:pending-start, delivered_ms:delivered-start,
        ...result, independent_inspection:true, accepted:true, share});
      return id;
    }
    const first = await produce("dossier", firstKey, true);
    await click(client, "new");
    await stage(client, "Draft");
    const second = await produce("remix", remixKey, false);
    assert.notEqual(first, second);
    assert.equal(downloads, 2);
    const change = async id => {
      await click(client, "thread:" + id);
      await until(client, id => draft()?.id === id && !waiting, id);
    };
    step = "withdraw consent";
    await change(first);
    await click(client, "withdraw");
    assert(await client.evaluate(() => draft().share && !draft().withdrawn));
    await click(client, "confirm");
    await until(client, () => draft().withdrawn && !draft().share);
    await shot(client, "withdrawn");
    step = "revoke dependent delivery";
    await change(second);
    assert(await client.evaluate(() => draft().invalidated));
    assert.equal(await client.locator("[data-do=download]").count(), 0);
    denied = true;
    const [blocked] = await Promise.all([
      client.waitForResponse(r => r.url().startsWith(base + "/api/download?")),
      client.evaluate(() => api("download?id="+draft().id+"&version=1",null,true).then(() => true, () => false))
    ]);
    assert.equal(blocked.status(), 409);
    await shot(client, "revoked");
    assert.equal(downloads, 2);
    step = "clear private reviewer data";
    await click(manager, "logout");
    await manager.waitForSelector("#login");
    assert(await manager.evaluate(() => !data && !auth && !document.querySelector("#sheet").childElementCount));
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(out, "summary.json"), JSON.stringify({
      orders:records, downloads, withdrawn:true, dependent_download:blocked.status(), errors
    }, null, 2) + "\n");
    console.log("E34 browser acceptance passed");
  } finally {
    await browser.close();
  }
})().catch(() => {
  // Never emit Playwright diagnostics containing field values or private criteria.
  console.error("E34 browser acceptance failed at " + step);
  process.exitCode = 1;
});
