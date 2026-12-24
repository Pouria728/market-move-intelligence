import React, { useEffect, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import { getWatchFollowup } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { changeClass } from "../utils/changeDirection";
import { useRefreshKey } from "../hooks/useRefresh";

// "We said to watch X - here's what happened." The AI's own reading of each
// earlier watch item (good sign / bad sign / mixed), shown only with the real
// headline it rests on (checked to exist by the backend) and the price move
// measured since the item was first raised. Backend: watch_followup.py.

const OUTCOME = {
  good_sign: { label: "Good sign", tone: "good" },
  bad_sign: { label: "Bad sign", tone: "bad" },
  mixed: { label: "Mixed", tone: "mixed" }
};

function shortDate(iso) {
  return new Date(iso).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}

export default function WatchFollowup({ symbol, assetName }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getWatchFollowup(symbol)
      .then((result) => {
        if (!isMounted) return;
        setData(result);
        setFailed(false);
      })
      .catch((error) => {
        console.error("Watch follow-up API error:", error);
        if (isMounted) setFailed(true);
      });
    return () => {
      isMounted = false;
    };
  }, [symbol, refreshKey]);

  if (!data) {
    return failed ? (
      <div className="watch-followup">
        <p className="watch-followup__title">What happened to what we said to watch</p>
        <PartUnavailable />
      </div>
    ) : null;
  }

  return (
    <div className="watch-followup">
      <p className="watch-followup__title">What happened to what we said to watch</p>
      {data.items.length === 0 ? (
        <p className="watch-followup__empty">
          Nothing to report yet. Each new summary checks the previous one's watch list against the news it reads;
          an item shows up here once a real headline reports how it turned out.
        </p>
      ) : (
        <ul className="watch-followup__list">
          {data.items.map((item) => {
            const outcome = OUTCOME[item.outcome] || OUTCOME.mixed;
            return (
              <li key={item.item} className="watch-followup__item">
                <div className="watch-followup__head">
                  <span className={`watch-followup__tag watch-followup__tag--${outcome.tone}`}>{outcome.label}</span>
                  <p className="watch-followup__name">{item.item}</p>
                </div>
                <p className="watch-followup__evidence">
                  {item.evidence.url ? (
                    <a href={item.evidence.url} target="_blank" rel="noreferrer">{item.evidence.title}</a>
                  ) : (
                    item.evidence.title
                  )}
                  {item.evidence.source ? ` (${item.evidence.source.replace(/\.com$/i, "")})` : ""} ·{" "}
                  {shortDate(item.evidence.time)}
                </p>
                <p className="watch-followup__meta">
                  Watched since {shortDate(item.firstRaised)}.
                  {item.priceToNews !== null ? (
                    <>
                      {" "}{assetName} moved <b className={changeClass(item.priceToNews)}>{formatPercent(item.priceToNews)}</b>{" "}
                      until that news
                      {item.priceSince !== null ? (
                        <>
                          , <b className={changeClass(item.priceSince)}>{formatPercent(item.priceSince)}</b> until now
                        </>
                      ) : null}
                      .
                    </>
                  ) : null}
                </p>
              </li>
            );
          })}
        </ul>
      )}
      <p className="watch-followup__note">
        "Good sign" / "Bad sign" is the AI's reading of the headline shown; the headline is checked to be a real one
        from our feed, and the price moves are measured, not written by the AI.
      </p>
    </div>
  );
}
