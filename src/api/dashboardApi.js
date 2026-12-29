import { IS_DEMO, demoAnswer } from "../demo/demoData";
import { withoutForecasts } from "../utils/noForecast";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:5146";

const assetVisuals = {
  // Real brand colors (Bitcoin orange, NVIDIA green) rather than
  // approximated theme colors, to match the real logos shown next to them.
  BTC: {
    id: "btc",
    name: "Bitcoin",
    symbol: "BTC",
    accent: "#f7931a",
    accentSoft: "rgba(247, 147, 26, 0.16)",
    accentStrong: "#ffb84d",
    aiAccent: "#8b5cf6"
  },
  NVDA: {
    id: "nvda",
    name: "NVIDIA",
    symbol: "NVDA",
    accent: "#76b900",
    accentSoft: "rgba(118, 185, 0, 0.16)",
    accentStrong: "#a6e22e",
    aiAccent: "#60a5fa"
  }
};

const newsTagRules = [
  { pattern: /etf|inflows?|outflows?/i, label: "ETF Flows", tone: "bullish" },
  { pattern: /institution|corporate treasury|collateral/i, label: "Institutional", tone: "macro" },
  { pattern: /fed|inflation|macro|rates?|pce|cpi|yield|liquidity/i, label: "Macro", tone: "ai" },
  { pattern: /liquidation|derivative|options|funding/i, label: "Derivatives", tone: "neutral" },
  { pattern: /ai demand|gpu|hyperscaler|ai hardware|infrastructure/i, label: "AI Demand", tone: "bullish" },
  { pattern: /guidance|earnings|revenue/i, label: "Guidance", tone: "ai" },
  { pattern: /supply|dram|memory|supplier|capacity/i, label: "Supply Chain", tone: "risk" },
  { pattern: /china|export|regulation|blacklist|geopolitic|tariff/i, label: "Regulation", tone: "risk" }
];

const contextTagRules = [
  { pattern: /fed|inflation|macro|rates?|pce|cpi|liquidity/i, label: "Macro", tone: "macro" },
  { pattern: /geopolitic|china|export|regulation|blacklist|tariff/i, label: "Geopolitics", tone: "risk" },
  { pattern: /institution|adoption|corporate treasury|collateral/i, label: "Adoption", tone: "bullish" },
  { pattern: /ai|infrastructure|power|electricity|capex/i, label: "AI Infra", tone: "ai" },
  { pattern: /valuation|multiple|re-rating/i, label: "Valuation", tone: "neutral" },
  { pattern: /supply|dram|memory|supplier|capacity/i, label: "Supply Chain", tone: "risk" }
];

// A request that hangs would leave its part showing "loading" forever; after
// this long it counts as failed, so the part can say so instead.
const REQUEST_TIMEOUT_MS = 30000;
// A part the page can do without waits less, so it can't hold the page up.
const OPTIONAL_TIMEOUT_MS = 15000;

async function fetchJson(path, { timeoutMs = REQUEST_TIMEOUT_MS } = {}) {
  if (IS_DEMO) {
    return demoAnswer(path);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { signal: controller.signal });
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error(`API request timed out after ${timeoutMs / 1000}s: ${path}`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    throw new Error(`API request failed: ${response.status} ${response.statusText}`);
  }

  return response.json();
}

// A piece a page can do without. If it fails, the page still loads; the
// piece's name goes into `missing` so the page can say it couldn't be
// loaded - rather than the whole page failing, or the piece pretending
// there is nothing to show.
async function optionalPart(name, request, missing) {
  try {
    return await request;
  } catch (error) {
    console.error(`${name} API error:`, error);
    missing.push(name);
    return null;
  }
}

function unwrapCollection(payload) {
  if (Array.isArray(payload)) {
    return payload;
  }

  if (Array.isArray(payload?.value)) {
    return payload.value;
  }

  return [];
}

function toNumber(value, fallback = 0) {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : fallback;
}

function toNullableNumber(value) {
  // Number(null) is 0 in JS, not NaN - so null/undefined must be checked
  // explicitly first, or a genuinely "not available yet" value silently
  // becomes a fake zero instead of staying null.
  if (value === null || value === undefined) {
    return null;
  }

  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : null;
}

function toConfidencePercent(value) {
  const numericValue = toNumber(value, 0);

  if (numericValue <= 1) {
    return Math.round(numericValue * 100);
  }

  if (numericValue <= 10) {
    return Math.round(numericValue * 10);
  }

  return Math.max(0, Math.min(100, Math.round(numericValue)));
}

function formatRelativeTime(value) {
  const timestamp = Date.parse(value);

  if (!Number.isFinite(timestamp)) {
    return "Recent";
  }

  // A snapshot doesn't move on: "3h ago" would be wrong an hour later.
  if (IS_DEMO) {
    return formatEventDateTime(value);
  }

  const diffMinutes = Math.round((Date.now() - timestamp) / 60000);

  if (diffMinutes < 1) {
    return "Just now";
  }

  if (diffMinutes < 60) {
    return `${diffMinutes}m ago`;
  }

  const diffHours = Math.round(diffMinutes / 60);

  if (diffHours < 24) {
    return `${diffHours}h ago`;
  }

  const diffDays = Math.round(diffHours / 24);

  if (diffDays === 1) {
    return "Yesterday";
  }

  if (diffDays < 7) {
    return `${diffDays}d ago`;
  }

  return formatEventDateTime(value);
}

