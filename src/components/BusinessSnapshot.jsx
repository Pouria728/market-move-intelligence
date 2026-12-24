import React, { useEffect, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getFundamentals } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

// The business behind the price (NVDA detail page): the latest reported
// quarter in plain sentences, the company's own forecast for the next one
// and how its past forecasts turned out, a small table of the last quarters,
// and how the stock took past earnings reports. Official SEC numbers only;
// Wall Street's estimates are not in free official data and are not guessed
// (backend fundamentals.py, guidance.py).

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

function forecastSentence(next) {
  if (!next) return null;
  const growth =
    next.growthYearPercent === null || next.growthYearPercent === undefined
      ? ""
      : ` That would be ${next.growthYearPercent >= 0 ? "up" : "down"} ${Math.abs(Math.round(next.growthYearPercent))}% on a year earlier.`;
  const week = next.extraWeek ? " That quarter has one extra week, which adds to its sales." : "";
  const given = new Date(`${next.givenOn}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });
  return `Nvidia's own forecast for the next quarter (${next.label}, given ${given}): about ${billions(next.revenue)} in sales, give or take ${next.plusMinusPercent}%.${growth}${week}`;
}

// How the company's past forecasts turned out - beating them is the norm,
// so a "beat" alone is not news.
function forecastRecordSentence(quarters) {
  const judged = quarters.filter((q) => q.versusForecast);
  if (judged.length === 0) return null;
  const above = judged.filter((q) => q.versusForecast.verdict === "above");
  const n = judged.length;
  if (above.length === n) {
    const diffs = above.map((q) => q.versusForecast.differencePercent);
    return `In each of the last ${n} quarters sales came in above Nvidia's own forecast, by ${Math.min(...diffs).toFixed(0)}-${Math.max(...diffs).toFixed(0)}%. So a beat on its own is not a surprise.`;
  }
  return `In ${above.length} of the last ${n} quarters sales came in above Nvidia's own forecast.`;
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
  const [failed, setFailed] = useState(false);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    if (asset.symbol !== "NVDA") return undefined;
    let isMounted = true;
    getFundamentals(asset.symbol)
      .then((d) => {
        if (!isMounted) return;
        setData(d);
        setFailed(false);
      })
      .catch((error) => {
        console.error("Fundamentals API error:", error);
        if (isMounted) setFailed(true);
      });
    return () => {
      isMounted = false;
    };
  }, [asset.symbol, refreshKey]);

  if (asset.symbol === "NVDA" && !data && failed) {
    return <PartUnavailable panel title="The business behind the price" />;
  }
  if (asset.symbol !== "NVDA" || !data || !data.quarters || data.quarters.length === 0) {
    return null;
  }

  const [latest, previous] = data.quarters;
  const margins = marginSentence(latest);
  const forecast = forecastSentence(data.nextForecast);
  const forecastRecord = forecastRecordSentence(data.quarters);
  const hasForecasts = data.quarters.some((q) => q.versusForecast);

  return (
    <section className="panel business">
      <div className="business__text">
        <p className="detail-section__index">The business behind the price</p>
        <p className="business__verdict"><Explain text={salesSentence(latest, previous)} /></p>
        {margins ? <p><Explain text={margins} /></p> : null}
        {forecast ? (
          <p className="business__forecast">
            <Explain text={forecast} />{" "}
            <a href={data.nextForecast.url} target="_blank" rel="noreferrer">Press release</a>
          </p>
        ) : null}
        {forecastRecord ? <p><Explain text={forecastRecord} /></p> : null}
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

      <div className="business__table-wrap" tabIndex={0} role="region" aria-label="Quarterly results table (scrolls sideways)">
        <table className="business__table">
          <thead>
            <tr>
              <th scope="col">Quarter</th>
              <th scope="col">Sales</th>
              <th scope="col">vs a year ago</th>
              <th scope="col">Profit kept</th>
              {hasForecasts ? <th scope="col">vs own forecast</th> : null}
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
                {hasForecasts ? (
                  <td
                    title={q.forecast ? `Forecast: ${shortBillions(q.forecast.revenue)} ± ${q.forecast.plusMinusPercent}%` : "No forecast on record"}
                  >
                    {q.versusForecast
                      ? `${q.versusForecast.differencePercent > 0 ? "+" : ""}${q.versusForecast.differencePercent.toFixed(1)}%`
                      : "—"}
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <CloudSpending data={data.cloudSpending} />
      <TsmcMonthly data={data.tsmcMonthly} />
    </section>
  );
}

// TSMC's monthly sales (backend tsmc.py): the earliest public read on chip
// demand, out every month, weeks before Nvidia's own quarterly report.
function TsmcMonthly({ data }) {
  if (!data || !data.months || data.months.length === 0) return null;
  const [latest] = data.months;
  const pct = (v) => `${Math.abs(v).toFixed(1)}%`;
  const lead =
    `TSMC, which makes nearly all of Nvidia's chips, sold NT$${Math.round(latest.revenueBillionTwd)} billion in ${latest.label} - ` +
    `${pct(latest.changeYearPercent)} ${latest.changeYearPercent >= 0 ? "more" : "less"} than a year earlier ` +
    `(${pct(latest.changeMonthPercent)} ${latest.changeMonthPercent >= 0 ? "up" : "down"} on the month before).`;
  const months = data.months.slice(0, 12).reverse();
  const max = Math.max(...months.map((m) => Math.abs(m.changeYearPercent)), 1);

  return (
    <div className="cloud-spend">
      <p className="cloud-spend__title">TSMC's sales, month by month</p>
      <p className="cloud-spend__lead">
        <Explain text={lead} /> Its sales come out every month, weeks before Nvidia's own quarterly report - an early
        read on how much AI hardware is being made.{" "}
        <a href={latest.url} target="_blank" rel="noreferrer">Latest report</a>
      </p>
      <ul className="cloud-spend__bars" aria-label="TSMC sales growth on a year earlier, by month">
        {months.map((m) => (
          <li key={m.month}>
            <span className="cloud-spend__label">{m.label}</span>
            <span className="cloud-spend__track">
              <span
                className={`cloud-spend__fill${m.changeYearPercent < 0 ? " is-negative" : ""}`}
                style={{ width: `${(Math.abs(m.changeYearPercent) / max) * 100}%` }}
              />
            </span>
            <span className="cloud-spend__value">
              {m.changeYearPercent >= 0 ? "+" : "−"}
              {pct(m.changeYearPercent)} <small>vs a year ago · NT${Math.round(m.revenueBillionTwd)}B</small>
            </span>
          </li>
        ))}
      </ul>
      <p className="business__source">{data.source}. Taiwan dollars, as reported.</p>
    </div>
  );
}

// What Nvidia's biggest customers spend on buildings and equipment - the
// money behind AI data centers (backend cloud_spending.py).
function CloudSpending({ data }) {
  if (!data || !data.quarters || data.quarters.length === 0) return null;
  const [latest] = data.quarters;
  const top = Object.entries(latest.byCompany).sort((a, b) => b[1] - a[1]);
  const growth = latest.growthYearPercent;
  const lead =
    growth === null
      ? `In ${latest.label}, ${data.companies.join(", ").replace(/, ([^,]*)$/, " and $1")} together spent ${shortBillions(latest.total)} on buildings and equipment.`
      : `In ${latest.label}, ${data.companies.join(", ").replace(/, ([^,]*)$/, " and $1")} together spent ${shortBillions(latest.total)} on buildings and equipment - ${
          growth >= 90 && growth <= 115
            ? "about twice as much as"
            : growth > 0
              ? `${Math.round(growth)}% more than`
              : `${Math.round(-growth)}% less than`
        } a year earlier.`;
  const max = Math.max(...data.quarters.map((q) => q.total));

  return (
    <div className="cloud-spend">
      <p className="cloud-spend__title">What Nvidia's biggest customers are spending</p>
      <p className="cloud-spend__lead">
        <Explain text={lead} /> These four are among Nvidia's largest buyers, and much of this money goes into AI data
        centers. Biggest spender: {top[0][0]} ({shortBillions(top[0][1])}).
      </p>
      <ul className="cloud-spend__bars" aria-label="Spending per quarter, all four companies together">
        {data.quarters
          .slice()
          .reverse()
          .map((q) => (
            <li key={q.label}>
              <span className="cloud-spend__label">{q.label}</span>
              <span className="cloud-spend__track">
                <span className="cloud-spend__fill" style={{ width: `${(q.total / max) * 100}%` }} />
              </span>
              <span className="cloud-spend__value">
                {shortBillions(q.total)}
                {q.growthYearPercent !== null ? (
                  <small className={q.growthYearPercent > 0 ? "positive" : "negative"}>
                    {" "}
                    {q.growthYearPercent > 0 ? "+" : ""}
                    {Math.round(q.growthYearPercent)}% vs a year ago
                  </small>
                ) : null}
              </span>
            </li>
          ))}
      </ul>
      <p className="business__source">{data.source}</p>
    </div>
  );
}
