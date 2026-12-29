import React, { useEffect, useState } from "react";
import {
  getAssetDetail, getCrowdMood, getMethod, getWeekBreakdown
} from "../api/dashboardApi";
import AssetEvents from "../components/AssetEvents";
import AssetEvidenceStrip from "../components/AssetEvidenceStrip";
import AssetIcon from "../components/AssetIcon";
import BusinessSnapshot from "../components/BusinessSnapshot";
import ChangeSymbol from "../components/ChangeSymbol";
import FearGreedMeter from "../components/FearGreedMeter";
import MethodPage from "../components/MethodPage";
import NewsHistoryPage from "../components/NewsHistoryPage";
import SiteFooter from "../components/SiteFooter";
import SourceCredit from "../components/SourceCredit";
import WeekBreakdown, { verdict } from "../components/WeekBreakdown";
import { dismissBootScreen } from "../utils/bootScreen";
import { changeClass } from "../utils/changeDirection";
import { formatPercent, headlineTakeaway } from "../utils/impactFormat";
import { fearGreedText } from "../utils/pulseFormat";
import DemoAbout from "./DemoAbout";
import { demoTakenAt } from "./demoData";
import "./demo.css";

// The public demo: the project's own results from a dated snapshot, using the
// same screens as the full site. What the sources don't allow to be shown
// publicly is left out and listed on the "About this demo" page.

const REPO = "https://github.com/Pouria728/market-move-intelligence";
const SYMBOLS = ["BTC", "NVDA"];

function sum(rows, read) {
  return rows.reduce((total, row) => total + (read(row) || 0), 0);
}

function Results({ method }) {
  const assets = method.Assets;
  const clear = sum(assets, (a) => a.Clear_Moves);
  const tiles = [
    [sum(assets, (a) => a.Headlines).toLocaleString("en-US"), "headlines measured", "price before, an hour after and a day after"],
    [sum(assets, (a) => a.Price_Moves).toLocaleString("en-US"), "separate price moves", "headlines that came out together count once"],
    [String(clear), "clear moves", "bigger than ordinary ups and downs, after taking the market out"],
    [
      `${sum(assets, (a) => a.Right)} of ${clear}`,
      "called right by the AI",
      `the simplest guess gets ${sum(assets, (a) => a.Baseline?.Guess_Right)} - too close to rule out luck yet`
    ]
  ];
  const sure = assets.some((a) => a.Baseline?.Verdict !== "not_clearly");
  if (sure) tiles[3][2] = `the simplest guess gets ${sum(assets, (a) => a.Baseline?.Guess_Right)}`;
  return (
    <ul className="demo-results">
      {tiles.map(([value, label, note]) => (
        <li key={label} className="panel">
          <strong>{value}</strong>
          <span>{label}</span>
          <small>{note}</small>
        </li>
      ))}
    </ul>
  );
}

function Change({ asset }) {
  return (
    <p className={`asset-change ${changeClass(asset.change24h)}`}>
      <ChangeSymbol value={asset.change24h} /> {formatPercent(asset.change24h)} <span>(24 hours to the snapshot)</span>
    </p>
  );
}

function Name({ asset }) {
  return (
    <div className="demo-name">
      <AssetIcon symbol={asset.symbol} size={48} />
      <div>
        <div className="asset-card__name-line">
          <h2>{asset.name}</h2>
          <span>{asset.symbol}</span>
        </div>
        <Change asset={asset} />
      </div>
    </div>
  );
}

function OverviewCard({ asset, week, onOpen }) {
  const top = asset.weeklyHighlights[0];
  return (
    <article className="panel demo-card">
      <Name asset={asset} />
      {week?.available ? (
        <div>
          <p className="detail-section__index">Whose move was it this week?</p>
          <p>{verdict(week)}</p>
        </div>
      ) : null}
      {top ? (
        <div>
          <p className="detail-section__index">Biggest move this week, and the headline before it</p>
          <p>
            <a href={top.sourceUrl} target="_blank" rel="noreferrer">{top.title}</a> ({top.displayTime}).{" "}
            <strong>{formatPercent(top.change24hPercent ?? top.change1hPercent)}</strong> compared with its peers.{" "}
            {headlineTakeaway(top, asset.name)}
          </p>
        </div>
      ) : null}
      <AssetEvents symbol={asset.symbol} name={asset.name} />
      <button type="button" className="ghost-button" onClick={onOpen}>
        Open {asset.name} →
      </button>
    </article>
  );
}

function FearGreed() {
  const [reading, setReading] = useState(null);
  useEffect(() => {
    getCrowdMood("BTC").then((mood) => setReading(mood.fearGreed)).catch((error) => console.error(error));
  }, []);
  if (!reading) return null;
  const text = fearGreedText(reading);
  return (
    <section className="panel demo-mood">
      <p className="detail-section__index">How crypto traders felt on the snapshot day</p>
      <p>{text.sentence}</p>
      <FearGreedMeter fearGreed={reading} />
      <SourceCredit source="alternative" />
    </section>
  );
}

