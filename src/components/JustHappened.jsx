import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getJustHappened } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { changeDirection } from "../utils/changeDirection";
import { useRefreshKey } from "../hooks/useRefresh";

// Just happened, inside each asset's card above "Coming up": scheduled events
// of the last two days (Fed decision, inflation report...). One line each with
// the first-hour move; clicking opens what came out (the headline that
// reported it, with a link) and how the move compares with a normal hour.
// Measured facts only (backend just_happened.py).

const COMPARED = {
  much_bigger: "far bigger than",
  bigger: "bigger than",
  normal: "about the same as",
  smaller: "smaller than"
};

function dayLabel(time) {
  return new Date(time).toLocaleString("en-US", { weekday: "short", hour: "numeric", minute: "2-digit" });
}

function timeLabel(time) {
  return new Date(time).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
}

function firstHourText(name, e) {
  if (e.firstHourPercent === null) {
    if (e.reactionStart && new Date(e.reactionStart).getTime() + 3600000 > Date.now()) {
      return `First-hour reaction for ${name}: still being measured.`;
    }
    return `No prices recorded for ${name} around that time, so the first hour can't be measured.`;
  }
  const move = formatPercent(e.firstHourPercent);
  if (!e.compared) {
    return `In the first hour ${name} moved ${move}.`;
  }
  return `In the first hour ${name} moved ${move}, ${COMPARED[e.compared]} a normal hour at that time of day (${e.normalHourPercent.toFixed(2)}% either way).`;
}

export default function JustHappened({ symbol, name }) {
  const [events, setEvents] = useState([]);
  const [openKey, setOpenKey] = useState(null);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getJustHappened(symbol)
      .then((list) => {
        if (isMounted) setEvents(list);
      })
      .catch((error) => console.error("Just happened API error:", error));
    return () => {
      isMounted = false;
    };
  }, [symbol, refreshKey]);

  if (events.length === 0) {
    return null;
  }

  return (
    <div className="asset-events just-happened">
      <p className="asset-events__label">Just happened</p>
      <ul className="asset-events__list">
        {events.map((e) => {
          const key = `${e.kind}-${e.time}`;
          const isOpen = openKey === key;
          const direction = e.firstHourPercent === null ? null : changeDirection(e.firstHourPercent);
          return (
            <li key={key} className={`asset-events__item${isOpen ? " is-open" : ""}`}>
              <button
                type="button"
                className="asset-events__row"
                onClick={() => setOpenKey(isOpen ? null : key)}
                aria-expanded={isOpen}
              >
                <span className="asset-events__title">
                  <Explain text={e.title} />
                  <span className="just-happened__when"> · {dayLabel(e.time)}</span>
                </span>
                <span className={`just-happened__move is-${direction || "pending"}`}>
                  {direction ? `${formatPercent(e.firstHourPercent)} in 1h` : "measuring"}
                </span>
              </button>
              {isOpen ? (
                <div className="asset-events__details">
                  {e.outcome ? (
                    <p>
                      <span className="just-happened__key">What came out: </span>
                      {e.outcome.url ? (
                        <a href={e.outcome.url} target="_blank" rel="noreferrer">{e.outcome.title}</a>
                      ) : (
                        e.outcome.title
                      )}
                      <span className="just-happened__meta"> ({e.outcome.source}, {dayLabel(e.outcome.time)})</span>
                    </p>
                  ) : (
                    <p>No headline in our feed reports the result yet.</p>
                  )}
                  {e.delayedByClosedMarket ? (
                    <p>The market was closed when it came out, so the reaction is measured from the first trade after it ({dayLabel(e.reactionStart)}).</p>
                  ) : null}
                  <p><Explain text={firstHourText(name, e)} /></p>
                  {e.sincePercent !== null ? (
                    <p>
                      Since then: {formatPercent(e.sincePercent)} (to {timeLabel(e.sinceTime)}). Other news has come out
                      since, so not all of this is down to this event.
                    </p>
                  ) : null}
                  <p className="asset-events__source">
                    Event date:{" "}
                    {e.sourceUrl ? (
                      <a href={e.sourceUrl} target="_blank" rel="noreferrer">{e.source}</a>
                    ) : (
                      e.source
                    )}
                  </p>
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
