import React from "react";
import Tooltip from "./Tooltip";

// A diverging 0-100 scale: fear on the left, a neutral grey middle, greed on
// the right. Pole colours are exactly the site's fall / rise colours
// (--negative / --positive), checked on the dark panel for contrast and
// colour-blind separation. Position and the words under the bar carry
// the meaning too, so colour is never the only cue.
const FEAR = [242, 54, 69]; // #f23645 - the site's fall colour
const NEUTRAL = [91, 100, 119]; // #5b6477
const GREED = [8, 153, 129]; // #089981 - the site's rise colour

function mix(a, b, t) {
  return a.map((channel, i) => Math.round(channel + (b[i] - channel) * t));
}

export function scaleColor(value) {
  const clamped = Math.max(0, Math.min(100, value));
  const rgb = clamped <= 50 ? mix(FEAR, NEUTRAL, clamped / 50) : mix(NEUTRAL, GREED, (clamped - 50) / 50);
  return `rgb(${rgb.join(", ")})`;
}

const ROW_NAMES = { 0: "Today", 1: "Yesterday", 7: "A week ago", 30: "A month ago" };

function formatDate(isoDate) {
  if (!isoDate) {
    return "";
  }
  return new Date(`${isoDate}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function rangeName(days) {
  return days >= 360 ? "past year" : `past ${days} days`;
}

function Row({ name, reading, sub }) {
  return (
    <tr>
      <th scope="row">
        {name}
        {sub ? <small>{sub}</small> : null}
      </th>
      <td className="fg-table__value">
        <i className="fg-table__dot" style={{ background: scaleColor(reading.value) }} aria-hidden="true" />
        {reading.value}
      </td>
      <td className="fg-table__label">{reading.label}</td>
    </tr>
  );
}

/**
 * The Fear & Greed reading as a small scale with a marker (where the crowd
 * is now, and a faint tick for a week ago), plus a compact table of recent
 * readings and the range over the past year.
 */
export default function FearGreedMeter({ fearGreed }) {
  if (!fearGreed) {
    return null;
  }

  const { value, label, history, rangeDays, rangeLow, rangeHigh } = fearGreed;
  const weekAgo = history.find((row) => row.daysAgo === 7) || null;
  const position = `${Math.max(0, Math.min(100, value))}%`;

  return (
    <div className="fg">
      <div
        className="fg-meter"
        role="img"
        aria-label={`Fear and greed scale: ${value} out of 100, ${label}${weekAgo ? `; a week ago ${weekAgo.value}` : ""}`}
      >
        <div className="fg-meter__track">
          {weekAgo ? (
            <span className="fg-meter__pin" style={{ left: `${Math.max(0, Math.min(100, weekAgo.value))}%` }}>
              <Tooltip text={`A week ago: ${weekAgo.value} - ${weekAgo.label}`}>
                <span className="fg-meter__ghost" aria-hidden="true" />
              </Tooltip>
            </span>
          ) : null}
          <span className="fg-meter__pin fg-meter__pin--now" style={{ left: position }}>
            <Tooltip text={`Today: ${value} - ${label}`}>
              <span className="fg-meter__marker" style={{ background: scaleColor(value) }}>
                <b>{value}</b>
              </span>
            </Tooltip>
          </span>
        </div>
        <div className="fg-meter__scale" aria-hidden="true">
          <span>0 · Extreme fear</span>
          <span>Neutral</span>
          <span>Extreme greed · 100</span>
        </div>
      </div>

      <table className="fg-table">
        <caption className="visually-hidden">Fear and greed readings</caption>
        <tbody>
          {history.map((row) => (
            <Row key={row.daysAgo} name={ROW_NAMES[row.daysAgo] || `${row.daysAgo} days ago`} reading={row} />
          ))}
          {rangeLow ? (
            <Row name={`Lowest, ${rangeName(rangeDays)}`} sub={formatDate(rangeLow.date)} reading={rangeLow} />
          ) : null}
          {rangeHigh ? (
            <Row name={`Highest, ${rangeName(rangeDays)}`} sub={formatDate(rangeHigh.date)} reading={rangeHigh} />
          ) : null}
        </tbody>
      </table>
    </div>
  );
}
