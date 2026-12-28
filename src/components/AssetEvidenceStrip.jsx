import React, { useEffect, useRef, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getTodayCheck } from "../api/dashboardApi";
import { baselineSentence, headlineTakeaway, outcomeMeta, todayCheckSentences } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

// Below this many clear-cut calls a percentage swings too much on one
// result to be worth quoting on its own, so the sentence says so.
const SMALL_SAMPLE = 20;

function headlineSentence(trackRecord) {
  if (!trackRecord || trackRecord.decisiveMoves === 0) {
    return "The AI hasn't made enough clear calls on its headlines yet to show how often it is right.";
  }

  const { confirmed, againstCall, decisiveMoves, directionalAccuracyPercent } = trackRecord;
  const percent = directionalAccuracyPercent !== null ? Math.round(directionalAccuracyPercent) : null;
  const base =
    `When a headline clearly moved the price, the AI had called the direction right ` +
    `${confirmed} times out of ${decisiveMoves}` +
    (percent !== null ? ` (${percent}%)` : "") +
    ` - wrong ${againstCall} times.`;

  return decisiveMoves < SMALL_SAMPLE ? `${base} That's still a small number of cases.` : base;
}

function moodSentence(moodTrackRecord) {
  if (!moodTrackRecord || moodTrackRecord.decisiveMoves === 0) {
    return null;
  }

  const { confirmed, againstCall } = moodTrackRecord;
  return `Its day-ahead mood calls: ${confirmed} right, ${againstCall} wrong so far.`;
}

/**
 * The asset page's link to the evidence: a plain-sentence track record, the
 * headline that really moved the price this week, and the way to the full
 * News history - where every headline and its measured effect now lives.
 */
export default function AssetEvidenceStrip({ asset, onOpenNews }) {
  const topHighlight = asset.weeklyHighlights?.[0] || null;
  const highlightOutcome = topHighlight ? outcomeMeta(topHighlight.outcome) : null;
  const takeaway = topHighlight ? headlineTakeaway(topHighlight, asset.name) : null;
  const mood = moodSentence(asset.moodTrackRecord);
  const [check, setCheck] = useState(null);
  const [checkFailed, setCheckFailed] = useState(false);
  const refreshKey = useRefreshKey();
  const checkFor = useRef(asset.symbol);

  useEffect(() => {
    let isMounted = true;
    if (checkFor.current !== asset.symbol) {
      setCheck(null);
      checkFor.current = asset.symbol;
    }
    getTodayCheck(asset.symbol)
      .then((result) => {
        if (!isMounted) return;
        setCheck(result);
        setCheckFailed(false);
      })
      .catch((error) => {
        console.error("Today check API error:", error);
        if (isMounted) setCheckFailed(true);
      });
    return () => {
      isMounted = false;
    };
  }, [asset.symbol, refreshKey]);
  const checkText = check ? todayCheckSentences(check, asset.name) : null;

  return (
    <section className="panel evidence-strip">
      <div className="evidence-strip__record">
        <p className="detail-section__index">Is the AI usually right?</p>
        {asset.missing?.includes("trackRecord") ? (
          <PartUnavailable />
        ) : (
          <p className="evidence-strip__sentence">{headlineSentence(asset.trackRecord)}</p>
        )}
        {baselineSentence(asset.trackRecord?.baseline) ? (
          <p className="evidence-strip__aside"><Explain text={baselineSentence(asset.trackRecord.baseline)} /></p>
        ) : null}
        {mood ? <p className="evidence-strip__aside">{mood}</p> : null}
      </div>

      {topHighlight ? (
        <div className="evidence-strip__highlight">
          <p className="detail-section__index">{asset.name}'s biggest move this week came after this headline</p>
          <p className="evidence-strip__headline">
            {topHighlight.sourceUrl ? (
              <a href={topHighlight.sourceUrl} target="_blank" rel="noreferrer">
                {topHighlight.title}
              </a>
            ) : (
              topHighlight.title
            )}
          </p>
          {takeaway ? <p className="evidence-strip__aside"><Explain text={takeaway} /></p> : null}
          {topHighlight.sameMoveHeadlines > 0 ? (
            <p className="evidence-strip__aside">
              {topHighlight.sameMoveHeadlines === 1 ? "1 other headline" : `${topHighlight.sameMoveHeadlines} other headlines`}
              {" "}came out in the same stretch of prices - we can't tell which of them, if any, caused the move.
            </p>
          ) : null}
          {highlightOutcome ? (
            <span className={`outcome-pill outcome-pill--${highlightOutcome.tone}`}>{highlightOutcome.label}</span>
          ) : null}
        </div>
      ) : asset.missing?.includes("weeklyHighlights") ? (
        <div className="evidence-strip__highlight">
          <p className="detail-section__index">{asset.name}'s biggest move this week came after this headline</p>
          <PartUnavailable />
        </div>
      ) : null}

      {checkText ? (
        <div className="evidence-strip__check">
          <p className="detail-section__index">What the data actually says</p>
          <p className="evidence-strip__sentence">
            <strong>{checkText[0]}</strong> {checkText[1]}
          </p>
        </div>
      ) : !check && checkFailed ? (
        <div className="evidence-strip__check">
          <p className="detail-section__index">What the data actually says</p>
          <PartUnavailable />
        </div>
      ) : null}

      <div className="evidence-strip__action">
        <button type="button" className="ghost-button evidence-strip__button" onClick={() => onOpenNews(asset.id)}>
          See every headline and what it did →
        </button>
      </div>
    </section>
  );
}
