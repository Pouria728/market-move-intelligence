import React, { useEffect, useState } from "react";
import { getClaimSources } from "../api/dashboardApi";
import { useRefreshKey } from "../hooks/useRefresh";

// Where did the AI get that? Links each claim in the latest AI summary to the
// headline it most likely came from (backend claim_sources.py). A claim with
// no clear match says so instead of showing a weak link.

const pending = {};

// Shared by every claim on the page; one request per asset per refresh.
function load(symbol, refreshKey) {
  const key = `${symbol}:${refreshKey}`;
  if (!pending[key]) {
    pending[key] = getClaimSources(symbol).catch((error) => {
      delete pending[key];
      throw error;
    });
  }
  return pending[key];
}

export function useClaimSources(symbol) {
  const [data, setData] = useState(null);
  const refreshKey = useRefreshKey();
  useEffect(() => {
    let isMounted = true;
    load(symbol, refreshKey)
      .then((d) => isMounted && setData(d))
      .catch((error) => console.error("Claim sources API error:", error));
    return () => {
      isMounted = false;
    };
  }, [symbol, refreshKey]);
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

// Under one risk or opportunity: the headline it came from. Points without a
// match are counted once for the whole section (UnmatchedNote) rather than
// repeating the same sentence under each of them.
export function ClaimSource({ data, text }) {
  if (!data || !data.claims) return null;
  const claim = data.claims.find((c) => c.text === text);
  if (!claim || !claim.source) return null;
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

// One honest line for a section: how many of its points had no headline behind them.
export function UnmatchedNote({ data, texts }) {
  if (!data || !data.claims || texts.length === 0) return null;
  const wanted = new Set(texts);
  const missing = data.claims.filter((c) => wanted.has(c.text) && !c.source).length;
  if (missing === 0) return null;
  const total = texts.length;
  return (
    <p className="claim-sources claim-sources--none">
      {missing === total
        ? total === 1
          ? "No matching headline was found for this point in the news this summary was written from."
          : `No matching headline was found for any of these ${total} points in the news this summary was written from.`
        : `${missing} of these ${total} points had no matching headline in the news this summary was written from.`}
    </p>
  );
}
