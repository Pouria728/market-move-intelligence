import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getSimilarNews } from "../api/dashboardApi";
import { formatPercent } from "../utils/impactFormat";
import { changeClass } from "../utils/changeDirection";

// "Has this happened before?" for one headline: the most similar earlier
// headlines about the same asset (matched by their words, plus the AI's story
// and kind labels) and what the price did after each (backend similar.py).
// Loaded only when the reader opens it.

const OUTCOME_TEXT = {
  Confirmed: "went the expected way",
  "Against Call": "went the other way",
  Inconclusive: "no clear move"
};

function shortDate(iso) {
  return iso ? new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
}

function summarySentence(data, assetName) {
  const s = data.summary;
  if (s.cases === 0) {
    return `Nothing similar in ${assetName}'s earlier news on record - this looks new.`;
  }
  if (!s.enough) {
    return `Only ${s.cases} similar earlier ${s.cases === 1 ? "headline" : "headlines"} on record - too few to say what usually happens.`;
  }
  const direction =
    s.up > s.down
      ? `${assetName} rose after ${s.up} of them`
      : s.down > s.up
        ? `${assetName} fell after ${s.down} of them`
        : `${assetName} rose after ${s.up} and fell after ${s.down}`;
  const yardstick = data.benchmark ? ` beyond ${data.benchmark}` : "";
  return `${s.cases} similar earlier headlines found. ${direction}, with a typical move of ${s.typicalMovePercent?.toFixed(1)}%${yardstick}. ${s.confirmed} went the way the AI expected, ${s.against} the other way, ${s.unclear} with no clear move.`;
}

export default function SimilarNews({ symbol, signalId, assetName }) {
  // undefined = loading, null = failed.
  const [data, setData] = useState(undefined);

  useEffect(() => {
    let isMounted = true;
    setData(undefined);
    getSimilarNews(symbol, signalId)
      .then((result) => isMounted && setData(result))
      .catch((error) => {
        console.error("Similar news API error:", error);
        if (isMounted) setData(null);
      });
    return () => {
      isMounted = false;
    };
  }, [symbol, signalId]);

  if (data === undefined) {
    return (
      <div className="similar-news" aria-busy="true">
        <span className="skeleton skeleton--line" />
        <span className="skeleton skeleton--line skeleton--short" />
      </div>
    );
  }
  if (data === null) {
    return <p className="similar-news similar-news__sentence">Couldn't look up earlier headlines right now.</p>;
  }

  return (
    <div className="similar-news">
      <p className="similar-news__sentence"><Explain text={summarySentence(data, assetName)} /></p>
      {data.cases.length ? (
        <ul className="similar-news__list">
          {data.cases.map((c) => (
            <li key={c.signalId}>
              <span className="similar-news__date">{shortDate(c.eventTime)}</span>
              <span className="similar-news__title">
                {c.sourceUrl ? (
                  <a href={c.sourceUrl} target="_blank" rel="noreferrer">
                    <Explain text={c.title} />
                  </a>
                ) : (
                  c.title
                )}
                {c.sameStory ? <em className="similar-news__story">same story</em> : null}
              </span>
              <span className="similar-news__move">
                <strong className={changeClass(c.changePercent)}>{formatPercent(c.changePercent)}</strong>{" "}
                {c.horizon} · {OUTCOME_TEXT[c.outcome] || "not judged"}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="pulse__note">
        Matched by the words in the headline and summary, not by meaning, so an odd match can slip in. Only
        headlines published before this one count, one per day, and moves are{" "}
        {data.benchmark ? `beyond ${data.benchmark}` : "after taking out the benchmark"}. The past doesn't promise
        the same again.
      </p>
    </div>
  );
}
