// The AI track record leads with the comparison against a simple guess; the
// raw accuracy percentage is only a footnote.
import { expect, it } from "vitest";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import TrackRecordSummary from "../src/components/TrackRecordSummary";

const record = {
  totalSignals: 1567, marketMoves: 476, decisiveMoves: 33, confirmed: 26, againstCall: 7, inconclusive: 443,
  tooEarly: 0, noPriceData: 0, confirmedPercent: 5.5, againstCallPercent: 1.5, inconclusivePercent: 93.1,
  directionalAccuracyPercent: 78.8, signalDirectionalAccuracyPercent: 74, confidenceBreakdown: [], calibrationErrorPercent: null,
  baseline: { guess: "down", guessRight: 22, decisive: 33, aiRight: 26, winsWhenDifferent: 7, lossesWhenDifferent: 3, verdict: "not_clearly" }
};
const parts = (trackRecord) => {
  const html = renderToStaticMarkup(<TrackRecordSummary trackRecord={trackRecord} />);
  const text = (part) => part.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
  return { headline: text(html.match(/<h4[\s\S]*?<\/h4>/)[0]), page: text(html) };
};

it("leads with the AI against a simple guess, not the raw percentage", () => {
  const { headline, page } = parts(record);
  expect(headline).toBe("26 right by the AI 22 by a simple guess out of 33 clear moves");
  expect(page).toContain("not by enough to rule out luck");
  expect(page.indexOf("78.8%")).toBeGreaterThan(page.indexOf("Inconclusive 443"));
});

it("claims nothing before there is a clear move to judge", () => {
  const { headline } = parts({ ...record, decisiveMoves: 0, confirmed: 0, directionalAccuracyPercent: null, baseline: null });
  expect(headline).toBe("Not enough decisive calls yet");
});
