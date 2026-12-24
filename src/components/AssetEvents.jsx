import React, { useEffect, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getUpcomingEvents } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

// Coming up, inside each asset's card: the next scheduled events that tend to
// move this asset (Fed decisions, inflation / jobs / spending reports, and
// Nvidia earnings for NVDA), one compact line each with a live countdown.
// Clicking a line opens what the event is and what THIS asset did the
// previous times (backend events.py). Plain facts - no forecast.

const MAX_ROWS = 3;
const ONLY_FOR = { nvda_earnings: "NVDA" };

// Both cards need the same list - fetch it once per page load.
let shared = null;
function loadEvents() {
  if (!shared) {
    shared = getUpcomingEvents().catch((error) => {
      shared = null;
      throw error;
    });
  }
  return shared;
}

function countdown(event, now) {
  if (event.estimated) {
    const date = new Date(event.time);
    const day = date.getDate();
    const part = day <= 10 ? "early" : day <= 20 ? "mid" : "late";
    return `~${part} ${date.toLocaleDateString("en-US", { month: "short" })}`;
  }
  const minutes = Math.floor((new Date(event.time).getTime() - now) / 60000);
  if (minutes <= 0) {
    return "now";
  }
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  if (days >= 1) {
    return `${days}d ${hours}h`;
  }
  return hours >= 1 ? `${hours}h ${minutes % 60}m` : `${minutes}m`;
}

function whenText(event) {
  if (event.estimated) {
    return "Date not announced yet.";
  }
  return new Date(event.time).toLocaleString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}

function historyText(name, h) {
  if (!h || h.cases === 0) {
    return `No measured past cases for ${name} yet.`;
  }
  const last = h.last.map((x) => formatPercent(x.changePercent)).join(", ");
  const lastPart = `last ${h.last.length === 1 ? "time" : `${h.last.length} times`}: ${last}`;
  if (h.verdict === "bigger") {
    return `${name} usually moves more than on a normal day: a typical ${h.typicalMovePercent.toFixed(1)}% by the next day, against ${h.ordinaryDayPercent.toFixed(1)}% normally (${lastPart}).`;
  }
  if (h.verdict === "not_clearly") {
    return `Not clearly bigger than a normal day for ${name} so far: a typical ${h.typicalMovePercent.toFixed(1)}% by the next day, against ${h.ordinaryDayPercent.toFixed(1)}% (${h.cases} cases; ${lastPart}).`;
  }
  return `Only ${h.cases} past ${h.cases === 1 ? "case" : "cases"} measured for ${name}, too few to judge (${lastPart}).`;
}

// The calendar request failed (as opposed to an empty calendar).
const EVENTS_FAILED = "failed";

export default function AssetEvents({ symbol, name }) {
  // undefined = loading, null = unavailable.
  const [events, setEvents] = useState(undefined);
  const [openKey, setOpenKey] = useState(null);
  const [now, setNow] = useState(() => Date.now());

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    loadEvents()
      .then((all) => {
        if (!isMounted) return;
        // This asset's own events (e.g. Nvidia earnings) always get a line;
        // the nearest shared events (Fed, inflation...) fill the rest.
        const own = all.filter((e) => ONLY_FOR[e.kind] === symbol);
        const shared = all.filter((e) => !ONLY_FOR[e.kind]).slice(0, Math.max(0, MAX_ROWS - own.length));
        setEvents([...shared, ...own].sort((a, b) => new Date(a.time) - new Date(b.time)));
      })
      .catch((error) => {
        console.error("Upcoming events API error:", error);
        if (isMounted) setEvents((shown) => (shown === undefined || shown === null ? EVENTS_FAILED : shown));
      });
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, [symbol, refreshKey]);

  if (events === EVENTS_FAILED) {
    return (
      <div className="asset-events">
        <p className="asset-events__label">Coming up</p>
        <PartUnavailable />
      </div>
    );
  }
  if (!events || events.length === 0) {
    return null;
  }

  return (
    <div className="asset-events">
      <p className="asset-events__label">Coming up</p>
      <ul className="asset-events__list">
        {events.map((event) => {
          const key = `${event.kind}-${event.time}`;
          const isOpen = openKey === key;
          return (
            <li key={key} className={`asset-events__item${isOpen ? " is-open" : ""}`}>
              <button
                type="button"
                className="asset-events__row"
                onClick={() => setOpenKey(isOpen ? null : key)}
                aria-expanded={isOpen}
              >
                <span className="asset-events__title"><Explain text={event.title} /></span>
                <span className={`asset-events__timer${event.estimated ? " is-estimated" : ""}`}>
                  {countdown(event, now)}
                </span>
              </button>
              {isOpen ? (
                <div className="asset-events__details">
                  <p className="asset-events__when">{whenText(event)}</p>
                  <p><Explain text={event.whatItIs} /></p>
                  <p><Explain text={historyText(name, event.history?.[symbol])} /></p>
                  <p className="asset-events__source">
                    {event.sourceUrl ? (
                      <a href={event.sourceUrl} target="_blank" rel="noreferrer">
                        {event.source}
                      </a>
                    ) : (
                      event.source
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
