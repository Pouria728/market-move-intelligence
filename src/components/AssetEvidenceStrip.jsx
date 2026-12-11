import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getTodayCheck } from "../api/dashboardApi";
import { headlineTakeaway, outcomeMeta } from "../utils/impactFormat";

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

// Today's main story checked against what that kind of news has really done.
function todayCheckSentences(check, assetName) {
  const share = check.todayCount / Math.max(1, check.todayTotal);
  const intro =
    share > 0.5
      ? `Today's important headlines are mostly about ${check.category} (${check.todayCount} of ${check.todayTotal}).`
      : `The most common kind of important headline today is ${check.category} (${check.todayCount} of ${check.todayTotal}).`;
  if (!check.enough) {
    return [intro, "There are still too few past cases of this kind of news to say what it usually does to the price."];
  }
  const compared =
    check.standout === "more"
      ? `clearly more often than news in general (${check.overallClearPercent}%)`
      : check.standout === "less"
        ? `less often than news in general (${check.overallClearPercent}%)`
        : `about as often as news in general (${check.overallClearPercent}%)`;
  return [
    intro,
    `In the past, this kind of news moved ${assetName} clearly beyond ${check.benchmark} ${check.clearMoves} of ${check.moves} times (${check.clearMovePercent}%) - ${compared}. Its typical effect by the next trading day was ${check.typicalMovePercent?.toFixed(1)}%, up or down.`
  ];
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

  useEffect(() => {
    let isMounted = true;
    setCheck(null);
    getTodayCheck(asset.symbol)
      .then((result) => isMounted && setCheck(result))
      .catch((error) => console.error("Today check API error:", error));
    return () => {
      isMounted = false;
    };
  }, [asset.symbol]);
  const checkText = check ? todayCheckSentences(check, asset.name) : null;

  return (
    <section className="panel evidence-strip">
      <div className="evidence-strip__record">
        <p className="detail-section__index">Is the AI usually right?</p>
        <p className="evidence-strip__sentence">{headlineSentence(asset.trackRecord)}</p>
        {mood ? <p className="evidence-strip__aside">{mood}</p> : null}
      </div>

      {topHighlight ? (
        <div className="evidence-strip__highlight">
          <p className="detail-section__index">The headline that moved {asset.name} most this week</p>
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
          {highlightOutcome ? (
            <span className={`outcome-pill outcome-pill--${highlightOutcome.tone}`}>{highlightOutcome.label}</span>
          ) : null}
        </div>
      ) : null}

      {checkText ? (
        <div className="evidence-strip__check">
          <p className="detail-section__index">What the data actually says</p>
          <p className="evidence-strip__sentence">
            <strong>{checkText[0]}</strong> {checkText[1]}
          </p>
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
