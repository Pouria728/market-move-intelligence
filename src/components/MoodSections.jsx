import React from "react";
import Explain from "./Explain";
import { ClaimSource, UnmatchedNote, useClaimSources } from "./ClaimSources";
import WatchFollowup from "./WatchFollowup";

// Sections 4-6 of the asset page. Newer mood summaries come structured
// (asset.structuredMood); older ones only have flat text, so each section
// falls back to its original layout for those.

function StatusChip({ status }) {
  const isNew = status === "new";
  return (
    <em
      className={`status-chip status-chip--${isNew ? "new" : "ongoing"}`}
      title={isNew ? "Appeared since the last summary" : "Has been in play for a while"}
    >
      {isNew ? "New" : "Ongoing"}
    </em>
  );
}

function TaggedList({ items, sources }) {
  return (
    <ul className="bullet-list bullet-list--compact tagged-list">
      {items.map((item) => (
        <li key={item.text}>
          <StatusChip status={item.status} />
          <div>
            <p><Explain text={item.text} /></p>
            <ClaimSource data={sources} text={item.text} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function RisksSection({ asset }) {
  const mood = asset.structuredMood;
  const structured = mood && (mood.risks.length > 0 || mood.opportunities.length > 0);
  const sources = useClaimSources(asset.symbol);

  return (
    <section className="panel detail-section">
      <p className="detail-section__index">4. Risks and opportunities</p>
      <div className="detail-split">
        <div>
          <span>Risks</span>
          {structured ? (
            <TaggedList items={mood.risks} sources={sources} />
          ) : (
            <ul className="bullet-list bullet-list--compact">
              {asset.risks.map((risk) => (
                <li key={risk}><Explain text={risk} /></li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <span>Opportunities</span>
          {structured ? (
            <TaggedList items={mood.opportunities} sources={sources} />
          ) : (
            <ul className="bullet-list bullet-list--compact">
              {asset.opportunities.map((opportunity) => (
                <li key={opportunity}>{opportunity}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
      {structured ? (
        <UnmatchedNote
          data={sources}
          texts={[...mood.risks, ...mood.opportunities].map((item) => item.text)}
        />
      ) : null}
    </section>
  );
}

function Scenario({ label, tone, scenario }) {
  if (!scenario.text) {
    return null;
  }
  return (
    <article className={`scenario scenario--${tone}`}>
      <span>{label}</span>
      <p><Explain text={scenario.text} /></p>
      {scenario.trigger ? <p className="scenario__trigger">{scenario.trigger}</p> : null}
    </article>
  );
}

export function OutlookSection({ asset, wide = false }) {
  const mood = asset.structuredMood;
  const structured = mood && mood.scenarios.base.text;

  return (
    <section className={`panel detail-section${wide ? " detail-section--wide" : ""}`}>
      <p className="detail-section__index">5. Outlook / future scenarios</p>
      {structured ? (
        <>
          <div className="scenario-grid">
            <Scenario label="Most likely" tone="base" scenario={mood.scenarios.base} />
            <Scenario label="If things go better" tone="better" scenario={mood.scenarios.better} />
            <Scenario label="If things go worse" tone="worse" scenario={mood.scenarios.worse} />
          </div>
          {mood.caseForUp || mood.caseForDown ? (
            <div className="detail-split case-split">
              {mood.caseForUp ? (
                <div>
                  <span>Why it could rise</span>
                  <p>{mood.caseForUp}</p>
                </div>
              ) : null}
              {mood.caseForDown ? (
                <div>
                  <span>Why it could fall</span>
                  <p>{mood.caseForDown}</p>
                </div>
              ) : null}
            </div>
          ) : null}
        </>
      ) : (
        <div className="scenario-grid">
          <article>
            <span>Base case</span>
            <p><Explain text={asset.outlook.base} /></p>
          </article>
          <article>
            <span>Bull case</span>
            <p><Explain text={asset.outlook.bull} /></p>
          </article>
          <article>
            <span>Bear case</span>
            <p><Explain text={asset.outlook.bear} /></p>
          </article>
        </div>
      )}
    </section>
  );
}

export function WatchSection({ asset, wide = false }) {
  const items = asset.structuredMood?.watchItems || [];

  return (
    <section className={`panel detail-section${wide ? " detail-section--wide" : ""}`}>
      <p className="detail-section__index">6. What to watch next</p>
      {items.length > 0 ? (
        <ul className="watch-items">
          {items.map((item) => (
            <li key={item.item} className="watch-item">
              <div className="watch-item__head">
                <p className="watch-item__title">{item.item}</p>
                {item.when ? <em className="watch-item__when">{item.when}</em> : null}
              </div>
              {item.goodSign ? (
                <p className="watch-item__sign watch-item__sign--good">
                  <b>Good sign:</b> {item.goodSign}
                </p>
              ) : null}
              {item.badSign ? (
                <p className="watch-item__sign watch-item__sign--bad">
                  <b>Bad sign:</b> {item.badSign}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : (
        <ul className="watch-list">
          {asset.watchNext.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      <WatchFollowup symbol={asset.symbol} assetName={asset.name} />
    </section>
  );
}

// One line under "Current situation": what is different from the previous
// summary, so a returning reader sees the change first.
export function WhatChanged({ asset }) {
  const text = asset.structuredMood?.whatChanged;
  if (!text) {
    return null;
  }
  return (
    <div className="what-changed">
      <b>What changed</b>
      <p><Explain text={text} /></p>
    </div>
  );
}
