import React from "react";
import Tooltip from "./Tooltip";

// Small, quiet visuals for the "right now" cards. The site's rise / fall
// colours (--positive / --negative, validated on the dark panel), so
// "rising / buying" and "falling / selling" read the same everywhere.
export const RISE_COLOR = "#089981";
export const FALL_COLOR = "#f23645";

/**
 * One whole split in two (buys vs sells, expect-rise vs expect-fall), with a
 * faint tick where the split usually sits. Labels under each end carry the
 * numbers, so colour is never the only cue.
 */
export function SplitBar({ left, right, usualLeftPercent = null, usualLabel }) {
  const leftShare = Math.max(0, Math.min(100, left.percent));

  return (
    <div className="split-bar">
      <div
        className="split-bar__track"
        role="img"
        aria-label={`${left.label} ${left.percent.toFixed(1)}%, ${right.label} ${right.percent.toFixed(1)}%${
          usualLeftPercent !== null ? `; ${usualLabel}` : ""
        }`}
      >
        <div className="split-bar__slot split-bar__slot--left" style={{ width: `${leftShare}%` }}>
          <Tooltip block text={`${left.label}: ${left.percent.toFixed(1)}%`}>
            <span className="split-bar__part" style={{ background: left.color }} />
          </Tooltip>
        </div>
        <div className="split-bar__slot split-bar__slot--right" style={{ width: `${100 - leftShare}%` }}>
          <Tooltip block text={`${right.label}: ${right.percent.toFixed(1)}%`}>
            <span className="split-bar__part" style={{ background: right.color }} />
          </Tooltip>
        </div>
        {usualLeftPercent !== null ? (
          <span className="split-bar__pin" style={{ left: `${Math.max(0, Math.min(100, usualLeftPercent))}%` }}>
            <Tooltip text={usualLabel}>
              <span className="split-bar__usual" aria-hidden="true" />
            </Tooltip>
          </span>
        ) : null}
      </div>
      <div className="split-bar__legend" aria-hidden="true">
        <span>
          <i style={{ background: left.color }} />
          {left.label} {left.percent.toFixed(1)}%
        </span>
        <span>
          {right.label} {right.percent.toFixed(1)}%
          <i style={{ background: right.color }} />
        </span>
      </div>
    </div>
  );
}

const ACTIVITY_MAX = 2; // the scale runs 0x - 2x the usual amount

/**
 * How busy trading is next to normal: a neutral track from "quieter" to
 * "busier", a tick at the usual amount (1x) and a marker for now.
 */
export function ActivityMeter({ ratio, accent }) {
  if (ratio === null || ratio === undefined) {
    return null;
  }
  const position = (Math.max(0, Math.min(ACTIVITY_MAX, ratio)) / ACTIVITY_MAX) * 100;
  const shown = ratio > ACTIVITY_MAX ? `${ACTIVITY_MAX.toFixed(1)}x+` : `${ratio.toFixed(2)}x`;

  return (
    <div className="activity-meter" role="img" aria-label={`Trading is ${ratio.toFixed(2)} times the usual amount`}>
      <div className="activity-meter__track">
        <span className="activity-meter__usual" style={{ left: "50%" }} aria-hidden="true" />
        <span className="fg-meter__pin fg-meter__pin--now" style={{ left: `${position}%` }}>
          <Tooltip text={`${ratio.toFixed(2)} times the usual amount of trading`}>
            <span className="fg-meter__marker" style={{ background: accent }}>
              <b>{shown}</b>
            </span>
          </Tooltip>
        </span>
      </div>
      <div className="fg-meter__scale" aria-hidden="true">
        <span>Quieter</span>
        <span>Usual</span>
        <span>Busier</span>
      </div>
    </div>
  );
}

/**
 * A compact two- or three-column table: what, the number, and an optional
 * plain word. The first row is today's reading and is set a little bolder.
 */
export function MiniTable({ caption, rows }) {
  return (
    <table className="fg-table">
      <caption className="visually-hidden">{caption}</caption>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name}>
            <th scope="row">
              {row.name}
              {row.sub ? <small>{row.sub}</small> : null}
            </th>
            <td className="fg-table__value">
              {row.dot ? <i className="fg-table__dot" style={{ background: row.dot }} aria-hidden="true" /> : null}
              {row.value}
            </td>
            {row.word !== undefined ? <td className="fg-table__label">{row.word}</td> : null}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
