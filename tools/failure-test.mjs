// Failure test: makes each API endpoint fail in turn and checks that every
// page stays honest - no crash, no blank page, nothing stuck on "loading",
// and every part that disappears is replaced by a sentence saying so.
//
// Needs the site (npm run dev, port 5173) and the backend running.
//   npm run test:failures                      # every endpoint (~30 min)
//   npm run test:failures -- stories,leverage  # only these
// Set CHROME_PATH if Chrome is not in the default Windows location.
import { chromium } from "playwright-core";

const SITE = process.env.SITE_URL || "http://127.0.0.1:5173/";
const CHROME = process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";

const ENDPOINTS = [
  "dashboard/overview", "detail", "price-history", "price-stats", "news-impact", "track-record",
  "mood-track-record", "weekly-highlights", "sentiment-index", "money-flow", "crowd-mood", "alignment",
  "news-types", "today-check", "just-happened", "fundamentals", "week-breakdown", "claim-sources", "stories",
  "neighbours", "similar", "glossary", "events/upcoming", "spillover/nvidia-to-bitcoin", "macro/latest",
  "method", "watch-followup", "leverage"
];
const PAGES = ["overview", "btc", "nvda", "news", "method"];
const NAV = { btc: "BTC", nvda: "NVDA", news: "News history", method: "How we measure" };
// The ways the site says something is missing.
const HONEST = /couldn't be loaded|could not be loaded|could not load|isn't available|isn't answering|try again/i;

function pattern(endpoint) {
  const exact = { detail: "detail", "track-record": "track-record" }[endpoint];
  if (exact) return new RegExp(`/api/assets/[^/]+/${exact}(\\?|$)`);
  return new RegExp(`/api/(assets/[^/]+/)?(news/\\d+/)?${endpoint.replace("/", "\\/")}(\\?|$)`);
}

async function snapshot(page) {
  return page.evaluate((honestSource) => {
    const honest = new RegExp(honestSource, "i");
    const root = document.getElementById("root");
    const titles = [...document.querySelectorAll(".detail-section__index, main h2, main h3")]
      .map((e) => e.innerText.trim().toLowerCase())
      .filter(Boolean);
    const lines = document.body.innerText.split("\n").map((s) => s.trim());
    return {
      blank: !root || root.children.length === 0,
      loading: document.querySelectorAll(".skeleton, .skeleton-card").length,
      titles,
      honest: lines.filter((s) => honest.test(s)).length
    };
  }, HONEST.source);
}

async function visit(page, name) {
  await page.goto(SITE);
  await page.waitForTimeout(6000);
  if (name !== "overview") {
    const button = page.locator("nav.main-nav button", { hasText: NAV[name] });
    if ((await button.count()) === 0 || (await button.isDisabled())) return { unreachable: true };
    await button.click();
    await page.waitForTimeout(8000);
  }
  return snapshot(page);
}

async function run(browser, endpoint) {
  const context = await browser.newContext({ viewport: { width: 1350, height: 900 } });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  if (endpoint) {
    await page.route(pattern(endpoint), (route) =>
      route.fulfill({ status: 500, contentType: "application/json", body: '{"detail":"failure test"}' })
    );
  }
  const result = { errors };
  for (const name of PAGES) result[name] = await visit(page, name);
  await context.close();
  return result;
}

const only = process.argv[2] ? process.argv[2].split(",") : null;
const browser = await chromium.launch({ executablePath: CHROME });
const baseline = await run(browser, null);
let failures = 0;

for (const endpoint of ENDPOINTS.filter((e) => !only || only.includes(e))) {
  const result = await run(browser, endpoint);
  const problems = [];
  if (result.errors.length) problems.push(`script errors: ${result.errors.join("; ").slice(0, 200)}`);
  for (const name of PAGES) {
    const now = result[name];
    const before = baseline[name];
    if (now.unreachable || before.unreachable) continue; // home page down: covered by the home page's own check
    if (now.blank) problems.push(`${name}: blank page`);
    if (now.loading > before.loading) problems.push(`${name}: stuck loading`);
    const gone = before.titles.filter((t) => !now.titles.includes(t));
    if (gone.length && now.honest <= before.honest) {
      problems.push(`${name}: parts disappeared without a word (${gone.slice(0, 3).join(", ")})`);
    }
  }
  if (problems.length) failures += 1;
  console.log(`${problems.length ? "FAIL" : "ok  "}  ${endpoint}${problems.length ? "\n      " + problems.join("\n      ") : ""}`);
}

await browser.close();
console.log(failures ? `\n${failures} endpoint(s) left a page dishonest.` : "\nEvery page stayed honest when each endpoint failed.");
process.exit(failures ? 1 : 0);
