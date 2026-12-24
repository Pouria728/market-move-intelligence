import React, { useEffect, useState } from "react";
import { DATA_SOURCES } from "../utils/dataSources";
import { remembersVisits, setRemembersVisits } from "../utils/lastVisit";

/**
 * "About this site": what it is not (financial advice), what it keeps about
 * visitors (almost nothing - and the one optional thing is off by default),
 * and where every number and word comes from.
 */
export default function AboutSitePage({ section = null, onOpenMethod }) {
  const [remember, setRemember] = useState(() => remembersVisits());

  // Opened from a footer link: go straight to that part of the page.
  useEffect(() => {
    if (!section) return;
    const node = document.getElementById(`about-${section}`);
    if (node) node.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [section]);

  const toggleRemember = () => {
    const next = !remember;
    setRemembersVisits(next);
    setRemember(next);
  };

  return (
    <section className="overview-page about-site">
      <div className="page-intro">
        <div>
          <p className="section-eyebrow">About this site</p>
          <h2>What this site is, what it keeps, and where its data comes from</h2>
        </div>
        <p>
          Market Move Intelligence explains why Bitcoin and NVIDIA are moving and then measures, from real prices,
          what each piece of news actually did. This page sets out the ground rules.
        </p>
      </div>

      <div className="about-site__grid">
        <section className="panel about-site__part" id="about-advice">
          <h3>Not financial advice</h3>
          <ul className="about-site__list">
            <li>Everything here is for information and learning. Nothing on this site is a recommendation to buy, sell or hold anything.</li>
            <li>The site is not run by a licensed financial adviser and does not know your situation.</li>
            <li>How a kind of news moved a price before does not promise it will move it the same way again.</li>
            <li>Prices can be delayed, and the written summaries come from an AI that can be wrong. Each one links the headline it rests on so you can check.</li>
            <li>The site is meant for adults (18 and over).</li>
          </ul>
        </section>

        <section className="panel about-site__part" id="about-privacy">
          <h3>Privacy</h3>
          <ul className="about-site__list">
            <li>No account, no cookies, no ads, no tracking or analytics.</li>
            <li>
              While you read, your browser only talks to this site: even the font is served from here, so nothing about
              your visit goes to other companies.
            </li>
            <li>
              Clicking a headline takes you to the publisher&apos;s own site; its privacy rules apply there.
            </li>
            <li>
              The server that delivers the site may keep standard technical logs (such as the address a request came
              from and when) for a short time, only to keep the site running and secure.
            </li>
          </ul>

          <div className="about-site__setting">
            <div>
              <p className="about-site__setting-title">Flag what&apos;s new since my last visit</p>
              <p className="about-site__setting-text">
                Off unless you turn it on. When on, the time you last opened each asset is kept in this browser only -
                never sent anywhere - so the site can mark headlines that arrived since. Turning it off deletes it.
              </p>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={remember}
              className={`about-site__switch${remember ? " is-on" : ""}`}
              onClick={toggleRemember}
            >
              <span className="about-site__switch-knob" aria-hidden="true" />
              <span className="about-site__switch-label">{remember ? "On" : "Off"}</span>
            </button>
          </div>

          <p className="about-site__fine">
            Questions about privacy or this site: open an issue on the{" "}
            <a href="https://github.com/Pouria728/market-move-intelligence/issues" target="_blank" rel="noopener noreferrer">
              project&apos;s GitHub page
            </a>
            .
          </p>
        </section>

        <section className="panel about-site__part about-site__part--wide" id="about-sources">
          <h3>Where the data comes from</h3>
          <p className="about-site__fine">
            Every number and headline comes from one of these. How they are combined into verdicts is on{" "}
            <button type="button" className="about-site__inline-link" onClick={onOpenMethod}>
              How we measure
            </button>
            .
          </p>
          <ul className="about-site__sources">
            {Object.entries(DATA_SOURCES).map(([id, source]) => (
              <li key={id}>
                <p className="about-site__source-name">
                  {source.url ? (
                    <a href={source.url} target="_blank" rel="noopener noreferrer">
                      {source.name}
                    </a>
                  ) : (
                    source.name
                  )}
                </p>
                <p className="about-site__source-text">{source.provides}</p>
                {source.note ? <p className="about-site__source-note">{source.note}</p> : null}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </section>
  );
}
