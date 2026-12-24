/**
 * NFR-02: how fast the pages are on a 20 Mbps line, with the files already in the browser's cache.
 * First view within 1.5 s, ready to use within 2.5 s, the next page within 1 s.
 *
 *   npm run build, stop the website, start the API with the demo data on port 8100, then: npm run load-time
 *   API_URL, LOGIN and PASSWORD name another server or person.
 */
import { browser, serve } from "./app.mjs";

const { API_URL = "http://127.0.0.1:8100", LOGIN = "seller@tonle.test", PASSWORD = "Seller@2026!", WORKSPACE = "tonle" } = process.env;
const LIMITS = { view: 1500, ready: 2500, next: 1000 };
const ROUNDS = 5;
const PAGES = ["/", "/accounts", "/opportunities", "/quotes", "/tasks"];
const median = (all) => [...all].sort((a, b) => a - b)[Math.floor(all.length / 2)];

const app = await serve({ BACKEND_INTERNAL_URL: API_URL }, 3100); // the API accepts sessions from this address only
const chrome = await browser();
let bad = 0;
try {
  const page = await chrome.newPage({ viewport: { width: 1366, height: 768 } });
  page.setDefaultTimeout(15_000);
  const line = await page.context().newCDPSession(page);
  await line.send("Network.enable");
  // 20 Mbps both ways and 40 ms there and back
  await line.send("Network.emulateNetworkConditions", { offline: false, latency: 40, downloadThroughput: 2_500_000, uploadThroughput: 2_500_000 });
  await page.goto(`${app.url}/login`);
  const fields = page.locator("form input");
  await fields.nth(0).fill(WORKSPACE);
  await fields.nth(1).fill(LOGIN);
  await fields.nth(2).fill(PASSWORD);
  await page.locator("form button[type=submit]").click();
  await page.waitForURL(`${app.url}/`);

  /** Ready: the records are on the screen, so every button works. */
  const shown = (path) => page.waitForSelector(path === "/" ? "main a .tabular-nums, main a [data-slot], main a" : "main tbody tr", { state: "visible" });
  const report = (what, all, limit) => {
    const m = Math.round(median(all));
    if (m > limit) bad++;
    console.log(`${what.padEnd(34)} ${String(m).padStart(5)} ms   limit ${limit} ms   ${m > limit ? "TOO SLOW" : "ok"}`);
  };
  for (const path of PAGES) {
    const view = [], ready = [];
    for (let i = 0; i <= ROUNDS; i++) {
      const from = Date.now();
      await page.goto(app.url + path, { waitUntil: "commit" });
      await shown(path);
      const done = Date.now() - from;
      const first = await page.evaluate(() => new Promise((ok) => new PerformanceObserver((l) => l.getEntriesByName("first-contentful-paint").forEach((e) => ok(e.startTime))).observe({ type: "paint", buffered: true })));
      if (i) view.push(first), ready.push(done); // the first visit fills the cache
    }
    report(`${path}  first view`, view, LIMITS.view);
    report(`${path}  ready`, ready, LIMITS.ready);
  }
  for (const [from, to] of PAGES.slice(1).map((p, i) => [PAGES.slice(1).at(i - 1), p])) {
    const next = [];
    for (let i = 0; i <= ROUNDS; i++) {
      await page.goto(app.url + from);
      await shown(from);
      const link = page.locator(`aside a[href="${to}"]`);
      const start = Date.now();
      await link.click();
      await page.waitForURL(app.url + to);
      await shown(to);
      if (i) next.push(Date.now() - start);
    }
    report(`${from} to ${to}`, next, LIMITS.next);
  }
} finally {
  await chrome.close();
  app.stop();
}
process.exitCode = bad ? 1 : 0;
