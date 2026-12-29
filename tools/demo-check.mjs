// Opens the built public demo the way a visitor would and checks every page:
//
//   npm run build:demo && npm run test:demo
//   npm run test:demo -- https://…          (check the published one)
//
// Fails on: a script error, a request to any other server, a part that could
// not load, restricted content on screen (price levels), a broken number, or
// a page wider than the phone.
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { chromium } from "playwright-core";

const BASE = "/market-move-intelligence/";
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".woff2": "font/woff2" };
let url = process.argv[2];
const shots = process.env.SHOTS;
let server;
if (!url) {
  server = createServer((request, response) => {
    const name = decodeURIComponent(new URL(request.url, "http://x").pathname);
    const file = join("dist-demo", name.startsWith(BASE) ? name.slice(BASE.length) || "index.html" : "missing");
    if (name.includes("..") || !existsSync(file)) return response.writeHead(404).end();
    response.writeHead(200, { "content-type": TYPES[extname(file)] || "text/plain" }).end(readFileSync(file));
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  url = `http://127.0.0.1:${server.address().port}${BASE}`;
}
if (shots) mkdirSync(shots, { recursive: true });

const PAGES = [
  ["Overview", "How often does news really move", "called right by the AI"],
  ["BTC", "Whose move was it this week?", "Fear & Greed"],
  ["NVDA", "Is the AI usually right?", "Nvidia's own forecast"],
  ["News history", "AI track record", "What kinds of news really move", "Read this headline at"],
  ["How we measure", "When a move counts", "Right now:"],
  ["About this demo", "Left out of the demo", "GitHub Pages"]
];
const problems = [];
const browser = await chromium.launch({ channel: "chrome" });
for (const [device, viewport] of [["desktop", { width: 1366, height: 900 }], ["phone", { width: 390, height: 844 }]]) {
  const page = await browser.newPage({ viewport });
  page.setDefaultTimeout(10000);
  const fail = (text) => problems.push(`${device}: ${text}`);
  page.on("pageerror", (error) => fail(`script error: ${error.message}`));
  page.on("console", (message) => message.type() === "error" && fail(`console: ${message.text()}`));
  page.on("request", (request) => {
    if (!request.url().startsWith(new URL(url).origin) && !request.url().startsWith("data:")) fail(`outside request: ${request.url()}`);
  });
  await page.goto(url);
  if (!(await page.waitForSelector(".demo-notice", { timeout: 15000 }).catch(() => null))) {
    fail("the demo did not open");
    await page.close();
    continue;
  }
  // The data is a file next to the page: results must be there almost at once,
  // with no "connecting" screen in between.
  const shownAfter = await page.evaluate(() => performance.now());
  console.log(`${device}: results on screen after ${Math.round(shownAfter)} ms`);
  if (shownAfter > 3000) fail(`results took ${Math.round(shownAfter)} ms`);
  if (/connecting to/i.test(await page.content())) fail("the opening screen is still there");
  for (const [name, ...expected] of PAGES) {
    await page.locator(".main-nav button", { hasText: new RegExp(`^${name}$`) }).click();
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(400);
    if (name === "News history") await page.getByText("Check it yourself").first().click();
    const text = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    for (const part of expected) if (!text.toLowerCase().includes(part.toLowerCase())) fail(`${name}: "${part}" is missing`);
    if (/couldn't be loaded|could not be loaded|could not load/i.test(text)) fail(`${name}: a part could not load`);
    const broken = text.match(/.{0,30}(\bNaN\b|undefined|\bnull\b|Untitled article|Unknown source|\$0\b).{0,30}/);
    if (broken) fail(`${name}: broken text "${broken[0]}"`);
    // Nvidia's sales are public SEC figures; anything else in dollars is a price.
    const price = name !== "NVDA" && text.match(/.{0,30}\$\d[\d,.]*.{0,20}/);
    if (price) fail(`${name}: a price is shown "${price[0]}"`);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 1) fail(`${name}: page is ${overflow}px too wide`);
    if (shots) await page.screenshot({ path: join(shots, `${device}-${name.replace(/\W+/g, "-")}.png`), fullPage: name !== "News history" });
  }
  await page.close();
}
await browser.close();
server?.close();
console.log(problems.length ? `Problems:\n- ${[...new Set(problems)].join("\n- ")}` : `Every demo page is fine (${url})`);
process.exit(problems.length ? 1 : 0);
