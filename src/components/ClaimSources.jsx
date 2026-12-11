import React, { useEffect, useState } from "react";
import { getClaimSources } from "../api/dashboardApi";

// Where did the AI get that? Links each claim in the latest AI summary to the
// headline it most likely came from (backend claim_sources.py). A claim with
// no clear match says so instead of showing a weak link.

const pending = {};

function load(symbol) {
  if (!pending[symbol]) {
    pending[symbol] = getClaimSources(symbol).catch((error) => {
      delete pending[symbol];
      throw error;
    });
  }
  return pending[symbol];
}

export function useClaimSources(symbol) {
  const [data, setData] = useState(null);
  useEffect(() => {
    let isMounted = true;
    load(symbol)
      .then((d) => isMounted && setData(d))
      .catch((error) => console.error("Claim sources API error:", error));
    return () => {
      isMounted = false;
    };
  }, [symbol]);
  return data;
}

function outletName(source) {
  return (source.source || "Source").replace(/\.com$/i, "");
}

function SourceLink({ source }) {
  const label = outletName(source);
  return source.url ? (
    <a href={source.url} target="_blank" rel="noreferrer" title={source.title}>
      {label}
    </a>
  ) : (
    label
  );
}

// One line under "What is happening now": the outlets behind its sentences.
export function SourcesLine({ symbol }) {
  const data = useClaimSources(symbol);
  if (!data || !data.claims) return null;
  const now = data.claims.filter((c) => c.part === "now");
  if (now.length === 0) return null;
  // One link per outlet (several sentences often come from the same one).
  const seen = new Set();
  const sources = now
    .map((c) => c.source)
    .filter((s) => s && !seen.has(outletName(s)) && seen.add(outletName(s)));
  const missing = now.filter((c) => !c.source).length;

  return (
    <p className="claim-sources">
      <b className="claim-sources__label">Sources:</b>{" "}
      {sources.length > 0
        ? sources.map((s, i) => (
            <React.Fragment key={s.url || s.title}>
              {i > 0 ? " · " : null}
              <SourceLink source={s} />
            </React.Fragment>
          ))
        : "none found"}
      {missing > 0
        ? ` · ${missing} ${missing === 1 ? "sentence has" : "sentences have"} no matching headline`
        : null}
    </p>
  );
}

// Under one risk or opportunity: the headline it came from, or an honest note.
export function ClaimSource({ data, text }) {
  if (!data || !data.claims) return null;
  const claim = data.claims.find((c) => c.text === text);
  if (!claim) return null;
  if (!claim.source) {
    return <p className="claim-sources claim-sources--none">No matching headline in the news this summary was written from.</p>;
  }
  const s = claim.source;
  return (
    <p className="claim-sources">
      <b className="claim-sources__label">Source:</b>{" "}
      {s.url ? (
        <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
      ) : (
        s.title
      )}
      {s.source ? ` (${outletName(s)})` : null}
    </p>
  );
}
