import React from "react";
import AssetIcon from "./AssetIcon";
import ChangeSymbol from "./ChangeSymbol";
import useNow from "../hooks/useNow";
import { changeClass, changeDirection } from "../utils/changeDirection";
import { clockText, parseTime, summaryFreshness } from "../utils/freshness";
import { firstSentence, marketRelation } from "../utils/impactFormat";

function formatPrice(value, symbol) {
  const digits = symbol === "BTC" ? 0 : 2;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  }).format(value);
}

/**
 * The 10-second answer at the top of the overview: for each asset, the live
 * price and 24h change, how that move compares with the wider market
 * (measured), and the AI's one-line reason - with how old that line is.
 * Tapping a row jumps to that asset's full card below.
 */
// Same box, same rows, no data yet - shown while the overview loads so the
// cards below don't get pushed down when the real box arrives.
export function AtAGlanceSkeleton() {
  return (
    <section className="at-a-glance at-a-glance--loading" aria-hidden="true">
      <header className="at-a-glance__header">
        <h2>Right now</h2>
      </header>
      <div className="at-a-glance__rows">
        <span className="at-a-glance__row at-a-glance__row--skeleton skeleton" />
        <span className="at-a-glance__row at-a-glance__row--skeleton skeleton" />
      </div>
    </section>
  );
}

export default function AtAGlance({ assets, macroRows }) {
  const now = useNow(60 * 1000);
  if (!assets?.length) return null;

  const latest = Math.max(...assets.map((a) => parseTime(a.currentPriceTime) || 0));

  function jump(assetId) {
    document.getElementById(`asset-card-${assetId}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <section className="at-a-glance" aria-label="Right now">
      <header className="at-a-glance__header">
        <h2>Right now</h2>
        {latest ? <span>Prices as of {clockText(latest, now)}</span> : null}
      </header>

      <div className="at-a-glance__rows">
        {assets.map((asset) => {
          const relation = marketRelation(asset.change24h, macroRows);
          const why = firstSentence(asset.whyMoving, 200);
          const fresh = summaryFreshness(asset, now);
          const flat = changeDirection(asset.change24h) === "flat";
          return (
            <button
              key={asset.id}
              type="button"
              className={`at-a-glance__row at-a-glance__row--${asset.id}`}
              style={{ "--asset-accent": asset.accent, "--asset-accent-strong": asset.accentStrong }}
              onClick={() => jump(asset.id)}
            >
              <span className="at-a-glance__asset">
                <AssetIcon symbol={asset.symbol} size={22} className="at-a-glance__icon" />
                <strong>{asset.name}</strong>
                <span className="at-a-glance__price">{formatPrice(asset.currentPrice, asset.symbol)}</span>
                <span className={`at-a-glance__change ${changeClass(asset.change24h)}`}>
                  <ChangeSymbol value={asset.change24h} /> {flat ? "0.00" : Math.abs(asset.change24h).toFixed(2)}%
                  <small> 24h</small>
                </span>
                {asset.market?.open === false ? <span className="at-a-glance__closed">Market closed</span> : null}
              </span>
              {relation ? <span className="at-a-glance__relation">{relation}</span> : null}
              {why ? (
                <span className="at-a-glance__why">
                  <em>Why:</em> {why}
                  {fresh ? (
                    <small className={fresh.isOld ? "is-old" : ""}>
                      {" "}AI summary, {fresh.label.replace("AI summary written ", "")}
                      {fresh.isOld ? " - may be out of date" : ""}
                    </small>
                  ) : null}
                </span>
              ) : null}
              <span className="at-a-glance__go" aria-hidden="true">→</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
