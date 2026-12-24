import React from "react";
import Explain from "./Explain";
import AssetEvidenceStrip from "./AssetEvidenceStrip";
import StoriesAndNeighbours from "./StoriesAndNeighbours";
import MarketPulse from "./MarketPulse";
import BusinessSnapshot from "./BusinessSnapshot";
import WeekBreakdown from "./WeekBreakdown";
import { OutlookSection, RisksSection, WatchSection, WhatChanged } from "./MoodSections";
import AssetIcon from "./AssetIcon";
import AiFreshness from "./AiFreshness";
import { SourcesLine } from "./ClaimSources";
import PriceAsOf from "./PriceAsOf";
import useCountUp from "../hooks/useCountUp";
import usePriceStats, { PRICE_RANGE_OPTIONS } from "../hooks/usePriceStats";
import { handleSpotlightMove } from "../utils/spotlight";
import ConfidenceCalibration from "./ConfidenceCalibration";
import MacroTakeaway from "./MacroTakeaway";
import RangeToggle from "./RangeToggle";
import Tooltip from "./Tooltip";
import { changeClass } from "../utils/changeDirection";
import ChangeSymbol from "./ChangeSymbol";
import {
  confidenceNumberDescription,
  formatPercent,
  getCalibratedConfidence,
  heroConfidenceDescription,
  tagDescription
} from "../utils/impactFormat";

function rangeLabelFor(hours) {
  return PRICE_RANGE_OPTIONS.find((option) => option.hours === hours)?.label || "24H";
}

function formatCurrency(value, digits = 2) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  }).format(value);
}

export default function AssetDetail({ asset, macroRows, onBack, onOpenNews }) {
  const priceDigits = asset.symbol === "BTC" ? 0 : 2;
  const animatedPrice = useCountUp(asset.currentPrice);
  const animatedConfidence = useCountUp(asset.confidence);
  const confidenceCalibrated = getCalibratedConfidence(asset.confidence, asset.moodTrackRecord?.confidenceBreakdown);
  const confidenceIsUnverified = !confidenceCalibrated || !confidenceCalibrated.isReliable;
  const { hours: rangeHours, setHours: setRangeHours, stats: rangeStats } = usePriceStats(asset.symbol, {
    avgPrice: asset.avgPrice,
    maxPrice: asset.maxPrice,
    minPrice: asset.minPrice
  });
  const rangeLabel = rangeLabelFor(rangeHours);

  return (
    <section
      className={`detail-page detail-page--${asset.id}`}
      style={{
        "--asset-accent": asset.accent,
        "--asset-accent-soft": asset.accentSoft,
        "--asset-accent-strong": asset.accentStrong,
        "--asset-ai-accent": asset.aiAccent
      }}
    >
      <div className="detail-toolbar">
        <button className="back-button" type="button" onClick={onBack}>
          ← Back to Overview
        </button>
      </div>

      <div className="detail-hero spotlight" onMouseMove={handleSpotlightMove}>
        <div className="spotlight__glow" aria-hidden="true" />
        <div className="detail-hero__identity">
          <AssetIcon symbol={asset.symbol} size={48} />
          <div>
            <div className="asset-card__name-line">
              <h2>{asset.name}</h2>
              <span>{asset.symbol}</span>
            </div>
            <div className="asset-card__price-line">
              <strong>{formatCurrency(animatedPrice, priceDigits)}</strong>
              <p className={`asset-change ${changeClass(asset.change24h)}`}>
                <ChangeSymbol value={asset.change24h} /> {formatPercent(asset.change24h)}{" "}
                <span>(24h)</span>
              </p>
            </div>
            <PriceAsOf time={asset.currentPriceTime} market={asset.market} symbol={asset.symbol} />
          </div>
        </div>

        <div className="detail-hero__spark">
          <div className="detail-badge">
            <span>Market Mood / Phase</span>
            <strong>{asset.marketMood}</strong>
          </div>
          <div className="detail-confidence">
            <div
              className={`confidence-meter__label${confidenceIsUnverified ? " confidence-meter__label--unverified" : ""}`}
            >
              <Tooltip text={heroConfidenceDescription(asset.name)}>
                <span>How sure the AI is</span>
              </Tooltip>
              <Tooltip
                text={confidenceNumberDescription(asset.confidence, asset.moodTrackRecord?.confidenceBreakdown)}
              >
                <strong>{Math.round(animatedConfidence)}%</strong>
              </Tooltip>
            </div>
            <Tooltip
              text={confidenceNumberDescription(asset.confidence, asset.moodTrackRecord?.confidenceBreakdown)}
              block
            >
              <div className="confidence-meter__track">
                <div
                  className={`confidence-meter__fill${confidenceIsUnverified ? " confidence-meter__fill--unverified" : ""}`}
                  style={{ width: `${Math.max(0, Math.min(100, animatedConfidence))}%` }}
                />
              </div>
            </Tooltip>
            <ConfidenceCalibration
              confidencePercent={asset.confidence}
              confidenceBreakdown={asset.moodTrackRecord?.confidenceBreakdown}
            />
          </div>
        </div>

        <div className="detail-hero__stats">
          <div className="detail-hero__stats-toggle">
            <RangeToggle hours={rangeHours} onChange={setRangeHours} />
          </div>
          <div className="detail-stat">
            <span>Avg Price ({rangeLabel})</span>
            <strong>{formatCurrency(rangeStats.avgPrice, priceDigits)}</strong>
          </div>
          <div className="detail-stat">
            <span>Max Price ({rangeLabel})</span>
            <strong className="positive">{formatCurrency(rangeStats.maxPrice, priceDigits)}</strong>
          </div>
          <div className="detail-stat">
            <span>Min Price ({rangeLabel})</span>
            <strong className="negative">{formatCurrency(rangeStats.minPrice, priceDigits)}</strong>
          </div>
        </div>
      </div>

      <MarketPulse asset={asset} />

      <AssetEvidenceStrip asset={asset} onOpenNews={onOpenNews} />

      <WeekBreakdown asset={asset} />

      <BusinessSnapshot asset={asset} />

      <StoriesAndNeighbours asset={asset} />

      {/* Reading order 1 -> 6 in rows: 1|2 and 3|4 side by side (each pair
          the same height), then the outlook and watch list at full width,
          where their cards sit side by side instead of stacking into one
          long column. */}
      <AiFreshness asset={asset} className="ai-freshness--banner" />
      <div className="detail-story">
          <section className="panel detail-section">
            <p className="detail-section__index">1. Current situation</p>
            <p><Explain text={asset.currentSituation} /></p>
            <SourcesLine symbol={asset.symbol} />
            <WhatChanged asset={asset} />
          </section>

          <section className="panel detail-section">
            <p className="detail-section__index">2. Why it is moving</p>
            <ul className="bullet-list">
              {asset.whyMovingPoints.map((point) => (
                <li key={point}><Explain text={point} /></li>
              ))}
            </ul>
          </section>

          <section className="panel detail-section">
            <p className="detail-section__index">3. Real-world / global context</p>
            <div className="tag-row">
              {asset.contextTags.map((tag) => (
                <Tooltip key={tag.label} text={tagDescription(tag.label)}>
                  <span className={`tag tag--${tag.tone}`}>{tag.label}</span>
                </Tooltip>
              ))}
            </div>
            <p><Explain text={asset.realWorldContext} /></p>
            <MacroTakeaway asset={asset} macroRows={macroRows} />
          </section>

          <RisksSection asset={asset} />
          <OutlookSection asset={asset} wide />
          <WatchSection asset={asset} wide />
      </div>

    </section>
  );
}
