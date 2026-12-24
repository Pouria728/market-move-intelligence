import React, { useEffect, useMemo, useRef, useState } from "react";
import AboutPanel from "./components/AboutPanel";
import AboutSitePage from "./components/AboutSitePage";
import AssetCard from "./components/AssetCard";
import AtAGlance, { AtAGlanceSkeleton } from "./components/AtAGlance";
import AssetDetail from "./components/AssetDetail";
import DataFreshnessBadge from "./components/DataFreshnessBadge";
import NewsHistoryPage from "./components/NewsHistoryPage";
import MethodPage from "./components/MethodPage";
import RefreshButton from "./components/RefreshButton";
import SiteFooter from "./components/SiteFooter";
import { RefreshContext } from "./hooks/useRefresh";
import useMacroSnapshot from "./hooks/useMacroSnapshot";
import { getAssetDetail, getOverviewAssets } from "./api/dashboardApi";
import { markVisited } from "./utils/lastVisit";
import { dismissBootScreen } from "./utils/bootScreen";

// Prices are saved every few minutes; an open page follows along on its own.
const AUTO_REFRESH_MS = 5 * 60 * 1000;
// Coming back to the tab after a while fetches at once instead of waiting.
const VISIBLE_REFRESH_MS = 2 * 60 * 1000;

function BrandMark() {
  return (
    <div className="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 32 32">
        <circle cx="16" cy="16" r="15" />
        <path d="M4 18h4l3-8 5 12 4-9 2 5h6" />
      </svg>
    </div>
  );
}

// The assets the dashboard covers, shown in the menu before the data arrives.
const PLACEHOLDER_SYMBOLS = ["BTC", "NVDA"];

