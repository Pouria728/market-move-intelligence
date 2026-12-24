import React, { useEffect, useRef, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import { getNewsTypes } from "../api/dashboardApi";
import { useRefreshKey } from "../hooks/useRefresh";

// Which kinds of news have really moved this asset - measured from every
// headline on record (backend news_types.py). One plain sentence first,
// then a small table; a row opens the matching headlines in the list below.

function percent(value, digits = 1) {
  return value === null || value === undefined ? "—" : `${value.toFixed(digits)}%`;
}

export function newsTypesSentence(data, assetName) {
  const more = data.kinds.filter((kind) => kind.standout === "more");
  const less = data.kinds.filter((kind) => kind.standout === "less");
  const overall = `${data.clearMovePercent}%`;

  if (more.length) {
    const kind = more[0];
    return `${kind.category} news clearly moved ${assetName} ${kind.clearMoves} of ${kind.moves} times (${kind.clearMovePercent}%) - more often than news in general (${overall}).`;
  }
  if (less.length) {
    const kind = less[0];
    return `No kind of news stands out for moving ${assetName} more. ${kind.category} news moved it less often than other news: ${kind.clearMoves} of ${kind.moves} times, against ${overall} for news in general.`;
  }
  return `No kind of news stands out yet. Of ${data.moves} price moves after news, ${assetName} clearly moved on top of what ${data.benchmark} did only ${overall} of the time - the rest stayed within an ordinary day's ups and downs.`;
}

export default function NewsTypes({ symbol, assetName, onShowKind }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const refreshKey = useRefreshKey();
  const loadedFor = useRef(symbol);

  useEffect(() => {
    let isMounted = true;
    if (loadedFor.current !== symbol) {
      setData(null);
      loadedFor.current = symbol;
    }
    getNewsTypes(symbol)
      .then((result) => {
        if (!isMounted) return;
        setData(result);
        setFailed(false);
      })
      .catch((error) => {
        console.error("News types API error:", error);
        if (isMounted) setFailed(true);
      });
    return () => {
      isMounted = false;
    };
  }, [symbol, refreshKey]);

  if (!data && failed) {
    return (
      <div className="track-record news-types">
        <p className="track-record__eyebrow">What kinds of news really move {assetName}</p>
        <PartUnavailable />
      </div>
    );
  }
  if (!data || !data.moves) {
    return null;
  }

  const widest = Math.max(1, ...data.kinds.filter((k) => k.enough).map((k) => k.clearMovePercent || 0));

  return (
    <div className="track-record news-types">
      <div>
        <p className="track-record__eyebrow">What kinds of news really move {assetName}</p>
        <p className="news-types__sentence">{newsTypesSentence(data, assetName)}</p>
      </div>

      <div className="news-types__table-wrap" tabIndex={0} role="region" aria-label="Kinds of news table (scrolls sideways)">
        <table className="news-types__table">
          <thead>
            <tr>
              <th scope="col">Kind of news</th>
              <th scope="col">Price moves</th>
              <th scope="col">Typical move</th>
              <th scope="col">Clearly moved the price</th>
            </tr>
          </thead>
          <tbody>
            {data.kinds.map((kind) => (
              <tr key={kind.category} className={kind.enough ? "" : "is-thin"}>
                <th scope="row">
                  <button type="button" className="news-types__kind" onClick={() => onShowKind?.(kind.category)}>
                    {kind.category}
                  </button>
                  {kind.standout === "more" ? <em className="news-types__flag">stands out</em> : null}
                  {kind.standout === "less" ? <em className="news-types__flag news-types__flag--less">moves it less</em> : null}
                </th>
                <td>{kind.moves}</td>
                <td>{kind.enough ? percent(kind.typicalMovePercent) : "—"}</td>
                <td>
                  {kind.enough ? (
                    <span className="news-types__share">
                      <span className="news-types__bar" aria-hidden="true">
                        <span style={{ width: `${((kind.clearMovePercent || 0) / widest) * 100}%` }} />
                      </span>
                      {kind.clearMoves} of {kind.moves} ({kind.clearMovePercent}%)
                    </span>
                  ) : (
                    <span className="news-types__thin">Too few to say</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="track-record__note">
        "Typical move" is how far {assetName} usually moved beyond {data.benchmark} by the next trading day (up
        or down). "Clearly moved" means bigger than ordinary days reached 19 times in 20 over the two months
        before it (right now: more than {percent(data.thresholdPercent)}) - the bar rises in turbulent spells and
        falls in calm ones. Headlines landing on the same move count once, and days
        where bigger news pointing the other way came out later are left out. A kind only "stands out" when the
        difference is too big to be chance; with fewer than {data.minMoves} moves it isn't judged. Click a kind
        to see its headlines below.
      </p>
    </div>
  );
}
