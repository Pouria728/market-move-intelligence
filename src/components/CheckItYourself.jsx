import React from "react";
import { formatPercent } from "../utils/impactFormat";
import { changeClass } from "../utils/changeDirection";

// "Check it yourself": every number behind one headline's verdict, laid out
// so a reader can redo the sum - the price before and after, what the
// benchmark did over the same window, the difference, the size a move needs
// to count, and the call it is compared with. Same rules as the backend
// (impact._classify_outcome / _mark_later_news_overlap); nothing is re-judged
// here, the page only shows the working.

const BENCHMARK_NAMES = {
  ETH: "Ethereum",
  QQQ: "tech stocks (QQQ)",
  SOX: "chip stocks (SOX index)",
  SMH: "chip stocks (SMH fund)"
};

function benchmarkName(used) {
  if (!used) return null;
  const names = used.split("+").map((ticker) => BENCHMARK_NAMES[ticker] || ticker);
  return names.length > 1 ? `${names.join(" and ")}, averaged` : names[0];
}

function money(value, digits) {
  if (value === null || value === undefined) return "—";
  return `$${Number(value).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

function Pct({ value }) {
  if (value === null || value === undefined) return <span className="check__empty">—</span>;
  return <strong className={changeClass(value)}>{formatPercent(value)}</strong>;
}

// Which reading decided the verdict, mirroring the backend's order.
function decidingReading(item) {
  if (item.closedMarketMixed) return { kind: "unscored", why: "mixed news while the market was closed" };
  if (item.laterNewsInHour) return { kind: "unscored", why: "bigger news pointing the other way came out within the hour" };
  if (item.laterNewsInDay) return { kind: "hour", why: "bigger news pointing the other way came out later that day" };
  if (item.rawChange24hPercent !== null) return { kind: "day" };
  if (item.rawChange1hPercent !== null) return { kind: "hour", why: "the day isn't over yet" };
  return { kind: "pending" };
}

function callText(sentiment) {
  const s = (sentiment || "").toLowerCase();
  if (s === "bullish") return { text: "a rise", direction: 1 };
  if (s === "bearish") return { text: "a fall", direction: -1 };
  return { text: "no direction", direction: 0 };
}

export default function CheckItYourself({ item, assetName, priceDigits = 2 }) {
  const reading = decidingReading(item);
  if (reading.kind === "pending") {
    return (
      <div className="check">
        <p className="check__line">Nothing to check yet - the first hour after this headline hasn't passed.</p>
      </div>
    );
  }

  // The public demo shows moves, not price levels.
  const noPrices = item.headlineLeftOut;
  const bench1 = benchmarkName(item.benchmarkUsed1h);
  const bench24 = benchmarkName(item.benchmarkUsed24h);
  const benchLabel = bench24 || bench1;
  const atOpen = item.measuredFrom !== item.time;

  const isDay = reading.kind === "day";
  const own = isDay ? item.change24hPercent : item.change1hPercent;
  const threshold = isDay ? item.threshold24h : item.threshold1h;
  const adjusted = isDay ? item.benchmarkUsed24h : item.benchmarkUsed1h;
  const call = callText(item.sentiment);
  const window = isDay ? "+1 day" : "+1 hour";

  let verdictLine;
  if (reading.kind === "unscored") {
    verdictLine = `Not scored: ${reading.why}, so this headline's own effect can't be told apart.`;
  } else if (call.direction === 0) {
    verdictLine = `The AI called ${call.text}, so there is nothing to score - the move is shown for context only.`;
  } else if (own === null || own === undefined || threshold === null || threshold === undefined) {
    verdictLine = "A price is missing for this window, so it can't be scored.";
  } else if (Math.abs(own) < threshold) {
    verdictLine = `${formatPercent(own)} is smaller than ±${threshold.toFixed(1)}%, so it's within ordinary ups and downs: Inconclusive, whatever the AI called.`;
  } else {
    const wentUp = own > 0;
    const right = (wentUp && call.direction > 0) || (!wentUp && call.direction < 0);
    verdictLine = `${formatPercent(own)} is bigger than ±${threshold.toFixed(1)}%, so it counts. ${assetName} ${
      wentUp ? "rose" : "fell"
    } more than its peers and the AI had called ${call.text}: ${right ? "Confirmed" : "Against the call"}.`;
  }

  return (
    <div className="check">
      <table className="check__table">
        <thead>
          <tr>
            <th scope="col"><span className="sr-only">What</span></th>
            <th scope="col">{atOpen ? "At next open" : "When it came out"}</th>
            <th scope="col">+1 hour</th>
            <th scope="col">+1 day</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">{assetName} price</th>
            <td>{noPrices ? <span className="check__empty">start</span> : money(item.priceAtSignal, priceDigits)}</td>
            <td>
              {noPrices ? null : money(item.price1hAfter, priceDigits)} <Pct value={item.rawChange1hPercent} />
            </td>
            <td>
              {noPrices ? null : money(item.price24hAfter, priceDigits)} <Pct value={item.rawChange24hPercent} />
            </td>
          </tr>
          <tr>
            <th scope="row">{benchLabel ? `Peers: ${benchLabel}` : "Peers"}</th>
            <td />
            <td>{bench1 ? <Pct value={item.benchmarkChange1hPercent} /> : <span className="check__empty">no price</span>}</td>
            <td>{bench24 ? <Pct value={item.benchmarkChange24hPercent} /> : <span className="check__empty">no price</span>}</td>
          </tr>
          <tr className="check__own">
            <th scope="row">{assetName}'s own move (price minus peers)</th>
            <td />
            <td>{bench1 ? <Pct value={item.change1hPercent} /> : <span className="check__empty">—</span>}</td>
            <td>{bench24 ? <Pct value={item.change24hPercent} /> : <span className="check__empty">—</span>}</td>
          </tr>
        </tbody>
      </table>

      <ol className="check__steps">
        <li>
          Judged on the <b>{window}</b> reading{reading.why ? ` (${reading.why})` : ""}.
          {!adjusted && reading.kind !== "unscored"
            ? " No peer prices were recorded for that window, so this is the raw move - read it with care."
            : ""}
        </li>
        {threshold !== null && threshold !== undefined && reading.kind !== "unscored" ? (
          <li>
            To count as a real move, {assetName}'s own move has to be bigger than <b>±{threshold.toFixed(1)}%</b>
            {" "}over {isDay ? "a day" : "an hour"}. In the 60 days before this headline, ordinary{" "}
            {isDay ? "days" : "hours"} went past that size only 1 time in 20.
          </li>
        ) : null}
        <li>{verdictLine}</li>
      </ol>
      {item.sourceUrl ? (
        <p className="check__source">
          Read the original headline:{" "}
          <a href={item.sourceUrl} target="_blank" rel="noreferrer">{item.sourceName}</a>
        </p>
      ) : null}
    </div>
  );
}
