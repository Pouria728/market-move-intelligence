// Takes the README's pictures and its short tour from the public demo, so
// they show the same dated numbers as the text and nothing a source doesn't
// allow to be republished.
//
//   npm run build:demo && npm run media        (needs Chrome and ffmpeg)
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright-core";

const PORT = 5199;
const URL = `http://127.0.0.1:${PORT}/market-move-intelligence/`;
const only = process.argv[2]; // "pictures" or "tour"

const server = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "preview", "--mode", "demo",
  "--base=/market-move-intelligence/", "--outDir", "dist-demo", "--host", "127.0.0.1", "--port", String(PORT), "--strictPort"]);
await new Promise((ready, fail) => {
  server.stdout.on("data", (text) => String(text).includes(String(PORT)) && ready());
  server.on("exit", () => fail(new Error("the demo server did not start")));
});
const browser = await chromium.launch({ channel: "chrome" });

async function open(viewport, scale) {
  const context = await browser.newContext({ viewport, deviceScaleFactor: scale, reducedMotion: "reduce", timezoneId: "Europe/Madrid" });
  const page = await context.newPage();
  await page.goto(URL);
  await page.waitForSelector(".demo-notice");
  return page;
}
const go = async (page, name) => {
  await page.locator(".main-nav button", { hasText: new RegExp(`^${name}$`) }).click();
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(500);
};
const topOf = (page, text) => page.getByText(text, { exact: false }).first()
  .evaluate((node) => Math.max(0, node.getBoundingClientRect().top + window.scrollY - 140));

async function pictures() {
  const page = await open({ width: 1280, height: 860 }, 1.5);
  const shot = async (name) => {
    await page.waitForTimeout(300);
    await page.screenshot({ path: `docs/${name}.png` });
  };
  const at = async (text) => page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), await topOf(page, text));
  await shot("screenshot-overview");
  await go(page, "NVDA");
  await shot("screenshot-detail");
  await at("The business behind the price");
  await shot("screenshot-business");
  await go(page, "News history");
  await page.getByText("Check it yourself").first().click();
  await at("The biggest price moves, and the headlines before them");
  await shot("screenshot-check-it-yourself");
  await at("AI track record");
  await shot("screenshot-track-record");
  await go(page, "How we measure");
  await at("When a move counts");
  await shot("screenshot-how-we-measure");
}

async function tour() {
  const page = await open({ width: 1280, height: 800 }, 1);
  const folder = mkdtempSync(join(tmpdir(), "tour-"));
  const list = [];
  const frame = async (seconds) => {
    const file = `${String(list.length / 2).padStart(4, "0")}.png`;
    await page.screenshot({ path: join(folder, file) });
    list.push(`file '${file}'`, `duration ${seconds}`);
  };
  const say = (text) => page.evaluate((words) => {
    let bar = document.getElementById("tour-caption");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "tour-caption";
      bar.style.cssText = "position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:9999;padding:12px 22px;" +
        "border-radius:12px;background:#f1f5fb;color:#07111f;font:600 19px Inter,sans-serif;white-space:nowrap;box-shadow:0 8px 30px #000a";
      document.body.append(bar);
    }
    bar.textContent = words;
  }, text);
  const slide = async (to) => {
    const from = await page.evaluate(() => window.scrollY);
    for (let i = 1; i <= 8; i++) {
      const eased = 1 - (1 - i / 8) ** 3;
      await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), from + (to - from) * eased);
      await frame(0.07);
    }
  };
  await say("Every headline is measured against the real price");
  await frame(4);
  await slide(await topOf(page, "Whose move was it this week?"));
  await say("Was it the news, or did the whole market move?");
  await frame(4);
  await go(page, "NVDA");
  await say("NVIDIA: how much of the week was its own move");
  await frame(4);
  await slide(await topOf(page, "The business behind the price"));
  await say("The business behind the price, from SEC filings");
  await frame(4);
  await go(page, "News history");
  await page.getByText("Check it yourself").first().click();
  await slide(await topOf(page, "Check it yourself"));
  await say("Every verdict can be redone by hand");
  await frame(4.5);
  await slide(await topOf(page, "AI track record"));
  await say("The AI is graded, and compared with a simple guess");
  await frame(4.5);
  await go(page, "How we measure");
  await say("The whole method, in plain words");
  await frame(3.5);
  list.push(list.at(-2)); // the last picture needs naming twice to keep its time
  writeFileSync(join(folder, "list.txt"), list.join("\n"));
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "concat", "-i", join(folder, "list.txt"), "-filter_complex",
    "[0:v]scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
    "-fps_mode", "passthrough", "docs/demo.gif"]);
  rmSync(folder, { recursive: true });
}

try {
  await Promise.all([only !== "tour" && pictures(), only !== "pictures" && tour()]);
} finally {
  await browser.close();
  server.removeAllListeners("exit");
  server.kill();
}
