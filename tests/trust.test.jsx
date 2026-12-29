// The three promises a reader has to be able to rely on:
//   1. the first price painted is the real one,
//   2. a headline is never presented as the proven cause of a move,
//   3. the site never says where the price is going.
// Everything goes through the site's own data layer with a stand-in server,
// so these tests see exactly what a page would show.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { getAssetDetail, getNewsHistory, getOverviewAssets } from "../src/api/dashboardApi";
import AssetCard from "../src/components/AssetCard";
import AssetDetail from "../src/components/AssetDetail";
import NewsImpactHistory from "../src/components/NewsImpactHistory";
import { isPriceForecast, withoutForecasts } from "../src/utils/noForecast";

const MONDAY = "Nvidia opens lower on Monday as traders lock in gains.";
const LIKELY = "Momentum will likely push prices higher.";
const FACT = "Two Chinese firms picked Huawei chips over Nvidia's.";

const asset = {
  Asset_Symbol: "NVDA", Asset_Name: "NVIDIA",
  Current_Price: 141.85, Current_Price_Time: "2026-12-28T20:00:00",
  Change_24h_Percent: -1.05, Avg_Price_24h: 141.2, Max_Price_24h: 143.1, Min_Price_24h: 140.3,
  Market_Mood: "Cautious", Mood_Confidence: 0.6, Mood_Record_Time: "2026-12-28T20:00:00",
  Price_At_Mood: 141.85, Change_Since_Mood_Percent: 0,
  What_Is_Happening_Now: `${FACT} ${MONDAY}`, Why_Is_It_Moving: `${FACT} ${LIKELY}`,
  Short_Term_View: MONDAY, Long_Term_View: `${FACT} The stock is set to climb next year.`,
  Biggest_Risk: FACT, Biggest_Opportunity: FACT, What_To_Watch_Next: "Export rules", AI_Insight: FACT,
  Mood_Scenarios: {
    base: { text: MONDAY, trigger: "" },
    better: { text: "The stock punches through its weekly peak.", trigger: "Export limits are eased" },
    worse: { text: "Shares slide to a new low.", trigger: "A new ban is announced" }
  },
  Mood_Risks: [{ text: `${FACT} ${LIKELY}`, status: "new" }],
  Mood_Opportunities: [], Mood_Watch_Items: [],
  Mood_What_Changed: MONDAY, Mood_Case_For_Up: `Orders are strong. ${LIKELY}`, Mood_Case_For_Down: FACT
};

const headline = {
  Signal_ID: 1, Article_Title: "Sample headline", Source_Name: "Example News", Source_URL: "https://example.com/a",
  Event_Time: "2026-12-23T18:00:00", Measured_From: "2026-12-23T18:00:00", Category: "Corporate Deal",
  Sentiment: "Bullish", Importance: "High", Confidence: 0.7, Summary: FACT,
  Short_Term_View: MONDAY, Long_Term_View: LIKELY, Market_Narrative: FACT, Analyst_Summary: FACT,
  Price_At_Signal: 135, Price_1h_After: 137, Price_24h_After: 142,
  Change_1h_Percent: 1.2, Change_24h_Percent: 3.48, Raw_Change_1h_Percent: 1.5, Raw_Change_24h_Percent: 4.56,
  Benchmark_Symbol: "SOX", Benchmark_Used_1h: "SOX", Benchmark_Used_24h: "SOX",
  Threshold_1h_Percent: 1.1, Threshold_24h_Percent: 3.1, Outcome: "Confirmed", Same_Move_Headlines: 45
};

const answers = [
  [/dashboard\/overview/, [asset]],
  [/\/detail$/, asset],
  [/news-impact|weekly-highlights/, [headline]],
  [/track-record/, null]
];

beforeEach(() => {
  vi.stubGlobal("fetch", async (url) => ({
    ok: true,
    json: async () => (answers.find(([pattern]) => pattern.test(url)) || [null, {}])[1]
  }));
});
afterEach(() => vi.unstubAllGlobals());

