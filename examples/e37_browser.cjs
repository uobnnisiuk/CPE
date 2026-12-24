/* E37 local browser acceptance test. Use a fresh trial and pass init JSON on stdin.
   node examples/e37_browser.cjs PORT NEW_DIR HELD_E33_REVIEW_JSON solo|joint
   Only candidate votes go to the independent reviewer session. No playback of answers. */
"use strict";
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");
const [port, out, held, mode] = process.argv.slice(2);
const base = `http://127.0.0.1:${port}`;
const digest = bytes => crypto.createHash("sha256").update(bytes).digest("hex");
let step = "initialization";

// Check both public order bytes and the private criteria against the frozen inventory.
function fixture(key) {
  const raw = fs.readFileSync(held);
  const dir = path.join(__dirname, "e33");
  const batch = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json")));
  assert.equal(digest(raw), batch.review);
  const entry = batch.orders.find(x => x.key === key);
  assert(entry);
  const bytes = fs.readFileSync(path.join(dir, key + ".json"));
  assert.equal(digest(bytes), entry.sha256);
  const order = JSON.parse(bytes), allowed = JSON.parse(raw)[key];
  assert.equal(allowed.length, order.sections.length);
  return {order, allowed, hash:entry.sha256};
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
    mask: [page.locator(".user, .code, aside .box > small, .timeline, #sheet .note:has(.code)")]
  });
}

