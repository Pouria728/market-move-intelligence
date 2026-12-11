// Plain "how old is this?" wording for prices and AI-written text.
//
// Two honesty problems this solves (persona review, 2026-12-10):
// 1. A price with no time next to it looks live even when the collector has
//    not run for hours (the PC was asleep).
// 2. The AI summary quotes the numbers true when it was written ("up 0.6%
//    today", "near $130"); hours later they contradict the live price on the
//    same card. The text is not wrong, it is old - so say how old, and say
//    so loudly once the price has moved a lot since.

const MINUTE = 60 * 1000;

// A price older than this is shown with its age, not just its clock time.
export const PRICE_OLD_AFTER_MINUTES = 30;
// An AI summary is flagged as possibly out of date past this age...
export const SUMMARY_OLD_AFTER_HOURS = 4;
// ...or once the price has moved this much since it was written.
export const SUMMARY_MOVED_PERCENT = 2;

export function parseTime(value) {
  const t = Date.parse(value);
  return Number.isFinite(t) ? t : null;
}

export function ageText(minutes) {
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${Math.round(minutes)} min ago`;
  const hours = minutes / 60;
  if (hours < 24) {
    const h = Math.round(hours);
    return `${h} hour${h === 1 ? "" : "s"} ago`;
  }
  const d = Math.round(hours / 24);
  return d === 1 ? "a day ago" : `${d} days ago`;
}

export function clockText(timestamp, now = Date.now()) {
  const date = new Date(timestamp);
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  const sameDay = new Date(now).toDateString() === date.toDateString();
  if (sameDay) return time;
  return `${date.toLocaleDateString(undefined, { month: "short", day: "numeric" })}, ${time}`;
}

// "as of 9:17 PM" while fresh; "as of 5:27 PM · 4 hours ago" once old.
// How close to the close the last price must be to count as "the closing
// price" rather than a gap in the data.
const CLOSE_SLACK_MINUTES = 20;

export function priceFreshness(priceTime, now = Date.now(), market = null) {
  const t = parseTime(priceTime);
  if (t === null) return null;
  // The stock market is closed and the last price is from (around) the close:
  // the price is not stale, it simply cannot change until the next open.
  const closeAt = market && market.open === false ? parseTime(market.lastClose) : null;
  if (closeAt !== null && t >= closeAt - CLOSE_SLACK_MINUTES * MINUTE) {
    return {
      isOld: false,
      isClosed: true,
      label: market.nextOpenLabel ? `Market closed · reopens ${market.nextOpenLabel} New York time` : "Market closed",
      title: `NVIDIA trades 9:30 AM to 4 PM New York time on weekdays. This is the last price before the close${market.lastCloseLabel ? ` (${market.lastCloseLabel} New York time)` : ""}; it will not change until the market reopens.`
    };
  }
  const minutes = (now - t) / MINUTE;
  const isOld = minutes >= PRICE_OLD_AFTER_MINUTES;
  return {
    isOld,
    label: isOld ? `as of ${clockText(t, now)} · ${ageText(minutes)}` : `as of ${clockText(t, now)}`,
    title: isOld
      ? "Prices have not been updated for a while, so this is not the live price. Check TradingView for the price right now."
      : "The time the price shown here was last recorded."
  };
}

function signedPercent(value) {
  const rounded = Math.abs(value).toFixed(1);
  return `${value > 0 ? "up" : "down"} ${rounded}%`;
}

// The line shown above an AI-written summary.
export function summaryFreshness({ moodRecordTime, changeSinceMood }, now = Date.now()) {
  const t = parseTime(moodRecordTime);
  if (t === null) return null;
  const minutes = Math.max(0, (now - t) / MINUTE);
  const moved = Number.isFinite(changeSinceMood) && Math.abs(changeSinceMood) >= SUMMARY_MOVED_PERCENT;
  const isOld = minutes >= SUMMARY_OLD_AFTER_HOURS * 60;

  let warning = null;
  if (moved) {
    warning = `The price is ${signedPercent(changeSinceMood)} since this was written, so any prices or percentages in it are out of date - the live price is shown above.`;
  } else if (isOld) {
    warning = "It may not reflect what has happened since. The price and headline above are newer.";
  }

  return {
    isOld: moved || isOld,
    label: `AI summary written ${ageText(minutes)} (${clockText(t, now)})`,
    warning
  };
}
