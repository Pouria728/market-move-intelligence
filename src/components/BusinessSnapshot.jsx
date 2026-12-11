import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getFundamentals } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";

// The business behind the price (NVDA detail page): the latest reported
// quarter in plain sentences, a small table of the last quarters, and how
// the stock took past earnings reports. Official SEC numbers only - the
// company's outlook and Wall Street's estimates are not in that data and are
// not guessed (backend fundamentals.py).

function billions(value) {
  if (value === null || value === undefined) return "—";
  return `$${(value / 1e9).toFixed(1)} billion`;
}

function shortBillions(value) {
  if (value === null || value === undefined) return "—";
  return `$${(value / 1e9).toFixed(1)}B`;
}

function endDate(iso) {
  return new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function trendText(latest, previous) {
  if (latest.growthYearPercent === null || !previous || previous.growthYearPercent === null) return "";
  const diff = latest.growthYearPercent - previous.growthYearPercent;
  if (diff >= 5) return ` Growth is speeding up: the quarter before was up ${Math.round(previous.growthYearPercent)}%.`;
  if (diff <= -5) return ` Growth is slowing: the quarter before was up ${Math.round(previous.growthYearPercent)}%.`;
  return ` About the same pace as the quarter before (up ${Math.round(previous.growthYearPercent)}%).`;
}

function salesSentence(latest, previous) {
  const growth =
    latest.growthYearPercent === null
      ? ""
      : `, ${latest.growthYearPercent >= 0 ? "up" : "down"} ${Math.abs(Math.round(latest.growthYearPercent))}% on the same quarter a year earlier`;
  return `In its latest quarter (${latest.label}, to ${endDate(latest.end)}) Nvidia sold ${billions(latest.revenue)} worth of products${growth}.${trendText(latest, previous)}`;
}

function marginSentence(latest) {
  if (latest.grossMarginPercent === null || latest.netMarginPercent === null) return null;
  return `Of every $100 of sales, it kept $${Math.round(latest.grossMarginPercent)} after the cost of making its chips (gross margin) and $${Math.round(latest.netMarginPercent)} as final profit (net margin).`;
}

function reactionSentence(r) {
  if (!r || !r.cases) return "No earnings report has been measured yet.";
  const last = r.last[0];
  const when = new Date(last.time).toLocaleDateString("en-US", { month: "short", day: "numeric" });
  const base = `After the last earnings report (${when}) the stock moved ${formatPercent(last.changePercent)} by the next trading day`;
  const normal = r.ordinaryDayPercent !== null && r.ordinaryDayPercent !== undefined ? `; on a normal day it moves about ${r.ordinaryDayPercent.toFixed(1)}% either way` : "";
  const few = r.cases < 5 ? ` Only ${r.cases} ${r.cases === 1 ? "report" : "reports"} measured so far, too few for a pattern.` : "";
  return `${base}${normal}.${few}`;
}

export default function BusinessSnapshot({ asset }) {
  const [data, setData] = useState(null);

  useEffect(() => {
    if (asset.symbol !== "NVDA") return undefined;
    let isMounted = true;
    getFundamentals(asset.symbol)
      .then((d) => isMounted && setData(d))
      .catch((error) => console.error("Fundamentals API error:", error));
    return () => {
      isMounted = false;
    };
  }, [asset.symbol]);

  if (asset.symbol !== "NVDA" || !data || !data.quarters || data.quarters.length === 0) {
    return null;
  }

  const [latest, previous] = data.quarters;
  const margins = marginSentence(latest);

  return (
    <section className="panel business">
      <div className="business__text">
        <p className="detail-section__index">The business behind the price</p>
        <p className="business__verdict"><Explain text={salesSentence(latest, previous)} /></p>
        {margins ? <p><Explain text={margins} /></p> : null}
        <p><Explain text={reactionSentence(data.earningsReactions)} /></p>
        <p className="business__note">
          <Explain text={data.notIncluded} />
        </p>
        <p className="business__source">
          Reported numbers from{" "}
          <a href={data.sourceUrl} target="_blank" rel="noreferrer">{data.source}</a>
          {` · latest report filed ${endDate(latest.filed)} (${latest.form})`}
        </p>
      </div>

      <table className="business__table">
        <thead>
          <tr>
            <th scope="col">Quarter</th>
            <th scope="col">Sales</th>
            <th scope="col">vs a year ago</th>
            <th scope="col">Profit kept</th>
          </tr>
        </thead>
        <tbody>
          {data.quarters.map((q) => (
            <tr key={q.end}>
              <th scope="row">
                {q.label.replace(" fiscal ", " FY")}
                <span className="business__end">to {endDate(q.end)}</span>
              </th>
              <td>{shortBillions(q.revenue)}</td>
              <td className={q.growthYearPercent > 0 ? "positive" : q.growthYearPercent < 0 ? "negative" : ""}>
                {q.growthYearPercent === null ? "—" : `${q.growthYearPercent > 0 ? "+" : ""}${Math.round(q.growthYearPercent)}%`}
              </td>
              <td>{q.netMarginPercent === null ? "—" : `${Math.round(q.netMarginPercent)}%`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
