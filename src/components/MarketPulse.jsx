import React, { useEffect, useRef, useState } from "react";
import PartUnavailable from "./PartUnavailable";
import Explain from "./Explain";
import { getAlignment, getCrowdMood, getLeverage, getMoneyFlow } from "../api/dashboardApi";
import FearGreedMeter from "./FearGreedMeter";
import SourceCredit from "./SourceCredit";
import { ActivityMeter, FALL_COLOR, MiniTable, RISE_COLOR, SplitBar } from "./PulseVisuals";
import { fearGreedText, moneyFlowText, spanText, stocktwitsText } from "../utils/pulseFormat";
import { formatPercent } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

// Every card follows the same pattern - one plain sentence, one small
// visual, a short table with the numbers behind it, then a note on the
// source - so the cards line up and read the same way.

const ACTIVITY_WORD = {
  much_above: "Far busier",
  above: "Busier",
  normal: "Usual",
  below: "Quieter",
  much_below: "Far quieter"
};

function compactNumber(value) {
  if (value === null || value === undefined) {
    return "—";
  }
  return new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(value);
}

function sessionDay(isoDate) {
  if (!isoDate) {
    return "";
  }
  return new Date(`${isoDate}T12:00:00`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}

function Skeleton() {
  return (
    <div className="pulse__reading" aria-hidden="true">
      <span className="skeleton skeleton--line" />
      <span className="skeleton skeleton--line skeleton--short" />
      <span className="skeleton skeleton--block" />
    </div>
  );
}

function Card({ title, children }) {
  return (
    <article className="pulse__card">
      <p className="detail-section__index">{title}</p>
      {children}
    </article>
  );
}

function TradingBody({ asset, flow }) {
  const text = moneyFlowText(asset.symbol, flow);
  if (!text) {
    return <p className="pulse__note">Trading data isn't available at the moment.</p>;
  }
  if (!flow?.available) {
    return <p className="pulse__sentence"><Explain text={text.sentence} /></p>;
  }

  const isBtc = asset.symbol === "BTC";
  const ratio = flow.activityRatio;
  const rows = isBtc
    ? [
        { name: "Traded, last 24 hours", value: `${compactNumber(flow.currentVolume)} BTC` },
        { name: "Usual for these 24 hours", value: `${compactNumber(flow.typicalVolume)} BTC` },
        { name: "Compared with usual", value: ratio !== null ? `${ratio.toFixed(1)}x` : "—", word: ACTIVITY_WORD[flow.activityLevel] || "" },
        ...(flow.usualBuySharePercent !== null
          ? [{
              name: "Usual buy / sell split",
              value: `${flow.usualBuySharePercent.toFixed(0)}% / ${(100 - flow.usualBuySharePercent).toFixed(0)}%`,
              word: ""
            }]
          : []),
        { name: "Price, same 24 hours", value: formatPercent(flow.priceChangePercent), word: "" }
      ]
    : [
        {
          name: "Shares traded",
          sub: flow.window === "session_so_far" ? "today so far" : sessionDay(flow.sessionDate),
          value: compactNumber(flow.currentVolume)
        },
        { name: "Usual for the same stretch", value: compactNumber(flow.typicalVolume) },
        { name: "Compared with usual", value: ratio !== null ? `${ratio.toFixed(2)}x` : "—", word: ACTIVITY_WORD[flow.activityLevel] || "" },
        { name: "Price change", value: formatPercent(flow.priceChangePercent), word: "" }
      ];
  // Every row gets the third cell once any row has one, so columns line up.
  const tableRows = rows.map((row) => ({ ...row, word: row.word ?? "" }));

  return (
    <div className="pulse__reading">
      <p className="pulse__sentence"><Explain text={text.sentence} /></p>
      {isBtc && flow.buySharePercent !== null ? (
        <SplitBar
          left={{ label: "Buys", percent: flow.buySharePercent, color: RISE_COLOR }}
          right={{ label: "Sells", percent: 100 - flow.buySharePercent, color: FALL_COLOR }}
          usualLeftPercent={flow.usualBuySharePercent}
          usualLabel={`Usual split: ${flow.usualBuySharePercent?.toFixed(1)}% buys`}
        />
      ) : (
        <ActivityMeter ratio={ratio} accent={asset.accent} />
      )}
      <MiniTable caption="Trading compared with usual" rows={tableRows} />
      {text.note ? <p className="pulse__note">{text.note}</p> : null}
    </div>
  );
}

function FearGreedBody({ fearGreed }) {
  const text = fearGreedText(fearGreed);
  return (
    <div className="pulse__reading">
      <p className="pulse__sentence"><Explain text={text.sentence} /></p>
      <FearGreedMeter fearGreed={fearGreed} />
      <SourceCredit source="alternative" />
      <p className="pulse__note">{text.note}</p>
    </div>
  );
}

function StocktwitsBody({ stocktwits }) {
  const text = stocktwitsText(stocktwits);
  const riseShare = (stocktwits.bullishPosts / Math.max(1, stocktwits.taggedPosts)) * 100;
  const rows = [
    { name: "Expect a rise", value: `${stocktwits.bullishPosts}`, word: "posts", dot: RISE_COLOR },
    { name: "Expect a fall", value: `${stocktwits.bearishPosts}`, word: "posts", dot: FALL_COLOR },
    { name: "Took no side", value: `${Math.max(0, stocktwits.posts - stocktwits.taggedPosts)}`, word: "posts" },
    { name: "Time covered", value: spanText(stocktwits.spanMinutes).replace(/^hour$/, "1 hour"), word: "" },
    stocktwits.baselineReady
      ? { name: "Usually expecting a rise", value: `${stocktwits.usualBullishPercent}%`, word: "" }
      : {
          name: "Usual level",
          sub: `${Math.min(stocktwits.baselineSnapshots, stocktwits.baselineNeeded)} of ${stocktwits.baselineNeeded} readings`,
          value: "Learning",
          word: ""
        }
  ];

  return (
    <div className="pulse__reading">
      <p className="pulse__sentence"><Explain text={text.sentence} /></p>
      <SplitBar
        left={{ label: "Expect a rise", percent: riseShare, color: RISE_COLOR }}
        right={{ label: "Expect a fall", percent: 100 - riseShare, color: FALL_COLOR }}
        usualLeftPercent={stocktwits.baselineReady ? stocktwits.usualBullishPercent : null}
        usualLabel={`Usually ${stocktwits.usualBullishPercent}% expect a rise`}
      />
      <MiniTable caption="Stocktwits posts" rows={rows} />
      <SourceCredit source="stocktwits" />
      <p className="pulse__note">{text.note}</p>
    </div>
  );
}

// Borrowed bets on Bitcoin (backend leverage.py): open positions, the fee
// one side pays the other, and how many bet on a rise - each against its
// own usual level.
function leverageText(data) {
  const oi = data.openInterest;
  const fee = data.funding;
  const parts = [];
  if (oi) {
    const moved = `${oi.change24hPercent >= 0 ? "rose" : "fell"} ${Math.abs(oi.change24hPercent).toFixed(1)}%`;
    if (oi.bigDrop) {
      parts.push(
        `Lots of borrowed bets were closed in the last 24 hours (open bets ${moved}). Forced selling like this can move the price more than any headline.`
      );
    } else {
      const vs =
        oi.level === "much_more"
          ? "much more than usual"
          : oi.level === "more"
            ? "more than usual"
            : "an ordinary amount";
      parts.push(`Borrowed bets on Bitcoin ${moved} in the last 24 hours - ${vs}.`);
    }
  }
  if (fee) {
    parts.push(
      {
        risers_paying_a_lot: "Those betting on a rise are paying an unusually high fee to keep their bets open - that side is crowded, and crowded bets can unwind fast.",
        fallers_paying: "Those betting on a fall are paying the fee right now - more traders than usual are betting on a drop.",
        low: "The fee for betting on a rise is lower than usual - little appetite for borrowed bets on a rise.",
        usual: "The fee for keeping these bets open is at its normal level, so neither side looks crowded."
      }[fee.level] || ""
    );
  }
  return parts.filter(Boolean).join(" ");
}

function LeverageBody({ data }) {
  const oi = data.openInterest;
  const fee = data.funding;
  const share = data.longShare;
  const rows = [
    oi
      ? {
          name: "Open bets",
          sub: `usual 24h change ±${oi.usualChangePercent}%`,
          value: `${compactNumber(oi.bitcoin)} BTC (${oi.change24hPercent > 0 ? "+" : ""}${oi.change24hPercent}%)`
        }
      : null,
    fee
      ? {
          name: "Fee every 8 hours",
          sub: `usual ${fee.usualPercentPer8h}% · 0.01% = balanced`,
          value: `${fee.percentPer8h}%`
        }
      : null,
    share ? { name: "Betting on a rise", sub: `usually ${share.usualPercent}%`, value: `${share.percent}%` } : null
  ].filter(Boolean);

  return (
    <div className="pulse__reading">
      <p className="pulse__sentence"><Explain text={leverageText(data)} /></p>
      {share ? (
        <SplitBar
          left={{ label: "Betting on a rise", percent: share.percent, color: RISE_COLOR }}
          right={{ label: "Betting on a fall", percent: 100 - share.percent, color: FALL_COLOR }}
          usualLeftPercent={share.usualPercent}
          usualLabel={`Usually ${share.usualPercent}% bet on a rise`}
        />
      ) : null}
      <MiniTable caption="Borrowed bets on Bitcoin" rows={rows} />
      <p className="pulse__note">
        From {data.source}. Accounts, not money: a few big traders can outweigh many small ones.
      </p>
    </div>
  );
}

const LEAN_COLOR = {
  bad: FALL_COLOR,
  fearful: FALL_COLOR,
  out: FALL_COLOR,
  good: RISE_COLOR,
  greedy: RISE_COLOR,
  in: RISE_COLOR
};
const KIND_TAG = { mismatch: "They disagree", agree: "They agree" };

// The three cards side by side in one line: do the news, the mood and the
// money point the same way? Disagreements are the interesting case.
const ALIGNMENT_FAILED = { failed: true };

function Alignment({ alignment }) {
  if (!alignment) {
    return null;
  }
  if (alignment === ALIGNMENT_FAILED) {
    return (
      <div className="pulse__alignment">
        <p className="detail-section__index">Do the news, the mood and the money agree?</p>
        <PartUnavailable />
      </div>
    );
  }
  return (
    <div className="pulse__alignment">
      <p className="detail-section__index">Do the news, the mood and the money agree?</p>
      <p className="alignment__sentence">
        {KIND_TAG[alignment.kind] ? (
          <span className={`alignment__tag alignment__tag--${alignment.kind}`}>{KIND_TAG[alignment.kind]}</span>
        ) : null}
        {alignment.sentence}
        {alignment.why ? <span className="alignment__why"> {alignment.why}</span> : null}
      </p>
      <ul className="alignment__parts">
        {alignment.parts.map((part) => (
          <li key={part.side} className="alignment__part">
            <span className="alignment__side">
              <i className="alignment__dot" style={{ background: LEAN_COLOR[part.lean] || "#5b6477" }} aria-hidden="true" />
              {part.side}
            </span>
            <strong className="alignment__reading">{part.reading}</strong>
            <span className="alignment__detail"><Explain text={part.detail} /></span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Right now, at a glance: who is trading (busier or quieter than normal,
 * buyers or sellers ahead) and how people feel. Loads on its own so the
 * rest of the page never waits for it.
 */
export default function MarketPulse({ asset }) {
  const [flow, setFlow] = useState(undefined);
  const [crowd, setCrowd] = useState(undefined);
  const [alignment, setAlignment] = useState(null);
  const [lev, setLev] = useState(undefined);

  const refreshKey = useRefreshKey();
  const loadedFor = useRef(asset.symbol);

  useEffect(() => {
    let isMounted = true;
    // Clear only for a different asset; a background refresh keeps the
    // current cards on screen until the new numbers arrive.
    if (loadedFor.current !== asset.symbol) {
      setFlow(undefined);
      setCrowd(undefined);
      setAlignment(null);
      setLev(undefined);
      loadedFor.current = asset.symbol;
    }

    getMoneyFlow(asset.symbol)
      .then((result) => isMounted && setFlow(result))
      .catch((error) => {
        console.error("Money flow API error:", error);
        if (isMounted) setFlow((shown) => (shown === undefined ? null : shown));
      });
    getCrowdMood(asset.symbol)
      .then((result) => isMounted && setCrowd(result))
      .catch((error) => {
        console.error("Crowd mood API error:", error);
        if (isMounted) setCrowd((shown) => (shown === undefined ? null : shown));
      });
    // Optional extra line: if it fails, the cards above still stand on their
    // own - and the line says it couldn't be loaded.
    getAlignment(asset.symbol)
      .then((result) => isMounted && setAlignment(result))
      .catch((error) => {
        console.error("Alignment API error:", error);
        if (isMounted) setAlignment((shown) => shown || ALIGNMENT_FAILED);
      });
    if (asset.symbol === "BTC") {
      getLeverage(asset.symbol)
        .then((result) => isMounted && setLev(result))
        .catch((error) => {
          console.error("Leverage API error:", error);
          if (isMounted) setLev((shown) => (shown === undefined ? null : shown));
        });
    }

    return () => {
      isMounted = false;
    };
  }, [asset.symbol, refreshKey]);

  // BTC has the crypto Fear & Greed index as well; stocks don't have a
  // free equivalent, so NVDA shows two cards.
  const hasFearGreed = asset.symbol === "BTC";
  // Borrowed bets only exist as free data for Bitcoin.
  const hasLeverage = asset.symbol === "BTC";
  const cardCount = (hasFearGreed ? 3 : 2) + (hasLeverage ? 1 : 0);

  return (
    <section className="panel pulse" style={{ "--pulse-cards": cardCount }}>
      <Card title="Who is trading right now">
        {flow === undefined ? <Skeleton /> : <TradingBody asset={asset} flow={flow} />}
      </Card>

      {hasFearGreed ? (
        <Card title="How people feel">
          {crowd === undefined ? (
            <Skeleton />
          ) : crowd?.fearGreed ? (
            <FearGreedBody fearGreed={crowd.fearGreed} />
          ) : (
            <p className="pulse__note">The Fear &amp; Greed reading isn't available at the moment.</p>
          )}
        </Card>
      ) : null}

      <Card title={hasFearGreed ? "What people are posting" : "How people feel"}>
        {crowd === undefined ? (
          <Skeleton />
        ) : crowd?.stocktwits ? (
          <StocktwitsBody stocktwits={crowd.stocktwits} />
        ) : (
          <p className="pulse__note">Stocktwits isn't answering at the moment - this fills in again on the next try.</p>
        )}
      </Card>

      {hasLeverage ? (
        <Card title="Borrowed bets">
          {lev === undefined ? (
            <Skeleton />
          ) : lev ? (
            <LeverageBody data={lev} />
          ) : (
            <p className="pulse__note">Binance isn't answering at the moment - this fills in again on the next try.</p>
          )}
        </Card>
      ) : null}

      <Alignment alignment={alignment} />
    </section>
  );
}
