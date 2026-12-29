import React, { useEffect, useRef, useState } from "react";
import NewsImpactHistory from "./NewsImpactHistory";
import { getNewsHistory } from "../api/dashboardApi";
import { useRefreshKey } from "../hooks/useRefresh";

/**
 * Its own page for the headline history, one click from the header - so
 * nobody has to know it is hiding at the bottom of an asset's full analysis.
 * Reuses the same NewsImpactHistory feed (filters, weekly highlights, track
 * record), just with a deeper history and an asset switch on top.
 */
export default function NewsHistoryPage({ assets, assetId, onAssetChange }) {
  const asset = assets.find((item) => item.id === assetId) || assets[0];
  const [history, setHistory] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const refreshKey = useRefreshKey();
  const loadedFor = useRef(null);

  useEffect(() => {
    if (!asset) {
      return undefined;
    }

    let isMounted = true;
    // Skeleton only for a new asset; a background refresh swaps the data in place.
    if (loadedFor.current !== asset.symbol) {
      setIsLoading(true);
      loadedFor.current = asset.symbol;
    }
    setError(null);

    getNewsHistory(asset.symbol)
      .then((result) => {
        if (isMounted) {
          setHistory(result);
        }
      })
      .catch((err) => {
        console.error("News history API error:", err);
        if (isMounted) {
          setError("Could not load the news history.");
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [asset?.symbol, attempt, refreshKey]);

  if (!asset) {
    return null;
  }

  const priceDigits = asset.symbol === "BTC" ? 0 : 2;

  return (
    <section
      className="overview-page news-page"
      style={{
        "--asset-accent": asset.accent,
        "--asset-accent-soft": asset.accentSoft,
        "--asset-accent-strong": asset.accentStrong,
        "--asset-ai-accent": asset.aiAccent
      }}
    >
      <div className="page-intro">
        <div>
          <p className="section-eyebrow">News history</p>
          <h2>Every headline, and what it did</h2>
          <div className="page-intro__meta">
            <div className="asset-switch" role="tablist" aria-label="Choose asset">
              {assets.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={item.id === asset.id}
                  className={`asset-switch__option${item.id === asset.id ? " is-active" : ""}`}
                  style={{ "--switch-accent": item.accent }}
                  onClick={() => onAssetChange(item.id)}
                >
                  <i aria-hidden="true" />
                  {item.name}
                </button>
              ))}
            </div>
          </div>
        </div>
        <p>
          Each headline the AI read, the call it made, and how price actually moved in the hour and the day
          after - measured against the wider market, so a move the whole market made isn't credited to the news.
        </p>
      </div>

      <section className="panel news-page__panel">
        {isLoading ? (
          <div className="news-page__loading" aria-busy="true">
            <span className="skeleton skeleton--block" />
            <span className="skeleton skeleton--line" />
            <span className="skeleton skeleton--line" />
            <span className="skeleton skeleton--line skeleton--short" />
            <span className="skeleton skeleton--block" />
          </div>
        ) : error ? (
          <div className="load-error" role="alert">
            <strong>{error}</strong>
            <p>The data service may be offline. Make sure the backend is running, then try again.</p>
            <button type="button" className="section-badge" onClick={() => setAttempt((n) => n + 1)}>
              Try again
            </button>
          </div>
        ) : (
          <NewsImpactHistory
            key={asset.id}
            impactList={history.newsImpact}
            trackRecord={history.trackRecord}
            weeklyHighlights={history.weeklyHighlights}
            missing={history.missing}
            priceDigits={priceDigits}
            assetName={asset.name}
            symbol={asset.symbol}
            onRecord={history.onRecord}
          />
        )}
      </section>
    </section>
  );
}
