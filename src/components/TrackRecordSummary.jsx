import React from "react";
import ConfidenceCheck from "./ConfidenceCheck";
import Explain from "./Explain";
import { baselineDetail, baselineSentence } from "../utils/impactFormat";

function formatPercent(value) {
  if (value === null || value === undefined) {
    return "—";
  }

  return `${value.toFixed(1)}%`;
}

export default function TrackRecordSummary({ trackRecord }) {
  if (!trackRecord || trackRecord.totalSignals === 0) {
    return null;
  }

  const {
    totalSignals,
    marketMoves,
    decisiveMoves,
    confirmed,
    againstCall,
    inconclusive,
    tooEarly,
    noPriceData,
    confirmedPercent,
    againstCallPercent,
    inconclusivePercent,
    directionalAccuracyPercent,
    signalDirectionalAccuracyPercent,
    confidenceBreakdown,
    calibrationErrorPercent,
    baseline
  } = trackRecord;
  const versusGuess = baselineSentence(baseline);

  const confirmedShare = marketMoves ? (confirmed / marketMoves) * 100 : 0;
  const againstShare = marketMoves ? (againstCall / marketMoves) * 100 : 0;
  const inconclusiveShare = marketMoves ? (inconclusive / marketMoves) * 100 : 0;

  return (
    <div className="track-record">
      <div className="track-record__header">
        <div>
          <p className="track-record__eyebrow">AI track record</p>
          <p className="track-record__intro">
            Every time the AI calls a headline Bullish or Bearish, we check what the price actually
            did next. This is how often that call has turned out to be right so far.
          </p>
          {versusGuess ? (
            <>
              {/* The comparison is the result. A bare "79% right" sounds good
                  even when a one-word guess gets nearly as far. */}
              <h4 className="track-record__versus">
                <span><strong>{baseline.aiRight}</strong> right by the AI</span>
                <span><strong>{baseline.guessRight}</strong> by a simple guess</span>
                <span className="track-record__out-of">out of {baseline.decisive} clear moves</span>
              </h4>
              <p className="track-record__verdict"><Explain text={versusGuess} /></p>
              {baselineDetail(baseline) ? (
                <small className="track-record__baseline-detail">{baselineDetail(baseline)}</small>
              ) : null}
            </>
          ) : (
            <h4>Not enough decisive calls yet</h4>
          )}
          {decisiveMoves > 0 ? (
            <p className="track-record__subline">
              We checked {totalSignals} headlines. Many came out together and shared one price move, so
              that makes {marketMoves} separate moves. Only {decisiveMoves} of them were big enough to judge:
              the AI was right {confirmed} times and wrong {againstCall}. The other {inconclusive} barely
              moved - normal for most headlines, not a gap in the AI's calls.
            </p>
          ) : null}
        </div>
        <span className="track-record__sample">
          {marketMoves} price moves judged from {totalSignals} headlines
          {tooEarly > 0 ? ` · ${tooEarly} too recent to judge` : ""}
          {noPriceData > 0 ? ` · ${noPriceData} without price data` : ""}
        </span>
      </div>

      <div
        className="track-record__bar"
        role="img"
        aria-label={`${confirmed} confirmed, ${againstCall} against call, ${inconclusive} inconclusive`}
      >
        <span
          className="track-record__segment track-record__segment--confirmed"
          style={{ width: `${confirmedShare}%` }}
        />
        <span
          className="track-record__segment track-record__segment--against"
          style={{ width: `${againstShare}%` }}
        />
        <span
          className="track-record__segment track-record__segment--inconclusive"
          style={{ width: `${inconclusiveShare}%` }}
        />
      </div>

      <div className="track-record__legend">
        <span className="track-record__legend-item track-record__legend-item--confirmed">
          Confirmed {confirmed} ({formatPercent(confirmedPercent)})
        </span>
        <span className="track-record__legend-item track-record__legend-item--against">
          Against call {againstCall} ({formatPercent(againstCallPercent)})
        </span>
        <span className="track-record__legend-item track-record__legend-item--inconclusive">
          Inconclusive {inconclusive} ({formatPercent(inconclusivePercent)})
        </span>
      </div>

      <p className="track-record__note">
        Headlines measured over the same price move count once, as the AI's prevailing call on that
        move — otherwise one busy day would outweigh every other.
        {directionalAccuracyPercent !== null
          ? ` On its own, the AI's share of right calls is ${formatPercent(directionalAccuracyPercent)}.`
          : ""}
        {directionalAccuracyPercent !== null && signalDirectionalAccuracyPercent !== null
          ? ` Counting every headline separately would give ${formatPercent(signalDirectionalAccuracyPercent)}.`
          : ""}
      </p>

      <ConfidenceCheck confidenceBreakdown={confidenceBreakdown} calibrationErrorPercent={calibrationErrorPercent} />
    </div>
  );
}