function DetailPage({ asset, onOpenNews }) {
  return (
    <section className="asset-detail demo-detail" style={{ "--asset-accent": asset.accent, "--asset-accent-soft": asset.accentSoft }}>
      <div className="panel"><Name asset={asset} /></div>
      <WeekBreakdown asset={asset} />
      <AssetEvidenceStrip asset={asset} onOpenNews={onOpenNews} />
      {asset.symbol === "BTC" ? <FearGreed /> : <BusinessSnapshot asset={asset} />}
    </section>
  );
}

export default function DemoApp() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  // "overview", "method", "about", "news:BTC" or "BTC"
  const [page, setPage] = useState("overview");

  useEffect(() => {
    Promise.all([
      Promise.all(SYMBOLS.map(getAssetDetail)),
      Promise.all(SYMBOLS.map(getWeekBreakdown)),
      getMethod(),
      demoTakenAt()
    ])
      .then(([assets, weeks, method, takenAt]) => setData({ assets, weeks, method, takenAt }))
      .catch((error) => {
        console.error("Demo data error:", error);
        setFailed(true);
      })
      .finally(dismissBootScreen);
  }, []);

  function open(next) {
    setPage(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const newsSymbol = page.startsWith("news:") ? page.slice(5) : null;
  const detail = data?.assets.find((asset) => asset.symbol === page);
  const taken = data
    ? new Date(data.takenAt).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })
    : "";
  const menu = [
    ["overview", "Overview", page === "overview"],
    ...SYMBOLS.map((symbol) => [symbol, symbol, page === symbol]),
    ["news:BTC", "News history", Boolean(newsSymbol)],
    ["method", "How we measure", page === "method"],
    ["about", "About this demo", page === "about"]
  ];

  return (
    <div className="app is-ready">
      <div className="app-ambient" aria-hidden="true">
        <span className="app-ambient__violet" />
        <span className="app-ambient__blue" />
        <span className="app-ambient__cyan" />
      </div>
      <header className="app-header demo-header">
        <div className="brand-block">
          <div className="brand-row">
            <h1>Market Move Intelligence</h1>
            <span>Measures what each headline did to the price - and grades its own AI.</span>
          </div>
        </div>
        <nav className="main-nav" aria-label="Primary">
          {menu.map(([id, label, active]) => (
            <button key={id} type="button" className={active ? "is-active" : ""} aria-current={active ? "page" : undefined}
              disabled={!data} onClick={() => open(id)}>
              {label}
            </button>
          ))}
        </nav>
      </header>

      {data ? (
        <p className="site-notice demo-notice" role="note">
          <strong>Demo - a snapshot from {taken}, not live.</strong> Every number here was really measured. Headline
          texts, price levels and the AI&apos;s written summaries are left out because their sources don&apos;t clearly allow
          showing them publicly.{" "}
          <button type="button" onClick={() => open("about")}>What is left out, and why</button>
        </p>
      ) : null}

      <main className="app-main">
        {failed ? (
          <div className="load-error" role="alert">
            <strong>The demo data could not be loaded.</strong>
            <p>
              Reload the page to try again, or see the <a href={REPO}>project on GitHub</a>.
            </p>
          </div>
        ) : !data ? null : page === "method" ? (
          <MethodPage onOpenNews={() => open("news:BTC")} />
        ) : page === "about" ? (
          <DemoAbout taken={taken} />
        ) : newsSymbol ? (
          <NewsHistoryPage assets={data.assets} assetId={data.assets.find((a) => a.symbol === newsSymbol).id}
            onAssetChange={(id) => setPage(`news:${data.assets.find((a) => a.id === id).symbol}`)} />
        ) : detail ? (
          <DetailPage key={detail.symbol} asset={detail} onOpenNews={() => open(`news:${detail.symbol}`)} />
        ) : (
          <section className="overview-page">
            <div className="page-intro">
              <div>
                <p className="section-eyebrow">Overview</p>
                <h2>How often does news really move Bitcoin and NVIDIA?</h2>
              </div>
              <p>
                After each headline the system measures the price, takes out what the wider market did, and checks
                whether the AI&apos;s call was right.
              </p>
            </div>
            <Results method={data.method} />
            <div className="demo-cards">
              {data.assets.map((asset, i) => (
                <OverviewCard key={asset.symbol} asset={asset} week={data.weeks[i]} onOpen={() => open(asset.symbol)} />
              ))}
            </div>
          </section>
        )}
      </main>

      <SiteFooter onOpenAbout={() => open("about")} onOpenMethod={() => open("method")} />
    </div>
  );
}
