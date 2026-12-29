import React, { useEffect, useRef, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getNeighbours, getNvidiaToBitcoin, getStories } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

// Two narrative blocks in one panel, same look as the sections below:
//  - Ongoing stories: the sagas running through the news, counted from the
//    AI's story labels (backend stories.py).
//  - Nvidia's neighbours (NVDA only): news about its customers, suppliers and
//    rivals, and how Nvidia moved against the whole market afterwards
//    (backend neighbours.py).
//  - Does Nvidia move Bitcoin? (BTC only): when Nvidia clearly moved on its
//    own news, did Bitcoin follow beyond the whole stock market
//    (backend spillover.py).

const STATUS = {
  new: { label: "New", tone: "new" },
  heating_up: { label: "Heating up", tone: "hot" },
  cooling_down: { label: "Cooling down", tone: "cool" },
  steady: { label: "Steady", tone: "steady" }
};

const RELATION_PLURAL = {
  Customer: "customers",
  Supplier: "suppliers",
  Competitor: "rivals",
  Partner: "partners",
  Other: "other companies"
};

function shortDate(iso) {
  if (!iso) {
    return "";
  }
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function leanText(story) {
  const { bullish, bearish } = story;
  if (bullish + bearish === 0) {
    return "neither good nor bad so far";
  }
  if (bearish >= 2 * Math.max(1, bullish)) {
    return `mostly bad news (${bearish} bad, ${bullish} good)`;
  }
  if (bullish >= 2 * Math.max(1, bearish)) {
    return `mostly good news (${bullish} good, ${bearish} bad)`;
  }
  return `mixed (${bullish} good, ${bearish} bad)`;
}

function Stories({ data, assetName }) {
  if (!data.stories.length) {
    return (
      <p className="evidence-strip__sentence">
        Ongoing stories are tracked from {data.trackingSince ? shortDate(data.trackingSince) : "today"} on. A story
        shows up here once it has at least two headlines - give it a day or two.
      </p>
    );
  }
  return (
    <ol className="stories__list">
      {data.stories.map((story) => {
        const status = STATUS[story.status] || STATUS.steady;
        return (
          <li key={story.name} className="stories__item">
            <p className="stories__title">
              {story.name}
              <em className={`stories__status stories__status--${status.tone}`}>{status.label}</em>
            </p>
            <p className="stories__meta">
              Since {shortDate(story.started)} · {story.headlines} headlines, {story.recentHeadlines} in the last{" "}
              {story.recentDays} days · {leanText(story)}
            </p>
            {story.measuredMoves > 0 ? (
              <p className="stories__meta">
                By the next day, its headlines typically moved {assetName} about{" "}
                {story.typicalMovePercent?.toFixed(1)}% on top of what {data.benchmark} did (the biggest:{" "}
                {formatPercent(story.biggestMovePercent)}).
              </p>
            ) : null}
            <ul className="stories__moments">
              {story.moments.map((moment) => (
                <li key={`${moment.eventTime}-${moment.title}`}>
                  <span>{shortDate(moment.eventTime)}</span>
                  {moment.sourceUrl ? (
                    <a href={moment.sourceUrl} target="_blank" rel="noreferrer">
                      <Explain text={moment.title} />
                    </a>
                  ) : (
                    moment.title
                  )}
                </li>
              ))}
            </ul>
          </li>
        );
      })}
    </ol>
  );
}

function neighboursSentence(data) {
  const less = data.byRelation.find((row) => row.standout === "less");
  const more = data.byRelation.find((row) => row.standout === "more");
  const all = `${data.allNewsClearPercent}% for all Nvidia news`;
  if (more) {
    return `News about Nvidia's ${RELATION_PLURAL[more.relation]} has moved Nvidia clearly beyond the whole market more often than other news: ${more.clearMoves} of ${more.moves} times, against ${all}.`;
  }
  if (less) {
    return `News about Nvidia's ${RELATION_PLURAL[less.relation]} has rarely moved Nvidia itself: clearly beyond the whole market ${less.clearMoves} of ${less.moves} times, against ${all}.`;
  }
  return "There are still too few cases to say how news about Nvidia's customers, suppliers and rivals moves Nvidia itself.";
}

function Neighbours({ data }) {
  return (
    <>
      <p className="evidence-strip__sentence">
        <strong><Explain text={neighboursSentence(data)} /></strong>
      </p>
      <table className="news-types__table neighbours__table">
        <thead>
          <tr>
            <th scope="col">News about its</th>
            <th scope="col">Moves</th>
            <th scope="col">Typical</th>
            <th scope="col">Clearly moved</th>
          </tr>
        </thead>
        <tbody>
          {data.byRelation.map((row) => (
            <tr key={row.relation} className={row.enough ? "" : "is-thin"}>
              <th scope="row" title={row.companies.join(", ")}>
                {RELATION_PLURAL[row.relation]}
                {row.standout === "less" ? <em className="news-types__flag news-types__flag--less">moves it less</em> : null}
                {row.standout === "more" ? <em className="news-types__flag">stands out</em> : null}
              </th>
              <td>{row.moves}</td>
              <td>{row.enough ? `${row.typicalMovePercent?.toFixed(1)}%` : "—"}</td>
              <td>{row.enough ? `${row.clearMoves} of ${row.moves}` : <span className="news-types__thin">Too few</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data.recent.length ? (
        <ul className="neighbours__recent">
          {data.recent.slice(0, 4).map((item) => (
            <li key={item.id}>
              <span className="neighbours__company">
                {item.company} <small>{item.relation.toLowerCase()}</small>
              </span>
              {item.sourceUrl ? (
                <a href={item.sourceUrl} target="_blank" rel="noreferrer">
                  <Explain text={item.title} />
                </a>
              ) : (
                item.title
              )}
              <span className="neighbours__move">
                {item.changeVsMarket24h !== null
                  ? `Nvidia vs market next day: ${formatPercent(item.changeVsMarket24h)}`
                  : item.changeVsMarket1h !== null
                    ? `Nvidia vs market, first hour: ${formatPercent(item.changeVsMarket1h)}`
                    : "Not measured yet"}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="pulse__note">
        Measured against the whole market (the 100 biggest Nasdaq companies), not chip stocks: Nvidia's rivals and
        suppliers are chip stocks themselves, so that yardstick would hide exactly this effect.
        {data.thresholdPercent
          ? ` "Clearly moved" means more than ${data.thresholdPercent.toFixed(1)}% beyond the market by the next trading day.`
          : ""}
      </p>
    </>
  );
}

function spilloverSentence(day) {
  const { clearCases, sameDirection } = day;
  const counts = `${sameDirection} of ${clearCases} times`;
  switch (day.verdict) {
    case "proven":
      return `Yes: when Nvidia clearly moved on its own news, Bitcoin went the same way by the next day ${counts} - more often than chance, even after taking out the whole stock market's move.`;
    case "early_sign":
      return `An early sign, not proven yet: when Nvidia clearly moved on its own news, Bitcoin went the same way by the next day ${counts}, even after taking out the whole stock market's move. Too few cases to be sure.`;
    case "no_sign":
      return `No sign so far: when Nvidia clearly moved on its own news, Bitcoin went the same way by the next day only ${counts} - about what chance gives.`;
    default:
      return `Too few cases yet: Nvidia has clearly moved on its own news only ${clearCases} separate times since we started measuring.`;
  }
}

function hourSentence(hour) {
  if (!hour) {
    return null;
  }
  if (hour.verdict === "proven") {
    return `Within the first hour Bitcoin already went the same way as Nvidia ${hour.sameDirection} of ${hour.clearCases} times.`;
  }
  const share = hour.clearCases ? hour.sameDirection / hour.clearCases : 0;
  const coin = share >= 0.4 && share <= 0.6 ? " - about what tossing a coin would give" : "";
  return `In the first hour after, Bitcoin went the same way as Nvidia ${hour.sameDirection} of ${hour.clearCases} times${coin}. No clear pattern there.`;
}

function NvidiaToBitcoin({ data }) {
  const { day, hour } = data;
  if (!day) {
    return <p className="evidence-strip__sentence">Not enough measured Nvidia news yet to check this.</p>;
  }
  const hourLine = hourSentence(hour);
  return (
    <>
      <p className="evidence-strip__sentence">
        <strong><Explain text={spilloverSentence(day)} /></strong>
      </p>
      {hourLine ? <p className="stories__meta"><Explain text={hourLine} /></p> : null}
      {day.typicalAfterClear !== null && day.typicalOtherwise !== null ? (
        <p className="stories__meta">
          On those days Bitcoin typically moved {day.typicalAfterClear.toFixed(1)}% on its own, compared with{" "}
          {day.typicalOtherwise.toFixed(1)}% after quieter Nvidia news.
        </p>
      ) : null}
      {day.cases.length ? (
        <ul className="neighbours__recent">
          {day.cases.slice(0, 4).map((item) => (
            <li key={item.start}>
              <span className="neighbours__company">
                {shortDate(item.start)} <small>{item.sameDirection ? "same way" : "opposite way"}</small>
              </span>
              {item.sourceUrl ? (
                <a href={item.sourceUrl} target="_blank" rel="noreferrer">
                  <Explain text={item.title} />
                </a>
              ) : (
                item.title
              )}
              <span className="neighbours__move">
                Next day, not counting the whole market's move: Nvidia {formatPercent(item.nvidiaVsMarket)} · Bitcoin{" "}
                {formatPercent(item.bitcoinBeyondMarket)}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="pulse__note">
        Bitcoin often moves with the whole stock market, so the part that just follows the market (the 100 biggest
        Nasdaq companies) is taken out first. {day.barPercent
          ? `"Clearly moved" means Nvidia went more than ${day.barPercent.toFixed(1)}% beyond the market by the next trading day. `
          : ""}
        Overlapping days count once.
        {data.since ? ` Measured since ${shortDate(data.since)}.` : ""}
      </p>
    </>
  );
}

// A part whose request failed (as opposed to null: nothing to show).
const FAILED = "failed";

export default function StoriesAndNeighbours({ asset }) {
  // undefined = still loading, null = not available, FAILED = couldn't load.
  const [stories, setStories] = useState(undefined);
  const [neighbours, setNeighbours] = useState(undefined);
  const [spill, setSpill] = useState(undefined);
  const hasNeighbours = asset.symbol === "NVDA";
  const hasSpillover = asset.symbol === "BTC";

  const refreshKey = useRefreshKey();
  const loadedFor = useRef(asset.symbol);

  useEffect(() => {
    let isMounted = true;
    // Clear only for a different asset; a background refresh keeps the
    // panel on screen until the new data arrives.
    if (loadedFor.current !== asset.symbol) {
      setStories(undefined);
      setNeighbours(undefined);
      setSpill(undefined);
      loadedFor.current = asset.symbol;
    }
    getStories(asset.symbol)
      .then((result) => isMounted && setStories(result))
      .catch((error) => {
        console.error("Stories API error:", error);
        if (isMounted) setStories((shown) => (shown === undefined ? FAILED : shown));
      });
    if (hasNeighbours) {
      getNeighbours(asset.symbol)
        .then((result) => isMounted && setNeighbours(result))
        .catch((error) => {
          console.error("Neighbours API error:", error);
          if (isMounted) setNeighbours((shown) => (shown === undefined ? FAILED : shown));
        });
    }
    if (hasSpillover) {
      getNvidiaToBitcoin()
        .then((result) => isMounted && setSpill(result))
        .catch((error) => {
          console.error("Spillover API error:", error);
          if (isMounted) setSpill((shown) => (shown === undefined ? FAILED : shown));
        });
    }
    return () => {
      isMounted = false;
    };
  }, [asset.symbol, hasNeighbours, hasSpillover, refreshKey]);

  const showNeighbours = (hasNeighbours && neighbours !== null) || (hasSpillover && spill !== null);
  if (stories === null && !showNeighbours) {
    return null;
  }
  const loading = (
    <div className="pulse__reading" aria-hidden="true">
      <span className="skeleton skeleton--line" />
      <span className="skeleton skeleton--line skeleton--short" />
      <span className="skeleton skeleton--block" />
    </div>
  );

  return (
    <section className={`panel stories-panel${showNeighbours && stories !== null ? " stories-panel--two" : ""}`}>
      {stories !== null ? (
        <div className="stories-panel__block">
          <p className="detail-section__index">Ongoing stories</p>
          {stories === undefined ? loading : stories === FAILED ? <PartUnavailable /> : <Stories data={stories} assetName={asset.name} />}
        </div>
      ) : null}
      {showNeighbours ? (
        <div className={`stories-panel__block${stories !== null ? " stories-panel__block--side" : ""}`}>
          {hasNeighbours ? (
            <>
              <p className="detail-section__index">Nvidia's neighbours</p>
              {neighbours === undefined ? loading : neighbours === FAILED ? <PartUnavailable /> : <Neighbours data={neighbours} />}
            </>
          ) : (
            <>
              <p className="detail-section__index">Does Nvidia move Bitcoin?</p>
              {spill === undefined ? loading : spill === FAILED ? <PartUnavailable /> : <NvidiaToBitcoin data={spill} />}
            </>
          )}
        </div>
      ) : null}
    </section>
  );
}