function formatEventDateTime(value) {
  const timestamp = Date.parse(value);

  if (!Number.isFinite(timestamp)) {
    return "Recent";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "2-digit",
    hour: "numeric",
    minute: "2-digit"
  }).format(new Date(timestamp));
}

// A period after these is not the end of a sentence ("U.S. rules", "Dec. 11").
const NOT_A_SENTENCE_END = /\b(?:U\.S|U\.K|E\.U|Inc|Corp|Co|Ltd|Mr|Ms|Dr|St|vs|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|Mon|Tue|Wed|Thu|Fri|Sat|Sun)\.$/i;

// One bullet per sentence. Splitting on commas too used to cut dates and
// lists in half ("...on Fri" / "Dec 11.").
function splitTextToPoints(text, maxItems = 4) {
  if (!text) {
    return [];
  }

  const pieces = String(text).replace(/\s+/g, " ").trim().split(/(?<=[.;|])\s+/);
  const sentences = [];
  pieces.forEach((piece) => {
    const previous = sentences[sentences.length - 1];
    if (previous && (NOT_A_SENTENCE_END.test(previous) || /^[a-z]/.test(piece))) {
      sentences[sentences.length - 1] = `${previous} ${piece}`;
    } else {
      sentences.push(piece);
    }
  });

  return sentences
    .map((item) => item.replace(/[;|]$/, "").trim())
    .filter(Boolean)
    .slice(0, maxItems);
}

function splitWatchItems(text, maxItems = 4) {
  if (!text) {
    return [];
  }

  return String(text)
    .replace(/\s+/g, " ")
    .split(/(?:,\s+|;\s+|\.\s+)/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, maxItems);
}

// Every tag shown should mean something specific. Padding the row out to a
// fixed count with generic filler (or restating the mood headline as a tag)
// just adds clutter, so the fallback is only used when nothing real matched.
function buildTagList(textBlocks, rules, fallbackTag) {
  const sourceText = textBlocks.filter(Boolean).join(" ");
  const tags = [];
  const seenLabels = new Set();

  rules.forEach((rule) => {
    if (tags.length >= 4) {
      return;
    }

    if (!seenLabels.has(rule.label) && rule.pattern.test(sourceText)) {
      tags.push({ label: rule.label, tone: rule.tone });
      seenLabels.add(rule.label);
    }
  });

  if (tags.length === 0 && fallbackTag) {
    tags.push(fallbackTag);
  }

  return tags;
}

function buildDefaultVisuals(symbol, name) {
  return {
    id: String(symbol || name || "asset").toLowerCase(),
    name: name || symbol || "Asset",
    symbol: symbol || "ASSET",
    accent: "#94a3b8",
    accentSoft: "rgba(148, 163, 184, 0.16)",
    accentStrong: "#cbd5e1",
    aiAccent: "#60a5fa"
  };
}

// AI-written fields: price forecasts are taken out before anything else reads them.
const AI_TEXT_FIELDS = [
  "What_Is_Happening_Now", "Why_Is_It_Moving", "Short_Term_View", "Long_Term_View",
  "Biggest_Risk", "Biggest_Opportunity", "AI_Insight"
];

