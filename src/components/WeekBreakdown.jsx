import React, { useEffect, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getWeekBreakdown } from "../api/dashboardApi";
import { useRefreshKey } from "../hooks/useRefresh";

// This week's move in layers (asset detail page): the whole stock market,
// the asset's group beyond the market, and the asset's own move beyond its
// group. The layers add up to the week's move. A verdict sentence first,
// then one simple bar per layer drawn from zero (backend week_breakdown.py).

const GROUP_SHORT = { NVDA: "chip stocks", BTC: "crypto (Ether)" };

function points(value) {
  const rounded = Math.abs(value).toFixed(1);
  return `${value > 0 ? "+" : value < 0 ? "−" : ""}${rounded}`;
}

function moved(value) {
  if (Math.abs(value) < 0.05) return "was flat";
  return `${value > 0 ? "rose" : "fell"} ${Math.abs(value).toFixed(1)}%`;
}

export function verdict(d) {
  const own = d.ownName;
  const group = GROUP_SHORT[d.symbol];
  switch (d.mainDriver) {
    case "own":
      return `Mostly ${own}'s own story: it moved ${Math.abs(d.layers.own).toFixed(1)} percentage points ${d.layers.own < 0 ? "more down" : "more up"} than ${group}.`;
    case "group":
      return `Mostly ${group} as a group: they moved ${Math.abs(d.layers.group).toFixed(1)} percentage points ${d.layers.group < 0 ? "more down" : "more up"} than the whole market, and ${own} went with them.`;
    case "market":
      return `Mostly the whole market: ${own} largely moved with stocks in general.`;
    default:
      return "A mix: no single layer explains most of it.";
  }
}

export default function WeekBreakdown({ asset }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getWeekBreakdown(asset.symbol)
      .then((d) => {
        if (!isMounted) return;
        setData(d);
        setFailed(false);
      })
      .catch((error) => {
        console.error("Week breakdown API error:", error);
        if (isMounted) setFailed(true);
      });
    return () => {
      isMounted = false;
    };
  }, [asset.symbol, refreshKey]);

  if (!data) {
    // Failed with nothing shown yet: say so. (A failed refresh keeps the last data.)
    return failed ? <PartUnavailable panel title="Whose move was it this week?" /> : null;
  }
  if (!data.available) {
    return null;
  }

  const rows = [
    { key: "market", label: "The whole stock market", value: data.layers.market },
    { key: "group", label: `${GROUP_SHORT[data.symbol][0].toUpperCase()}${GROUP_SHORT[data.symbol].slice(1)}, beyond the market`, value: data.layers.group },
    { key: "own", label: `${data.ownName}'s own move, beyond ${GROUP_SHORT[data.symbol]}`, value: data.layers.own }
  ];
  const scale = Math.max(...rows.map((r) => Math.abs(r.value)), Math.abs(data.ownPercent), 0.1);
  const from = new Date(data.start).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });

  return (
    <section className="panel week-split">
      <div className="week-split__text">
        <p className="detail-section__index">Whose move was it this week?</p>
        <p className="week-split__verdict"><Explain text={verdict(data)} /></p>
        <p>
          <Explain
            text={`Since ${from}, ${data.ownName} ${moved(data.ownPercent)}. Over the same days ${data.names.market} ${moved(data.marketPercent)} and ${data.names.group} ${moved(data.groupPercent)}.`}
          />
        </p>
        <p className="week-split__note">
          How it's worked out: over the same seven days, the whole market's move is taken away first, then the
          group's. What is left is {data.ownName}'s own part. It shows how much moved together with others, not why.
        </p>
      </div>

      <div className="week-split__bars" role="table" aria-label="This week's move in layers">
        {rows.map((r) => (
          <div key={r.key} className="week-split__row" role="row">
            <span className="week-split__label" role="rowheader">{r.label}</span>
            <span className="week-split__track" aria-hidden="true">
              <span
                className={`week-split__bar ${r.value < 0 ? "is-down" : "is-up"}`}
                style={{ width: `${(Math.abs(r.value) / scale) * 50}%` }}
              />
            </span>
            <span className="week-split__value" role="cell">{points(r.value)} pts</span>
          </div>
        ))}
        <div className="week-split__row week-split__row--total" role="row">
          <span className="week-split__label" role="rowheader">= {data.ownName} this week</span>
          <span className="week-split__track" aria-hidden="true">
            <span
              className={`week-split__bar ${data.ownPercent < 0 ? "is-down" : "is-up"}`}
              style={{ width: `${(Math.abs(data.ownPercent) / scale) * 50}%` }}
            />
          </span>
          <span className="week-split__value" role="cell">{points(data.ownPercent)}%</span>
        </div>
      </div>
    </section>
  );
}