// What the very first paint contains: no effect or animation has run yet.
const firstPaint = (element) => renderToStaticMarkup(element);
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/\s+/g, " ");
const none = () => {};

async function pages() {
  const [card] = await getOverviewAssets();
  const detail = await getAssetDetail("NVDA");
  const history = await getNewsHistory("NVDA");
  return {
    overview: firstPaint(<AssetCard asset={card} macroRows={[]} onOpen={none} onOpenNews={none} ready={false} />),
    detail: firstPaint(<AssetDetail asset={detail} macroRows={[]} onBack={none} onOpenNews={none} />),
    news: firstPaint(
      <NewsImpactHistory impactList={history.newsImpact} weeklyHighlights={history.weeklyHighlights}
        trackRecord={null} assetName="NVIDIA" symbol="NVDA" />
    )
  };
}

describe("1. the price is right from the first paint", () => {
  it.each(["overview", "detail"])("%s page", async (page) => {
    const html = (await pages())[page];
    const line = html.match(/asset-card__price-line[^>]*>(.*?)<\/div>/s)[1];
    expect(text(line).match(/\$[\d,.]+/g)).toEqual(["$141.85"]);
    expect(text(line)).toContain("1.05%");
  });
});

describe("2. a headline is not presented as the cause", () => {
  const CAUSE = /\b(?:because of this headline|this headline (?:moved|drove|caused)|actually mattered|really moved the price)\b/i;

  it("the detail page says 'after', and counts the rival headlines", async () => {
    const shown = text((await pages()).detail);
    expect(shown).toContain("biggest move this week came after this headline");
    expect(shown).toContain("45 other headlines came out in the same stretch of prices");
    expect(shown).toContain("we can't tell which of them, if any, caused the move");
    expect(shown).not.toMatch(CAUSE);
  });

  it("the news page says a move after a headline is not proof", async () => {
    const shown = text((await pages()).news);
    expect(shown).toContain("A move after a headline is not proof that the headline caused it");
    expect(shown).toContain("we can't tell which of them, if any, caused the move");
    expect(shown).not.toMatch(CAUSE);
  });

  it("when the plain and the compared move differ, both are explained", async () => {
    const shown = text((await pages()).detail);
    expect(shown).toContain("+4.56%");
    expect(shown).toContain("+3.48%");
  });
});

describe("3. no page says where the price is going", () => {
  it.each(["overview", "detail", "news"])("%s page", async (page) => {
    const shown = text((await pages())[page]);
    expect(shown).not.toContain("opens lower");
    expect(shown).not.toContain("push prices higher");
    expect(shown).not.toContain("set to climb");
    expect(shown).not.toContain("punches through");
    expect(shown).not.toContain("new low");
    // The facts around a removed sentence stay.
    expect(shown).toContain("picked Huawei chips");
  });

  it("the events that could matter are still named", async () => {
    const shown = text((await pages()).detail);
    expect(shown).toContain("Export limits are eased");
    expect(shown).toContain("A new ban is announced");
  });

  it.each([
    "Nvidia will probably open lower on Monday.",
    "The stock opens lower on Monday.",
    "Trading opens with a mild pullback as traders lock in recent gains.",
    "Bitcoin is set to climb this week.",
    "The stock will likely slide.",
    "If lawmakers pause the bill, momentum will likely push prices higher."
  ])("caught: %s", (sentence) => expect(isPriceForecast(sentence)).toBe(true));

  it.each([
    "The stock opened lower on Monday.",
    "Bitcoin fell 3% after the Fed decision.",
    "The market is closed and reopens on Monday at 9:30.",
    "Export limits will rise, a Treasury nominee signaled.",
    "Corporate treasuries buying coins will slowly shrink the supply on open markets.",
    "A steep price discount opens up if the delay rumors prove false.",
    "A new ban could hurt sales in China."
  ])("left alone: %s", (sentence) => expect(withoutForecasts(sentence)).toBe(sentence));
});