function buildBaseAsset(rawPayload, symbolOverride) {
  const payload = { ...rawPayload };
  AI_TEXT_FIELDS.forEach((field) => {
    payload[field] = withoutForecasts(payload[field]);
  });
  const symbol = String(symbolOverride || payload.Asset_Symbol || "").toUpperCase();
  const visuals = assetVisuals[symbol] || buildDefaultVisuals(symbol, payload.Asset_Name);
  const whyMovingPoints = splitTextToPoints(payload.Why_Is_It_Moving);
  const risks = splitTextToPoints(payload.Biggest_Risk);
  const opportunities = splitTextToPoints(payload.Biggest_Opportunity);
  const watchNext = splitWatchItems(payload.What_To_Watch_Next);

  return {
    ...visuals,
    currentPrice: toNumber(payload.Current_Price),
    currentPriceTime: payload.Current_Price_Time || null,
    // Stock-market hours (NVIDIA only; null for Bitcoin, which never closes).
    market:
      payload.Market_Open === true || payload.Market_Open === false
        ? {
            open: payload.Market_Open,
            lastClose: payload.Last_Close_Local || null,
            lastCloseLabel: payload.Last_Close_Label || null,
            nextOpenLabel: payload.Next_Open_Label || null
          }
        : null,
    // When the AI summary below was written, and how far the price has moved
    // since - lets the page say plainly when the text's own numbers are old.
    moodRecordTime: payload.Mood_Record_Time || null,
    priceAtMood: toNumber(payload.Price_At_Mood),
    changeSinceMood: toNumber(payload.Change_Since_Mood_Percent),
    change24h: toNumber(payload.Change_24h_Percent),
    avgPrice: toNumber(payload.Avg_Price_24h),
    maxPrice: toNumber(payload.Max_Price_24h),
    minPrice: toNumber(payload.Min_Price_24h),
    marketMood: payload.Market_Mood || "Unknown",
    confidence: toConfidencePercent(payload.Mood_Confidence),
    currentSituation: payload.What_Is_Happening_Now || "No current market summary available.",
    whyMoving: payload.Why_Is_It_Moving || "No movement explanation available.",
    realWorldContext: payload.Long_Term_View || "No macro context available yet.",
    aiInsight: payload.AI_Insight || "AI insight is not available yet.",
    // Avg/High/Low already have their own visual (the range slider below the
    // price), so the only genuinely new fact worth a stat tile here is how
    // many live price ticks that range is built from.
    summaryMetrics: [
      {
        label: "24H Records",
        value: String(payload.Price_Records_24h || 0),
        delta: "Live"
      }
    ],
    keyNewsTags: buildTagList(
      [payload.Why_Is_It_Moving, payload.Short_Term_View, payload.Biggest_Opportunity],
      newsTagRules,
      { label: "AI Analysis", tone: "ai" }
    ),
    contextTags: buildTagList(
      [payload.Long_Term_View, payload.Biggest_Risk, payload.What_To_Watch_Next],
      contextTagRules,
      { label: "Market Structure", tone: "macro" }
    ),
    whyMovingPoints:
      whyMovingPoints.length > 0
        ? whyMovingPoints
        : splitTextToPoints(payload.Short_Term_View).slice(0, 4),
    risks: risks.length > 0 ? risks : splitTextToPoints(payload.Long_Term_View).slice(0, 3),
    opportunities:
      opportunities.length > 0
        ? opportunities
        : splitTextToPoints(payload.Short_Term_View).slice(0, 3),
    watchNext:
      watchNext.length > 0
        ? watchNext
        : splitTextToPoints(payload.What_To_Watch_Next).slice(0, 4)
  };
}

function mapOverviewAsset(row) {
  return buildBaseAsset(row, row.Asset_Symbol);
}

// The mood AI writes some dates it doesn't know as placeholder text
// ("Date not set", "TBD") - those carry nothing and are not shown.
const UNKNOWN_DATE_PATTERN = /^\s*(date\s+)?(not\s+(set|yet\s+set|announced|known|scheduled)|unknown|tbd|tba|n\/a|none|no\s+(set\s+)?date|unscheduled)\.?\s*$/i;

function cleanText(value) {
  return typeof value === "string" ? value.trim() : "";
}

function mapTaggedPoints(items) {
  if (!Array.isArray(items)) {
    return [];
  }
  return items
    .map((item) => ({
      text: withoutForecasts(item?.text),
      status: cleanText(item?.status).toLowerCase() === "new" ? "new" : "ongoing"
    }))
    .filter((item) => item.text);
}

// The structured mood summary (newer summaries only): risks/opportunities
// tagged new or ongoing, base/better/worse scenarios with the "if" that
// would bring each about, dated watch items with good and bad signs. Null
// for older summaries, which keep the original layout.
function mapStructuredMood(payload) {
  const scenarios = payload.Mood_Scenarios;
  if (!scenarios || typeof scenarios !== "object") {
    return null;
  }

  // Each scenario also says where the AI thinks the price would go. That part
  // is left behind here, so no page can show it by accident.
  const scenario = (key) => ({ trigger: withoutForecasts(scenarios[key]?.trigger) });

  const watchItems = (Array.isArray(payload.Mood_Watch_Items) ? payload.Mood_Watch_Items : [])
    .map((item) => {
      const when = cleanText(item?.when);
      return {
        when: UNKNOWN_DATE_PATTERN.test(when) ? "" : when,
        item: cleanText(item?.item),
        goodSign: cleanText(item?.good_sign),
        badSign: cleanText(item?.bad_sign)
      };
    })
    .filter((item) => item.item);

  return {
    risks: mapTaggedPoints(payload.Mood_Risks),
    opportunities: mapTaggedPoints(payload.Mood_Opportunities),
    scenarios: { better: scenario("better"), worse: scenario("worse") },
    watchItems,
    whatChanged: withoutForecasts(payload.Mood_What_Changed),
    caseForUp: withoutForecasts(payload.Mood_Case_For_Up),
    caseForDown: withoutForecasts(payload.Mood_Case_For_Down)
  };
}

function mapDetailAsset(detailPayload) {
  const baseAsset = buildBaseAsset(detailPayload, detailPayload.Asset_Symbol);

  return {
    ...baseAsset,
    structuredMood: mapStructuredMood(detailPayload),
    summaryMetrics: [
      {
        label: "Total Signals",
        value: String(detailPayload.Total_Signals || 0),
        delta: "All"
      },
      {
        label: "High Impact",
        value: String(detailPayload.High_Importance_Signals || 0),
        delta: "Signals"
      },
      {
        label: "Bullish",
        value: String(detailPayload.Bullish_Signals || 0),
        delta: "Signals"
      },
      {
        label: "Bearish",
        value: String(detailPayload.Bearish_Signals || 0),
        delta: "Signals"
      }
    ]
  };
}

