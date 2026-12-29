import React from "react";
import { DATA_SOURCES } from "../utils/dataSources";

const LEFT_OUT = [
  ["Headline texts", "They belong to their publishers, and none of the terms we read clearly allows republishing them.", "The publisher's name and a link to the article", "news"],
  ["NVIDIA's price, trading volume and market index values", "Yahoo Finance data is for personal use.", "Our own computed percentage moves", "yahoo"],
  ["Bitcoin's price", "CoinGecko's free plan doesn't clearly allow a public copy of its prices.", "Our own computed percentage moves", "coingecko"],
  ["Bitcoin trading volume and borrowed bets", "We found no clear permission to republish Binance's live figures.", "Nothing", "binance"],
  ["What people post", "Stocktwits requires an approved agreement.", "Nothing", "stocktwits"],
  ["The AI's written summaries", "Written with Google Gemini's free tier, whose terms don't cover apps offered in Europe.", "Only its one-word call per headline (Bullish, Bearish, ...), because that is what the track record grades", "gemini"]
];
const SHOWN = ["alternative", "sec", "calendar"];

function SourceLink({ id }) {
  const source = DATA_SOURCES[id];
  return source.url ? (
    <a href={source.url} target="_blank" rel="noopener noreferrer">{source.name}</a>
  ) : (
    source.name
  );
}

export default function DemoAbout({ taken }) {
  return (
    <section className="overview-page about-site">
      <div className="page-intro">
        <div>
          <p className="section-eyebrow">About this demo</p>
          <h2>What you see here, and what is left out</h2>
        </div>
        <p>
          The full project runs on a database, scheduled collectors and an AI pipeline. This page is a fixed copy of
          its results from {taken}, so it opens without any of that.
        </p>
      </div>
      <div className="about-site__grid">
        <section className="panel about-site__part about-site__part--wide">
          <h3>Left out of the demo</h3>
          <div className="demo-table" tabIndex={0} role="region" aria-label="What is left out (scrolls sideways)">
            <table className="method__table">
              <thead>
                <tr>
                  <th scope="col">Left out</th>
                  <th scope="col">Why</th>
                  <th scope="col">Shown instead</th>
                  <th scope="col">Source</th>
                </tr>
              </thead>
              <tbody>
                {LEFT_OUT.map(([what, why, instead, id]) => (
                  <tr key={what}>
                    <th scope="row">{what}</th>
                    <td>{why}</td>
                    <td>{instead}</td>
                    <td><SourceLink id={id} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="about-site__fine">This is our own reading of each source&apos;s terms, not legal advice.</p>
        </section>
        <section className="panel about-site__part">
          <h3>Shown, with credit</h3>
          <ul className="about-site__sources">
            {SHOWN.map((id) => (
              <li key={id}>
                <p className="about-site__source-name"><SourceLink id={id} /></p>
                <p className="about-site__source-text">{DATA_SOURCES[id].provides}</p>
                {DATA_SOURCES[id].note ? <p className="about-site__source-note">{DATA_SOURCES[id].note}</p> : null}
              </li>
            ))}
          </ul>
          <p className="about-site__fine">
            Percentage moves are computed by this project from prices recorded from CoinGecko, Yahoo Finance and Binance.
          </p>
        </section>
        <section className="panel about-site__part" id="about-privacy">
          <h3>Privacy</h3>
          <ul className="about-site__list">
            <li>No account, no cookies, no ads, no tracking or analytics.</li>
            <li>The page is hosted on GitHub Pages; GitHub may log visitors&apos; IP addresses for security.</li>
            <li>Clicking a headline link takes you to another site, where its own privacy rules apply.</li>
          </ul>
        </section>
      </div>
    </section>
  );
}