// Placeholder shaped like an asset card, shown while data is on its way -
// the page keeps its layout instead of jumping when the real card lands.
function SkeletonCard() {
  return (
    <div className="skeleton-card" aria-hidden="true">
      <div className="skeleton-row">
        <span className="skeleton skeleton--pill" />
        <span className="skeleton skeleton--pill" />
      </div>
      <div className="skeleton-row skeleton-row--title">
        <span className="skeleton skeleton--icon" />
        <div className="skeleton-stack">
          <span className="skeleton skeleton--heading" />
          <span className="skeleton skeleton--price" />
        </div>
      </div>
      <span className="skeleton skeleton--block" />
      <div className="skeleton-columns">
        <div className="skeleton-stack">
          <span className="skeleton skeleton--line" />
          <span className="skeleton skeleton--line" />
          <span className="skeleton skeleton--line skeleton--short" />
        </div>
        <div className="skeleton-stack">
          <span className="skeleton skeleton--line" />
          <span className="skeleton skeleton--line" />
          <span className="skeleton skeleton--line skeleton--short" />
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [assets, setAssets] = useState([]);
  const [selectedAssetId, setSelectedAssetId] = useState(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState(null);
  // Which asset the News history page is showing; null = not on that page.
  const [newsAssetId, setNewsAssetId] = useState(null);
  const [showMethod, setShowMethod] = useState(false);
  // "About this site" page; the value is the part to scroll to (or "top").
  const [aboutSection, setAboutSection] = useState(null);
  // Goes up whenever the page should fetch fresh data: every few minutes,
  // on coming back to the tab, or on the Refresh button. Everything that
  // fetches lists it as a dependency and swaps new data in without a flash.
  const [refreshKey, setRefreshKey] = useState(0);
  const lastRefresh = useRef(Date.now());
  const detailLoadedFor = useRef(null);

  function refresh() {
    lastRefresh.current = Date.now();
    setRefreshKey((key) => key + 1);
  }

  useEffect(() => {
    const id = setInterval(refresh, AUTO_REFRESH_MS);
    function onVisible() {
      if (document.visibilityState === "visible" && Date.now() - lastRefresh.current > VISIBLE_REFRESH_MS) {
        refresh();
      }
    }
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  const [overviewLoading, setOverviewLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);

  const [overviewError, setOverviewError] = useState(null);
  // Flips once the boot screen has fully faded out - entrance animations
  // and number count-ups wait for it, so they play where they can be seen
  // instead of behind the loader.
  const [isReady, setIsReady] = useState(false);
  const [detailError, setDetailError] = useState(null);

  // Shared by both assets (it's the same broad market for either one), so
  // it's fetched once here instead of once per AssetCard/AssetDetail.
  const { rows: macroRows } = useMacroSnapshot(24);

  const selectedAsset = useMemo(() => {
    if (!selectedAssetId) {
      return null;
    }

    return selectedAssetDetail;
  }, [selectedAssetId, selectedAssetDetail]);

  useEffect(() => {
    let isMounted = true;

    const isRefresh = refreshKey > 0;

    async function loadOverview() {
      try {
        if (!isRefresh) setOverviewLoading(true);
        setOverviewError(null);

        const overviewAssets = await getOverviewAssets();

        if (isMounted) {
          setAssets(overviewAssets);
        }
      } catch (error) {
        console.error("Overview API error:", error);

        // A failed background refresh keeps the page as it was.
        if (isMounted && !isRefresh) {
          setOverviewError("Could not load dashboard overview data.");
        }
      } finally {
        // Only the request that is still current may lift the boot screen -
        // a discarded one (StrictMode's double mount, an unmount) finishing
        // first would otherwise reveal an empty page while data is in flight.
        if (isMounted && !isRefresh) {
          setOverviewLoading(false);
          dismissBootScreen().then(() => {
            if (isMounted) {
              setIsReady(true);
            }
          });
        }
      }
    }

    loadOverview();

    return () => {
      isMounted = false;
    };
  }, [refreshKey]);

  useEffect(() => {
    if (!selectedAssetId) {
      setSelectedAssetDetail(null);
      setDetailError(null);
      setDetailLoading(false);
      detailLoadedFor.current = null;
      return;
    }

    let isMounted = true;
    // Same asset again = a background refresh: keep the page, swap the data.
    const isRefresh = detailLoadedFor.current === selectedAssetId;

    async function loadAssetDetail() {
      try {
        if (!isRefresh) {
          setDetailLoading(true);
          setSelectedAssetDetail(null);
        }
        setDetailError(null);

        const detail = await getAssetDetail(selectedAssetId);

        if (isMounted) {
          setSelectedAssetDetail(detail);
          detailLoadedFor.current = selectedAssetId;
        }
      } catch (error) {
        console.error("Asset detail API error:", error);

        if (isMounted) {
          setDetailError("Could not load asset detail data.");
        }
      } finally {
        if (isMounted) {
          setDetailLoading(false);
        }
      }
    }

    loadAssetDetail();

    return () => {
      isMounted = false;
    };
  }, [selectedAssetId, refreshKey]);

  function handleBackToOverview() {
    setSelectedAssetId(null);
    setNewsAssetId(null);
    setShowMethod(false);
    setAboutSection(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenAssetDetail(assetId) {
    markVisited(assetId);
    setNewsAssetId(null);
    setShowMethod(false);
    setAboutSection(null);
    setSelectedAssetId(assetId);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenMethod() {
    setSelectedAssetId(null);
    setNewsAssetId(null);
    setAboutSection(null);
    setShowMethod(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenAbout(section = "top") {
    setSelectedAssetId(null);
    setNewsAssetId(null);
    setShowMethod(false);
    setAboutSection(section);
    if (section === "top") window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenNews(assetId) {
    setSelectedAssetId(null);
    setShowMethod(false);
    setAboutSection(null);
    setNewsAssetId(assetId || newsAssetId || assets[0]?.id || null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <RefreshContext.Provider value={refreshKey}>
    <div className={`app${isReady ? " is-ready" : ""}`}>
      {/* Slow-breathing light behind the whole page - the same violet / blue
          / cyan as the boot screen, turned right down so it never competes
          with the text. Fixed, so it stays put while the content scrolls. */}
      <div className="app-ambient" aria-hidden="true">
        <span className="app-ambient__violet" />
        <span className="app-ambient__blue" />
        <span className="app-ambient__cyan" />
      </div>
      <header className="app-header">
        <div className="brand-block">
          <BrandMark />
          <div>
            <div className="brand-row">
              <h1>Market Move Intelligence</h1>
              <span>AI-powered insights to explain why BTC and NVDA are moving.</span>
            </div>
          </div>
        </div>

        <nav className="main-nav" aria-label="Primary">
          <button
            type="button"
            className={!selectedAssetId && !newsAssetId && !showMethod && !aboutSection ? "is-active" : ""}
            onClick={handleBackToOverview}
          >
            Overview
          </button>

          {assets.length > 0
            ? assets.map((asset) => (
                <button
                  key={asset.id}
                  type="button"
                  className={selectedAssetId === asset.id ? "is-active" : ""}
                  onClick={() => handleOpenAssetDetail(asset.id)}
                >
                  {asset.symbol}
                </button>
              ))
            : // Same buttons, disabled, while the data loads - so the menu
              // doesn't grow (and push the page down) when the data arrives.
              PLACEHOLDER_SYMBOLS.map((symbol) => (
                <button key={symbol} type="button" disabled>
                  {symbol}
                </button>
              ))}

          <button
            type="button"
            className={`main-nav__news${newsAssetId ? " is-active" : ""}`}
            onClick={() => handleOpenNews()}
            disabled={assets.length === 0}
          >
            News history
          </button>

          <button
            type="button"
            className={`main-nav__method${showMethod ? " is-active" : ""}`}
            onClick={handleOpenMethod}
          >
            How we measure
          </button>
        </nav>

        <div className="header-actions">
          <AboutPanel />
          <DataFreshnessBadge assets={assets} />
          <RefreshButton onRefresh={refresh} />
        </div>
      </header>

      <main className="app-main">
        {aboutSection ? (
          <AboutSitePage section={aboutSection} onOpenMethod={handleOpenMethod} />
        ) : showMethod ? (
          <MethodPage onOpenNews={handleOpenNews} />
        ) : newsAssetId ? (
          <NewsHistoryPage assets={assets} assetId={newsAssetId} onAssetChange={setNewsAssetId} />
        ) : !selectedAssetId ? (
          <section className="overview-page">
            {overviewLoading ? (
              <AtAGlanceSkeleton />
            ) : !overviewError ? (
              <AtAGlance assets={assets} macroRows={macroRows} />
            ) : null}

            {overviewLoading ? (
              <div className="overview-stack">
                <SkeletonCard />
                <SkeletonCard />
              </div>
            ) : overviewError ? (
              <div className="overview-stack">
                <div className="load-error" role="alert">
                  <strong>The market data could not be loaded.</strong>
                  <p>The data service may be offline. Make sure the backend is running, then try again.</p>
                  <button type="button" className="section-badge" onClick={() => window.location.reload()}>
                    Try again
                  </button>
                </div>
              </div>
            ) : (
              <div className="overview-stack">
                {assets.map((asset) => (
                  <AssetCard
                    key={asset.id}
                    asset={asset}
                    macroRows={macroRows}
                    onOpen={setSelectedAssetId}
                    onOpenNews={handleOpenNews}
                    ready={isReady}
                  />
                ))}
              </div>
            )}
          </section>
        ) : detailLoading ? (
          <section className="overview-page" aria-busy="true">
            <div className="page-intro">
              <div>
                <p className="section-eyebrow">Asset Detail</p>
                <h2>Loading full analysis</h2>
              </div>
              <p>Fetching news impact history, track record, and AI analysis.</p>
            </div>
            <SkeletonCard />
          </section>
        ) : detailError ? (
          <section className="overview-page">
            <div className="page-intro">
              <div>
                <p className="section-eyebrow">Asset Detail</p>
                <h2>Could not load asset detail</h2>
              </div>
              <p>{detailError}</p>
            </div>

            <button type="button" className="section-badge" onClick={handleBackToOverview}>
              Back to overview
            </button>
          </section>
        ) : selectedAsset ? (
          <AssetDetail
            asset={selectedAsset}
            macroRows={macroRows}
            onBack={handleBackToOverview}
            onOpenNews={handleOpenNews}
          />
        ) : null}
      </main>

      <SiteFooter onOpenAbout={handleOpenAbout} onOpenMethod={handleOpenMethod} />
    </div>
    </RefreshContext.Provider>
  );
}