function mapNewsImpact(rows) {
  return unwrapCollection(rows).map((row) => ({
    id: `impact-${row.Signal_ID}`,
    signalId: row.Signal_ID,
    // The public demo leaves the headline's words out (they belong to the
    // publisher) and links to it instead.
    title: row.Article_Title || (row.Headline_Left_Out ? `Read this headline at ${row.Source_Name || "its publisher"}` : "Untitled article"),
    headlineLeftOut: Boolean(row.Headline_Left_Out),
    sourceName: row.Source_Name || "Unknown source",
    sourceUrl: row.Source_URL || "",
    time: row.Event_Time,
    measuredFrom: row.Measured_From || row.Event_Time,
    displayTime: formatRelativeTime(row.Event_Time),
    fullTime: formatEventDateTime(row.Event_Time),
    measuredFromDisplay: formatEventDateTime(row.Measured_From || row.Event_Time),
    category: row.Category || "Market Structure",
    sentiment: row.Sentiment || "Neutral",
    importance: row.Importance || "Medium",
    confidence: toConfidencePercent(row.Confidence),
    summary: row.Summary || "",
    analystSummary: withoutForecasts(row.Analyst_Summary),
    marketNarrative: withoutForecasts(row.Market_Narrative),
    shortTermView: withoutForecasts(row.Short_Term_View),
    longTermView: withoutForecasts(row.Long_Term_View),
    priceAtSignal: toNullableNumber(row.Price_At_Signal),
    pending1h: toNullableNumber(row.Headline_Left_Out ? row.Raw_Change_1h_Percent : row.Price_1h_After) === null,
    pending24h: toNullableNumber(row.Headline_Left_Out ? row.Raw_Change_24h_Percent : row.Price_24h_After) === null,
    price1hAfter: toNullableNumber(row.Price_1h_After),
    price24hAfter: toNullableNumber(row.Price_24h_After),
    change1hPercent: toNullableNumber(row.Change_1h_Percent),
    change24hPercent: toNullableNumber(row.Change_24h_Percent),
    rawChange1hPercent: toNullableNumber(row.Raw_Change_1h_Percent),
    rawChange24hPercent: toNullableNumber(row.Raw_Change_24h_Percent),
    benchmarkSymbol: row.Benchmark_Symbol || null,
    // "pre" / "post" / "closed" when measured with pre-market / after-hours
    // prices (NVDA news outside 9:30-16:00); null for the regular method.
    measuredSession: row.Measured_Session || null,
    laterNewsInDay: Boolean(row.Later_News_In_Day),
    laterNewsInHour: Boolean(row.Later_News_In_Hour),
    closedMarketMixed: Boolean(row.Closed_Market_Mixed),
    outcome: row.Outcome || "Too Early",
    volumeLevel: row.Volume_Level || null,
    // Biggest-movers list only: other headlines whose day window covers the
    // same stretch of prices, so the move is listed once instead of N times.
    sameMoveHeadlines: Number(row.Same_Move_Headlines) || 0,
    // "Check it yourself": the working behind the verdict.
    benchmarkChange1hPercent: toNullableNumber(row.Benchmark_Change_1h_Percent),
    benchmarkChange24hPercent: toNullableNumber(row.Benchmark_Change_24h_Percent),
    benchmarkUsed1h: row.Benchmark_Used_1h || null,
    benchmarkUsed24h: row.Benchmark_Used_24h || null,
    threshold1h: toNullableNumber(row.Threshold_1h_Percent),
    threshold24h: toNullableNumber(row.Threshold_24h_Percent)
  }));
}

function pickLatestImportantImpact(rows) {
  const mapped = mapNewsImpact(rows);

  if (mapped.length === 0) {
    return null;
  }

  // Prefer a headline whose real-world impact is already known; only fall
  // back to a "too early to tell" one if literally nothing else qualifies.
  const resolved = mapped.filter((item) => item.outcome !== "Too Early" && item.outcome !== "No Price Data");
  const pool = resolved.length > 0 ? resolved : mapped;

  return pool.find((item) => item.importance === "High") || pool[0];
}

