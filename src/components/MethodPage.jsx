import React, { useEffect, useState } from "react";
import { getMethod } from "../api/dashboardApi";
import { IS_DEMO } from "../demo/demoData";
import { oneIn } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

/**
 * "How we measure" - the whole method in plain words, for a reader who has
 * never seen a statistics course. Every number on it is live (backend
 * method.py reads the same constants and data the measurements use), so the
 * page can't quietly fall out of step with what the site actually does.
 */

function date(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function pct(value, digits = 1) {
  return value === null || value === undefined ? "—" : `${Number(value).toFixed(digits)}%`;
}

function Step({ number, title, children }) {
  return (
    <section className="panel method__step">
      <p className="detail-section__index">
        {number}. {title}
      </p>
      <div className="method__body">{children}</div>
    </section>
  );
}

function baselineLine(asset) {
  const b = asset.Baseline || {};
  if (!b.Guess) return null;
  const verdict =
    b.Verdict === "better"
      ? "So far the AI is clearly better than that guess."
      : b.Verdict === "worse"
        ? "So far the AI is clearly worse than that guess."
        : b.Verdict === "not_clearly"
          ? "So far the AI is not clearly better than that guess."
          : "Too few clear moves yet to tell.";
  return `${asset.Name}: the AI was right ${b.AI_Right} of ${b.Decisive} times; always guessing "${b.Guess}" would have been right ${b.Guess_Right} times. ${verdict}`;
}

export default function MethodPage({ onOpenNews }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getMethod()
      .then((result) => isMounted && setData(result))
      .catch((err) => {
        console.error("Method API error:", err);
        if (isMounted) setError("Could not load the live numbers for this page.");
      });
    return () => {
      isMounted = false;
    };
  }, [refreshKey]);

  const btc = data?.Assets.find((a) => a.Symbol === "BTC");
  const nvda = data?.Assets.find((a) => a.Symbol === "NVDA");

  return (
    <section className="overview-page method">
      <div className="page-intro">
        <div>
          <p className="section-eyebrow">How we measure</p>
          <h2>How every verdict on this site is worked out</h2>
        </div>
        <p>
          The site doesn't only say why a price moved - it goes back afterwards and checks whether the news really
          moved it. This page explains exactly how, in plain words. {IS_DEMO
            ? "The numbers on it are the ones behind this snapshot."
            : "The numbers on it are live: they are the same ones the site is using right now."}
        </p>
      </div>

      {error ? (
        <div className="load-error" role="alert">
          <strong>{error}</strong>
          <p>The explanation below still holds; only the live numbers are missing.</p>
        </div>
      ) : null}

      <div className="method__grid">
        <Step number={1} title="Three prices for every headline">
          <p>
            For each headline we take the price <b>when it came out</b>, <b>one hour later</b>, and <b>one trading day
            later</b>. That's all the raw material - no forecasts, no guesses.
          </p>
          <p>
            NVIDIA only trades on weekdays. News that comes out at night or at the weekend is measured from the first
            moment trading starts again (including early-morning trading from 4:00 in New York), because that is the
            first moment the price can react. Bitcoin trades all the time, so its clock starts at once.
          </p>
          {btc && nvda ? (
            <p className="method__fact">
              Prices recorded since {date(btc.Prices_Since)}; headlines since {date(btc.News_Since)} for Bitcoin and{" "}
              {date(nvda.News_Since)} for NVIDIA.
            </p>
          ) : null}
        </Step>

        <Step number={2} title="Taking the whole market out">
          <p>
            Prices often move because <i>everything</i> is moving - a good day for tech lifts NVIDIA whatever the
            news says. So from each move we subtract what similar things did over the very same minutes. What is left
            is what we compare with the AI's call. Other news from the same hours can still be part of it.
          </p>
          {btc && nvda ? (
            <ul className="method__list">
              <li>
                <b>Bitcoin</b> is compared with {btc.Peers.join(" and ")}, averaged. At night, when stock markets are
                shut, with Ethereum alone.
              </li>
              <li>
                <b>NVIDIA</b> is compared with {nvda.Peers.join(" and ")}
                {nvda.Peers_Outside_Session ? `, and with ${nvda.Peers_Outside_Session} in early-morning and evening trading` : ""}.
              </li>
            </ul>
          ) : null}
          <p className="method__example">
            Example: Bitcoin rises 4.4% in a day, but Ethereum rises 10.2% over the same day. Bitcoin's own move is
            4.4 − 10.2 = <b>−5.8%</b>: it actually did worse than its peers.
          </p>
        </Step>

        <Step number={3} title="When a move counts">
          <p>
            Prices wobble all the time, news or no news. A move only counts if it is bigger than ordinary hours or
            days reached <b>19 times in 20</b> - anything smaller could easily be chance.
          </p>
          <p>
            "Ordinary" is measured from the <b>60 days before each headline</b>, every hour, news or not. Markets go
            through calm and stormy spells, and a 2% move means something in a calm month but nothing in a stormy one -
            so the bar follows the weather. The headline's own hour or day is never part of its own bar.
          </p>
          {btc && nvda ? (
            <table className="method__table">
              <thead>
                <tr>
                  <th scope="col"><span className="sr-only">Asset</span></th>
                  <th scope="col">Within 1 hour, now</th>
                  <th scope="col">Within 1 day, now</th>
                  <th scope="col">1 day, calmest so far</th>
                </tr>
              </thead>
              <tbody>
                {[btc, nvda].map((a) => (
                  <tr key={a.Symbol}>
                    <th scope="row">{a.Name}</th>
                    <td>more than ±{pct(a.Threshold_1h_Percent)}</td>
                    <td>more than ±{pct(a.Threshold_24h_Percent)}</td>
                    <td>±{pct(a.Calm_Threshold_24h_Percent)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
          <p>
            That's also why the same move can be real news for one asset and ordinary noise for the other - NVIDIA usually
            wobbles more. The day reading decides the verdict once it exists, because one hour is too short to be sure.
          </p>
        </Step>

        <Step number={4} title="Three possible verdicts">
          <ul className="method__verdicts">
            <li>
              <span className="outcome-pill outcome-pill--confirmed">Confirmed by price</span>
              The move counted, and went the way the AI said.
            </li>
            <li>
              <span className="outcome-pill outcome-pill--against">Went against call</span>
              The move counted, and went the other way.
            </li>
            <li>
              <span className="outcome-pill outcome-pill--inconclusive">Inconclusive move</span>
              The price didn't move enough to tell - or the AI didn't call a direction.
            </li>
          </ul>
          <p>
            <b>Inconclusive is the honest answer, not a gap.</b> Most news simply doesn't move prices clearly, and a
            site that always found an effect would be inventing one.
          </p>
          {btc && nvda ? (
            <p className="method__fact">
              Right now: {btc.Inconclusive} of {btc.Price_Moves} Bitcoin price moves (
              {Math.round((btc.Inconclusive / btc.Price_Moves) * 100)}%) and {nvda.Inconclusive} of {nvda.Price_Moves}{" "}
              NVIDIA moves ({Math.round((nvda.Inconclusive / nvda.Price_Moves) * 100)}%) were inconclusive. Only{" "}
              {oneIn((btc.Clear_Moves / btc.Price_Moves) * 100)} Bitcoin moves was clear enough to grade the AI.
            </p>
          ) : null}
        </Step>

        <Step number={5} title="Counting fairly">
          <ul className="method__list">
            <li>
              <b>One move, one vote.</b> Headlines that come out within {data?.Same_Move_Window_Minutes ?? 60} minutes
              of each other share one price move, so it is counted once, not once per headline.
              {btc ? ` (Bitcoin: ${btc.Headlines} headlines make ${btc.Price_Moves} separate moves.)` : ""}
            </li>
            <li>
              <b>A rival headline spoils the reading.</b> If bigger news pointing the other way arrives during the
              window, the move isn't this headline's alone: it is judged on its first hour only, or not at all.
            </li>
            <li>
              <b>Mixed news while NVIDIA's market is closed</b> - good and bad arriving together - all hits the price at
              the same opening, so none of it is scored.
            </li>
            <li>
              <b>No made-up prices.</b> If no price was recorded within {data?.Max_Price_Gap_Minutes ?? 30} minutes of
              the moment we need, that reading is left empty rather than guessed.
            </li>
          </ul>
        </Step>

        <Step number={6} title="Grading the AI">
          <p>
            Only the clear moves can grade the AI. On those, we count how often its call was right - and compare it
            with the simplest possible guess: always saying whichever direction happened more often. An AI that can't
            beat that guess isn't adding much yet, and the site says so.
          </p>
          {btc && nvda ? (
            <ul className="method__list">
              <li>{baselineLine(btc)}</li>
              <li>{baselineLine(nvda)}</li>
            </ul>
          ) : null}
          <p>
            We also check whether the AI's stated confidence means anything: when it says "80% sure", is it right
            about 80% of the time?
            {btc ? ` At the moment the two are about ${Math.round(btc.Confidence_Gap_Percent)} percentage points apart on average for Bitcoin` : ""}
            {nvda ? ` and ${Math.round(nvda.Confidence_Gap_Percent)} for NVIDIA.` : "."}
          </p>
        </Step>

        <Step number={7} title="What we don't do, and the limits">
          <ul className="method__list">
            <li>No buy or sell signals and no price targets. The AI guesses up or down so that we can grade it - treat that as a guess being tested, not as advice.</li>
            <li>
              The AI's summaries (what is happening, why it is moving) are written text, not measurements. Each one
              shows when it was written and links to the headlines it came from.
            </li>
            <li>
              Before late August, peer prices for stocks were only kept hourly, so for those months they are used for
              the day reading only, not the first hour.
            </li>
            <li>
              In the first weeks of data there wasn't yet enough history for a 60-day bar, so a few of the oldest
              headlines use a fixed bar measured from the whole history instead.
            </li>
            <li>All data comes from outside sources - market prices, news feeds, SEC filings - listed with their credits on the About this site page (link at the bottom of every page).</li>
          </ul>
        </Step>

        <Step number={8} title="Check it yourself">
          <p>
            Every judged headline on the News history page has a <b>Check it yourself</b> button. It shows {IS_DEMO ? "the price moves" : "the prices"},
            the peers' move, the size it had to pass and the call - everything needed to redo the verdict by hand.
          </p>
          <p>
            The code and its automated tests are public on{" "}
            <a href="https://github.com/Pouria728/market-move-intelligence" target="_blank" rel="noreferrer">
              GitHub
            </a>
            .
          </p>
          {onOpenNews ? (
            <button type="button" className="section-badge" onClick={() => onOpenNews()}>
              Open the News history →
            </button>
          ) : null}
        </Step>
      </div>
    </section>
  );
}