(async () => {
  assert(/^\d+$/.test(port));
  assert(["solo", "joint"].includes(mode));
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
  let downloads = 0;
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
    async function submit(sample, key) {
      step = sample + " submission";
      await click(client, "catalog");
      await click(client, "sample:" + sample);
      await stage(client, "Draft");
      await click(client, "check");
      await stage(client, "Ready");
      const id = await client.evaluate(() => draft().id);
      await click(client, "go");
      const consent = client.locator("#sheet input[name=consent]");
      assert(await consent.evaluate(c => c.required && !c.checked && !c.form.checkValidity()));
      await consent.check();
      const start = Date.now();
      await click(client, "confirm");
      await stage(client, "AwaitingQA");
      assert(await client.evaluate(() => !("rubrics" in data || "batches" in data)
        && document.querySelector("#speak textarea").disabled));
      assert.equal(await client.locator("[data-do=download]").count(), 0);
      return {sample, key, id, start, pending_ms:Date.now()-start};
    }

    // Both orders reach their sealed candidate state before opening the held criteria.
    const first = await submit("dossier", "captions-first");
    await click(client, "new");
    await stage(client, "Draft");
    const second = await submit("remix", "captions-remix");
    assert.notEqual(first.id, second.id);
    await shot(client, "client-pending");
    step = "independent review queue";
    await click(manager, "refreshQA");
    await until(manager, () => data.rubrics?.length === 2);
    const cards = await manager.evaluate(() => data.rubrics);
    const jobs = [first,second].map(job => {
      const card = cards.find(c => c.id === job.id);
      const example = fixture(job.key);
      for (const field of ["title", "request", "sections", "sources"])
        assert.deepEqual(card[field], example.order[field]);
      assert.deepEqual(card.fixed, {});
      assert.equal(card.offers.length, card.sections.length);
      assert(card.offers.every(row => row.length >= 1 && row.length <= 3));
      return {...job, ...example, card};
    });
    const logical = jobs.reduce((n,j) => n+j.card.offers.flat().length, 0);
    const seen = {votes:0, sessions:0};
    async function vote(rows, remaining) {
      const inputs = manager.locator("#sheet select[data-source]");
      const fields = await inputs.evaluateAll(nodes => nodes.map(n => ({
        name:n.name, source:n.dataset.source, blank:n.required && !n.value
      })));
      assert.deepEqual(fields, rows.map(({name,source}) => ({name,source,blank:true})));
      const form = manager.locator("#sheet form");
      assert(!await form.evaluate(f => f.checkValidity()));
      await inputs.first().scrollIntoViewIfNeeded();
      // Public synthetic documents and unanswered controls only.
      if (!seen.sessions) await shot(manager, "owner-review");
      for (const [i, row] of rows.entries())
        await inputs.nth(i).selectOption(row.vote ? "yes" : "no");
      assert(await form.evaluate(f => f.checkValidity()));
      await click(manager, "confirm");
      await until(manager, n => data.rubrics.length === n, remaining);
      seen.votes += rows.length;
      seen.sessions++;
    }

    step = mode + " review";
    if (mode === "solo") {
      for (const [index,job] of jobs.entries()) {
        const n = await manager.evaluate(id => data.rubrics.findIndex(c => c.id === id), job.id);
        assert(n >= 0);
        const selected = await manager.evaluate(i => data.rubrics[i], n);
        assert.deepEqual(selected, job.card);
        await click(manager, "rubrics");
        await click(manager, "rubric:" + n);
        const rows = selected.offers.flatMap((row,i) => row.map((source,j) => ({
          name:`vote-${i}-${j}`, source, vote:job.allowed[i].includes(source)
        })));
        await vote(rows, 1-index);
      }
    } else {
      const groups = await manager.evaluate(() => data.batches);
      assert.equal(groups.length, 1);
      const batch = groups[0];
      const members = batch.members.map(member => {
        const job = jobs.find(j => j.id === member.id);
        const {id,rev,pin,until} = job.card;
        assert.deepEqual(member, {id,rev,pin,until});
        assert.equal(batch.request, job.order.request);
        assert.equal(batch.title, job.order.title);
        return job;
      });
      assert.equal(members.length, 2);
      assert.notEqual(members[0].id, members[1].id);
      assert.deepEqual(batch.sources, members[0].order.sources);
      // Independently reconstruct every individual offer in its original order.
      // A shared vote must be valid for *every* use, including renumbered sources.
      const expanded = members.map(j => j.card.sections.map(() => []));
      const rows = batch.checks.map((check,i) => {
        const {heading,question,source} = check;
        const canonical = batch.sources.find(s => s.id === source);
        const answers = check.uses.map(use => {
          const j = use.order-1, k = use.section-1;
          const {order,allowed} = members[j];
          assert.deepEqual(order.sections[k], {heading,question});
          assert.deepEqual(order.sources.find(s => s.id === use.source), {...canonical,id:use.source});
          expanded[j][k].push(use.source);
          return allowed[k].includes(use.source);
        });
        assert.equal(new Set(answers).size, 1);
        return {name:`group-${i}`, source, vote:answers[0]};
      });
      assert.deepEqual(expanded, members.map(j => j.card.offers));
      await click(manager, "batch:0");
      await vote(rows, 0);
    }
    step = "awaiting both releases";
    await stage(client, "Delivered");
    const records = [];
    for (const job of jobs) {
      step = job.sample + " independent download check";
      await click(client, "thread:" + job.id);
      await until(client, id => draft().id === id, job.id);
      await stage(client, "Delivered");
      const details = await client.evaluate(() => {
        const {sha256, calls, input_tokens, output_tokens, wall_ns, reused} = draft().runs.at(-1);
        return {sha256,calls,input_tokens,output_tokens,wall_ns,reused};
      });
      assert.equal(details.reused, 0);
      const [file] = await Promise.all([client.waitForEvent("download"), click(client, "download")]);
      const bytes = fs.readFileSync(await file.path());
      assert.equal(digest(bytes), details.sha256);
      inspect(bytes, job.order, job.allowed);
      step = job.sample + " acceptance without publication";
      await click(client, "review");
      await client.fill("#sheet [name=score]", "5");
      assert(!await client.locator("#sheet input[name=share]").isChecked());
      await click(client, "confirm");
      await stage(client, "Accepted");
      assert.equal(await client.evaluate(() => draft().share), false);
      records.push({sample:job.sample, order:job.hash, sections:job.order.sections.length,
        offers_sha256:digest(JSON.stringify(job.card.offers)), votes:job.card.offers.flat().length,
        pending_ms:job.pending_ms, accepted_ms:Date.now()-job.start,
        ...details, independent_inspection:true, accepted:true, share:false});
    }
    step = "check accounting";
    await shot(client, "client-accepted");
    await click(manager, "refreshQA");
    await until(manager, () => data.effort?.accepted === 2);
    const effort = await manager.evaluate(() => {
      const fields = ["runs","sessions","votes","candidate_chars","source_chars","human_sessions",
        "human_votes","human_candidate_chars","human_source_chars","group_count","negative_votes",
        "human_negative","review_wait_ms","human_wait_ms","delivered","accepted","reused",
        "calls","input_tokens","output_tokens","tools","busy_ms"];
      return Object.fromEntries(fields.map(k => [k,data.effort[k]]));
    });
    assert.equal(effort.sessions, 2);
    assert.equal(effort.delivered, 2);
    assert.equal(effort.votes, logical);
    assert.equal(effort.group_count, mode === "joint" ? 1 : 0);
    assert.equal(effort.human_votes, seen.votes);
    assert.equal(effort.human_sessions, seen.sessions);
    assert.equal(downloads, 2);
    await manager.locator("aside details > summary", {hasText:"審査実績"}).click();
    await shot(manager, "owner-effort");
    step = "clear sessions";
    for (const page of [manager,client]) {
      await click(page, "logout");
      await page.waitForSelector("#login");
      assert(await page.evaluate(() => !data && !auth && !document.querySelector("#sheet").childElementCount));
    }
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(out, "summary.json"), JSON.stringify({
      mode, orders:records, downloads, automated_input:seen, effort, errors
    }, null, 2) + "\n");
    console.log("E37 browser acceptance passed", mode);
  } finally {
    await browser.close();
  }
})().catch(() => {
  // Never emit Playwright diagnostics containing field values or private criteria.
  console.error("E37 browser acceptance failed at " + step);
  process.exitCode = 1;
});