export async function getOverviewAssets() {
  const overviewRows = unwrapCollection(await fetchJson("/api/dashboard/overview"));

  const assets = await Promise.all(
    overviewRows.map(async (row) => {
      const symbol = String(row.Asset_Symbol || "").toUpperCase();
      const missing = [];
      const [newsImpactRows, moodTrackRecordPayload] = await Promise.all([
        optionalPart("newsImpact", fetchJson(`/api/assets/${symbol}/news-impact?limit=5`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing),
        optionalPart("moodTrackRecord", fetchJson(`/api/assets/${symbol}/mood-track-record`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing)
      ]);

      return {
        ...mapOverviewAsset(row),
        missing,
        latestImpact: pickLatestImportantImpact(newsImpactRows),
        // The last 5 signals regardless of importance - used to detect
        // "new since your last visit", which cares about anything arriving,
        // not just the headline important enough to feature on the card.
        recentImpacts: mapNewsImpact(newsImpactRows),
        moodTrackRecord: mapTrackRecord(moodTrackRecordPayload)
      };
    })
  );

  return assets;
}

function mapTrackRecord(payload) {
  if (!payload) {
    return null;
  }

  return {
    totalSignals: toNumber(payload.Total_Signals, 0),
    marketMoves: toNumber(payload.Market_Moves, 0),
    decisiveMoves: toNumber(payload.Decisive_Moves, 0),
    confirmed: toNumber(payload.Confirmed, 0),
    againstCall: toNumber(payload.Against_Call, 0),
    inconclusive: toNumber(payload.Inconclusive, 0),
    tooEarly: toNumber(payload.Too_Early, 0),
    noPriceData: toNumber(payload.No_Price_Data, 0),
    confirmedPercent: toNullableNumber(payload.Confirmed_Percent),
    againstCallPercent: toNullableNumber(payload.Against_Call_Percent),
    inconclusivePercent: toNullableNumber(payload.Inconclusive_Percent),
    directionalAccuracyPercent: toNullableNumber(payload.Directional_Accuracy_Percent),
    signalDirectionalAccuracyPercent: toNullableNumber(payload.Signal_Directional_Accuracy_Percent),
    confidenceBreakdown: (payload.Confidence_Breakdown || []).map((bucket) => ({
      label: bucket.Label,
      signalCount: toNumber(bucket.Signal_Count, 0),
      decisiveCount: toNumber(bucket.Decisive_Count, 0),
      accuracyPercent: toNullableNumber(bucket.Accuracy_Percent),
      avgConfidencePercent: toNullableNumber(bucket.Avg_Confidence_Percent)
    })),
    calibrationErrorPercent: toNullableNumber(payload.Calibration_Error_Percent),
    baseline: payload.Baseline
      ? {
          decisive: toNumber(payload.Baseline.Decisive, 0),
          guess: payload.Baseline.Guess || null,
          guessRight: toNumber(payload.Baseline.Guess_Right, 0),
          guessAccuracyPercent: toNullableNumber(payload.Baseline.Guess_Accuracy_Percent),
          aiRight: toNumber(payload.Baseline.AI_Right, 0),
          winsWhenDifferent: toNumber(payload.Baseline.AI_Wins_When_Different, 0),
          lossesWhenDifferent: toNumber(payload.Baseline.AI_Losses_When_Different, 0),
          verdict: payload.Baseline.Verdict || "too_few"
        }
      : null
  };
}

export async function getPriceStats(symbol, hours) {
  const upperSymbol = String(symbol).toUpperCase();
  const payload = await fetchJson(`/api/assets/${upperSymbol}/price-stats?hours=${hours}`);

  return {
    avgPrice: toNumber(payload.Avg_Price),
    maxPrice: toNumber(payload.Max_Price),
    minPrice: toNumber(payload.Min_Price),
    recordCount: toNumber(payload.Price_Records)
  };
}

export async function getMacroSnapshot(hours) {
  const rows = unwrapCollection(await fetchJson(`/api/macro/latest?hours=${hours}`));

  return rows.map((row) => ({
    symbol: row.Symbol,
    label: row.Label,
    value: toNullableNumber(row.Value),
    recordTime: row.Record_Time,
    change: toNullableNumber(row.Change),
    changePercent: toNullableNumber(row.Change_Percent),
    baselineRecordTime: row.Baseline_Record_Time || null
  }));
}

// High enough to mean "every headline on record" (the API allows up to 10000).
const FULL_HISTORY_LIMIT = 10000;

// The asset page tells the story; every headline and its measured effect
// live on the News history page. So the page only needs the track-record
// numbers and this week's top movers for its evidence strip - not the
// full headline history.
export async function getAssetDetail(symbol) {
  const upperSymbol = String(symbol).toUpperCase();

  const missing = [];
  // The detail itself is the page; the rest can be missing without it.
  const [detailPayload, trackRecordPayload, weeklyHighlightRows, moodTrackRecordPayload] = await Promise.all([
    fetchJson(`/api/assets/${upperSymbol}/detail`),
    optionalPart("trackRecord", fetchJson(`/api/assets/${upperSymbol}/track-record`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing),
    optionalPart("weeklyHighlights", fetchJson(`/api/assets/${upperSymbol}/weekly-highlights`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing),
    optionalPart("moodTrackRecord", fetchJson(`/api/assets/${upperSymbol}/mood-track-record`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing)
  ]);

  return {
    ...mapDetailAsset(detailPayload),
    missing,
    trackRecord: mapTrackRecord(trackRecordPayload),
    weeklyHighlights: mapNewsImpact(weeklyHighlightRows),
    moodTrackRecord: mapTrackRecord(moodTrackRecordPayload)
  };
}

// Feeds the dedicated News history page: every headline on record (the
// filters are useless on a short slice - e.g. "Against Call" would often
// show nothing), plus the context panels that sit above the feed.
export async function getNewsHistory(symbol) {
  const upperSymbol = String(symbol).toUpperCase();

  const missing = [];
  const [newsImpactRows, trackRecordPayload, weeklyHighlightRows] = await Promise.all([
    fetchJson(`/api/assets/${upperSymbol}/news-impact?limit=${FULL_HISTORY_LIMIT}`),
    optionalPart("trackRecord", fetchJson(`/api/assets/${upperSymbol}/track-record`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing),
    optionalPart("weeklyHighlights", fetchJson(`/api/assets/${upperSymbol}/weekly-highlights`, { timeoutMs: OPTIONAL_TIMEOUT_MS }), missing)
  ]);

  return {
    missing,
    // Only the public demo leaves some out; there it says how many exist.
    onRecord: newsImpactRows?.onRecord ?? null,
    newsImpact: mapNewsImpact(newsImpactRows?.rows ?? newsImpactRows),
    trackRecord: mapTrackRecord(trackRecordPayload),
    weeklyHighlights: mapNewsImpact(weeklyHighlightRows)
  };
}

// "Who is trading" - how busy trading is versus this asset's normal and,
// for BTC, whether buyers or sellers dominate. Fetched on its own (not with
// the asset detail) because the API may first pull fresh 5-minute bars.
export async function getMoneyFlow(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/money-flow`);

  if (!payload || !payload.Available) {
    return { available: false, reason: payload?.Reason || null };
  }

  return {
    available: true,
    window: payload.Window,
    sessionDate: payload.Session_Date || null,
    baselineDays: toNumber(payload.Baseline_Days, 0),
    source: payload.Source || "",
    activityRatio: toNullableNumber(payload.Activity_Ratio),
    currentVolume: toNullableNumber(payload.Current_Volume),
    typicalVolume: toNullableNumber(payload.Typical_Volume),
    activityLevel: payload.Activity_Level,
    busiestInDays: toNullableNumber(payload.Busiest_In_Days),
    buySharePercent: toNullableNumber(payload.Buy_Share_Percent),
    usualBuySharePercent: toNullableNumber(payload.Usual_Buy_Share_Percent),
    buySide: payload.Buy_Side || null,
    priceChangePercent: toNullableNumber(payload.Price_Change_Percent),
    priceDirection: payload.Price_Direction || null
  };
}

// "How people feel" - the crypto Fear & Greed index (BTC) and the bullish
// share of recent Stocktwits posts.
// Ongoing stories in this asset's news (backend stories.py).
export async function getStories(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/stories`);
  return {
    trackingSince: payload.Tracking_Since || null,
    benchmark: payload.Benchmark || "its benchmark",
    stories: (payload.Stories || []).map((story) => ({
      name: story.Story,
      status: story.Status,
      headlines: toNumber(story.Headlines, 0),
      recentHeadlines: toNumber(story.Recent_Headlines, 0),
      recentDays: toNumber(story.Recent_Days, 3),
      started: story.Started,
      latest: story.Latest,
      bullish: toNumber(story.Bullish, 0),
      bearish: toNumber(story.Bearish, 0),
      measuredMoves: toNumber(story.Measured_Moves, 0),
      typicalMovePercent: toNullableNumber(story.Typical_Move_Percent),
      biggestMovePercent: toNullableNumber(story.Biggest_Move_Percent),
      moments: (story.Moments || []).map((m) => ({
        title: m.Title || "",
        eventTime: m.Event_Time,
        sourceUrl: m.Source_URL || null
      }))
    }))
  };
}

// NVDA: news about its customers, suppliers and rivals (backend neighbours.py).
export async function getNeighbours(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/neighbours`);
  if (!payload?.Available) {
    return null;
  }
  return {
    thresholdPercent: toNullableNumber(payload.Threshold_Percent),
    minMoves: toNumber(payload.Min_Moves, 8),
    allNewsMoves: toNumber(payload.All_News_Moves, 0),
    allNewsClearPercent: toNullableNumber(payload.All_News_Clear_Percent),
    allNewsTypicalPercent: toNullableNumber(payload.All_News_Typical_Percent),
    recentDays: toNumber(payload.Recent_Days, 7),
    byRelation: (payload.By_Relation || []).map((row) => ({
      relation: row.Relation,
      moves: toNumber(row.Moves, 0),
      enough: Boolean(row.Enough),
      typicalMovePercent: toNullableNumber(row.Typical_Move_Percent),
      clearMoves: toNumber(row.Clear_Moves, 0),
      clearMovePercent: toNullableNumber(row.Clear_Move_Percent),
      standout: row.Standout || null,
      companies: row.Companies || []
    })),
    recent: (payload.Recent || []).map((row) => ({
      id: row.Signal_ID,
      company: row.Company,
      relation: row.Relation,
      title: row.Title || "",
      sourceUrl: row.Source_URL || null,
      eventTime: row.Event_Time,
      changeVsMarket1h: toNullableNumber(row.Change_vs_Market_1h_Percent),
      changeVsMarket24h: toNullableNumber(row.Change_vs_Market_24h_Percent)
    }))
  };
}

// What today's important headlines are mostly about, and what that kind of
// news has measurably done before (backend news_types.build_today_check).
export async function getTodayCheck(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/today-check`);
  if (!payload?.Available || !payload.History) {
    return null;
  }
  const h = payload.History;
  return {
    category: payload.Category,
    todayCount: toNumber(payload.Today_Count, 0),
    todayTotal: toNumber(payload.Today_Total, 0),
    benchmark: payload.Benchmark || "its benchmark",
    overallClearPercent: toNullableNumber(payload.Overall_Clear_Percent),
    moves: toNumber(h.Moves, 0),
    enough: Boolean(h.Enough),
    typicalMovePercent: toNullableNumber(h.Typical_Move_Percent),
    clearMoves: toNumber(h.Clear_Moves, 0),
    clearMovePercent: toNullableNumber(h.Clear_Move_Percent),
    standout: h.Standout || null
  };
}

// Which kinds of news have really moved this asset (backend news_types.py).
export async function getNewsTypes(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/news-types`);
  return {
    benchmark: payload.Benchmark || "its benchmark",
    thresholdPercent: toNullableNumber(payload.Threshold_Percent),
    minMoves: toNumber(payload.Min_Moves, 12),
    moves: toNumber(payload.Moves, 0),
    clearMovePercent: toNullableNumber(payload.Clear_Move_Percent),
    typicalMovePercent: toNullableNumber(payload.Typical_Move_Percent),
    kinds: (payload.Kinds || []).map((kind) => ({
      category: kind.Category,
      headlines: toNumber(kind.Headlines, 0),
      moves: toNumber(kind.Moves, 0),
      enough: Boolean(kind.Enough),
      typicalMovePercent: toNullableNumber(kind.Typical_Move_Percent),
      clearMoves: toNumber(kind.Clear_Moves, 0),
      clearMovePercent: toNullableNumber(kind.Clear_Move_Percent),
      standout: kind.Standout || null,
      biggest: kind.Biggest
        ? {
            title: kind.Biggest.Title || "",
            eventTime: kind.Biggest.Event_Time || null,
            changePercent: toNullableNumber(kind.Biggest.Change_24h_Percent)
          }
        : null
    }))
  };
}

// Do the news, the crowd's mood and the money point the same way?
// One plain sentence plus the readings behind it (backend alignment.py).
export async function getAlignment(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/alignment`);
  if (!payload?.Available) {
    return null;
  }
  return {
    kind: payload.Kind || "unclear",
    sentence: payload.Sentence || "",
    why: payload.Why || null,
    parts: (payload.Parts || []).map((part) => ({
      side: part.Side === "Crowd" ? "Mood" : part.Side,
      lean: part.Lean || null,
      reading: part.Reading || "",
      detail: part.Detail || ""
    }))
  };
}

export async function getCrowdMood(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/crowd-mood`);
  const fearGreed = payload?.Fear_Greed;
  const stocktwits = payload?.Stocktwits;

  return {
    fearGreed:
      fearGreed && fearGreed.Available
        ? {
            value: toNumber(fearGreed.Value),
            label: fearGreed.Label || "",
            yesterday: toNullableNumber(fearGreed.Yesterday),
            weekAgo: toNullableNumber(fearGreed.Week_Ago),
            monthAgo: toNullableNumber(fearGreed.Month_Ago),
            lowestInDays: toNullableNumber(fearGreed.Lowest_In_Days),
            highestInDays: toNullableNumber(fearGreed.Highest_In_Days),
            history: (fearGreed.History || []).map((row) => ({
              daysAgo: toNumber(row.Days_Ago, 0),
              value: toNumber(row.Value),
              label: row.Label || "",
              date: row.Date || null
            })),
            rangeDays: toNumber(fearGreed.Range_Days, 0),
            rangeLow: fearGreed.Range_Low
              ? { value: toNumber(fearGreed.Range_Low.Value), label: fearGreed.Range_Low.Label || "", date: fearGreed.Range_Low.Date || null }
              : null,
            rangeHigh: fearGreed.Range_High
              ? { value: toNumber(fearGreed.Range_High.Value), label: fearGreed.Range_High.Label || "", date: fearGreed.Range_High.Date || null }
              : null,
            source: fearGreed.Source || ""
          }
        : null,
    stocktwits:
      stocktwits && stocktwits.Available
        ? {
            bullishPercent: toNumber(stocktwits.Bullish_Percent),
            taggedPosts: toNumber(stocktwits.Tagged_Posts, 0),
            bullishPosts: toNumber(stocktwits.Bullish_Posts, 0),
            bearishPosts: toNumber(stocktwits.Bearish_Posts, 0),
            posts: toNumber(stocktwits.Posts, 0),
            baselineSnapshots: toNumber(stocktwits.Baseline_Snapshots, 0),
            baselineNeeded: toNumber(stocktwits.Baseline_Needed, 24),
            spanMinutes: toNumber(stocktwits.Span_Minutes, 0),
            baselineReady: Boolean(stocktwits.Baseline_Ready),
            usualBullishPercent: toNullableNumber(stocktwits.Usual_Bullish_Percent),
            versusUsual: stocktwits.Versus_Usual || null,
            source: stocktwits.Source || ""
          }
        : null
  };
}

// Nvidia -> Bitcoin: when Nvidia clearly moved on its own news, did Bitcoin
// follow beyond the whole stock market? (backend spillover.py)
export async function getNvidiaToBitcoin() {
  const payload = await fetchJson("/api/spillover/nvidia-to-bitcoin");
  if (!payload?.available) {
    return null;
  }
  const horizon = (raw) =>
    raw && raw.enough
      ? {
          windows: toNumber(raw.windows, 0),
          barPercent: toNullableNumber(raw.barPercent),
          clearCases: toNumber(raw.clearCases, 0),
          sameDirection: toNumber(raw.sameDirection, 0),
          verdict: raw.verdict,
          typicalAfterClear: toNullableNumber(raw.typicalBitcoinAfterClear),
          typicalOtherwise: toNullableNumber(raw.typicalBitcoinOtherwise),
          cases: (raw.cases || []).map((c) => ({
            start: c.start,
            nvidiaVsMarket: toNullableNumber(c.nvidiaVsMarket),
            bitcoinBeyondMarket: toNullableNumber(c.bitcoinBeyondMarket),
            sameDirection: Boolean(c.sameDirection),
            title: c.title || "",
            sourceUrl: c.sourceUrl || null
          }))
        }
      : null;
  return {
    since: payload.since || null,
    hour: horizon(payload.horizons?.["1"]),
    day: horizon(payload.horizons?.["24"])
  };
}

// Coming up: scheduled events with countdowns and what each asset did the
// previous times (backend events.py).
export async function getUpcomingEvents() {
  const payload = await fetchJson("/api/events/upcoming");
  const history = (raw) =>
    raw
      ? {
          cases: toNumber(raw.cases, 0),
          verdict: raw.verdict,
          typicalMovePercent: toNullableNumber(raw.typicalMovePercent),
          ordinaryDayPercent: toNullableNumber(raw.ordinaryDayPercent),
          aboveOrdinary: toNullableNumber(raw.aboveOrdinary),
          last: (raw.last || []).map((x) => ({ time: x.time, changePercent: toNullableNumber(x.changePercent) }))
        }
      : null;
  // The snapshot keeps its calendar; events that have passed since drop out.
  const events = (payload?.events || []).filter((e) => !IS_DEMO || Date.parse(e.time) > Date.now());
  return events.map((e) => ({
    kind: e.kind,
    title: e.title,
    time: e.time,
    estimated: Boolean(e.estimated),
    whatItIs: e.whatItIs || "",
    source: e.source || "",
    sourceUrl: e.sourceUrl || null,
    history: e.history ? { BTC: history(e.history.BTC), NVDA: history(e.history.NVDA) } : null
  }));
}

// Just happened: scheduled events of the last two days, what came out and
// how this asset reacted (backend just_happened.py).
export async function getJustHappened(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/just-happened`);
  return (payload?.events || []).map((e) => ({
    kind: e.kind,
    title: e.title,
    time: e.time,
    reactionStart: e.reactionStart || null,
    delayedByClosedMarket: Boolean(e.delayedByClosedMarket),
    firstHourPercent: toNullableNumber(e.firstHourPercent),
    normalHourPercent: toNullableNumber(e.normalHourPercent),
    compared: e.compared || null,
    sincePercent: toNullableNumber(e.sincePercent),
    sinceTime: e.sinceTime || null,
    outcome: e.outcome || null,
    source: e.source || "",
    sourceUrl: e.sourceUrl || null
  }));
}

// The business behind the price: Nvidia's reported quarters (backend
// fundamentals.py, SEC data) and past earnings reactions.
export async function getFundamentals(symbol) {
  return fetchJson(`/api/assets/${String(symbol).toUpperCase()}/fundamentals`);
}

// This week's move in layers: market, group, own (backend week_breakdown.py).
export async function getWeekBreakdown(symbol) {
  return fetchJson(`/api/assets/${String(symbol).toUpperCase()}/week-breakdown`);
}

// Where did the AI get that? Claims in the latest AI summary with the
// headline each came from (backend claim_sources.py).
export async function getClaimSources(symbol) {
  return fetchJson(`/api/assets/${String(symbol).toUpperCase()}/claim-sources`);
}

// Has this happened before? Similar earlier headlines and what the price did
// after each (backend similar.py).
export async function getSimilarNews(symbol, signalId) {
  return fetchJson(`/api/assets/${String(symbol).toUpperCase()}/news/${encodeURIComponent(signalId)}/similar`);
}

// Glossary: plain explanations for terms a reader might not know (backend
// glossary.py); used by components/Explain.jsx.
export async function getGlossary() {
  return fetchJson("/api/glossary");
}

// Borrowed bets on Bitcoin (backend leverage.py); null for stocks.
export async function getLeverage(symbol) {
  return fetchJson(`/api/assets/${String(symbol).toUpperCase()}/leverage`);
}

// Live numbers for the "How we measure" page (backend method.py).
export async function getMethod() {
  return fetchJson("/api/method");
}

// What happened to earlier "what to watch" items (backend watch_followup.py).
export async function getWatchFollowup(symbol) {
  const payload = await fetchJson(`/api/assets/${String(symbol).toUpperCase()}/watch-followup`);
  return {
    items: (payload?.Items || []).map((i) => ({
      item: i.Item,
      outcome: i.Outcome,
      firstRaised: i.First_Raised,
      reported: i.Reported,
      evidence: {
        title: i.Evidence?.Title || "",
        source: i.Evidence?.Source || "",
        url: i.Evidence?.Url || "",
        time: i.Evidence?.Time,
        rating: i.Evidence?.Rating || null
      },
      priceToNews: toNullableNumber(i.Price_Change_To_News_Percent),
      priceSince: toNullableNumber(i.Price_Change_Since_Percent)
    })),
    waiting: payload?.Waiting || 0
  };
}
