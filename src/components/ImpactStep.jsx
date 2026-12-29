import React from "react";
import { formatPercent } from "../utils/impactFormat";
import { changeClass } from "../utils/changeDirection";

export function formatCurrency(value, digits = 2) {
  if (value === null || value === undefined) {
    return "—";
  }

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  }).format(value);
}

function ImpactStep({ label, price, deltaPercent, digits, pending, showDelta = true }) {
  return (
    <div className="impact-step">
      <span>{label}</span>
      <strong>{pending ? "Pending" : formatCurrency(price, digits)}</strong>
      {showDelta ? (
        deltaPercent !== null && deltaPercent !== undefined ? (
          <small className={changeClass(deltaPercent)}>{formatPercent(deltaPercent)}</small>
        ) : (
          <small>—</small>
        )
      ) : null}
    </div>
  );
}

function Arrow() {
  return (
    <span className="impact-steps__arrow" aria-hidden="true">
      →
    </span>
  );
}

// The price when the headline came out, an hour later and a day later. The
// percentages here are the raw move, so they match the prices next to them;
// the number the verdict uses (minus the benchmark) is in the headline badge.
// Without price levels (public demo) only the moves are shown.
export default function ImpactSteps({ item, measuredAtOpen, digits, className = "" }) {
  if (item.headlineLeftOut) {
    const move = (value) => (value === null ? "Pending" : formatPercent(value));
    return (
      <div className={`impact-steps ${className}`}>
        {[
          ["Price move after 1h", item.rawChange1hPercent],
          ["Price move after 1 day", item.rawChange24hPercent]
        ].map(([label, value]) => (
          <div className="impact-step" key={label}>
            <span>{label}</span>
            <strong className={value === null ? "" : changeClass(value)}>{move(value)}</strong>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className={`impact-steps ${className}`}>
      <ImpactStep label={measuredAtOpen ? "At next open" : "At signal"} price={item.priceAtSignal} digits={digits} showDelta={false} />
      <Arrow />
      <ImpactStep label="+1h" price={item.price1hAfter} deltaPercent={item.rawChange1hPercent} digits={digits} pending={item.pending1h} />
      <Arrow />
      <ImpactStep label="+1 day" price={item.price24hAfter} deltaPercent={item.rawChange24hPercent} digits={digits} pending={item.pending24h} />
    </div>
  );
}
