// Plain sentences for "Who is trading" and "How people feel". Every reading
// is worded against the asset's own normal - never as a buy/sell hint.

const ACTIVITY_WORDS = {
  much_above: "far busier than usual",
  above: "busier than usual",
  normal: "about as busy as usual",
  below: "quieter than usual",
  much_below: "far quieter than usual"
};

function percentText(value, digits = 1) {
  return `${Math.abs(value).toFixed(digits)}%`;
}

function sessionLabel(flow) {
  if (flow.window === "session_so_far") {
    return "In today's session so far";
  }
  if (flow.sessionDate) {
    const date = new Date(`${flow.sessionDate}T12:00:00`);
    const day = date.toLocaleDateString("en-US", { weekday: "long" });
    return `In the last session (${day})`;
  }
  return "In the last session";
}

// How much trading there was versus a normal day, only when it's clearly
// different - "about 2 times the usual amount".
// Only alongside a matching "busier/quieter than usual", so the two never
// contradict each other.
function amountText(ratio, level) {
  if (ratio === null) {
    return null;
  }
  const busy = level === "above" || level === "much_above";
  const quiet = level === "below" || level === "much_below";
  if (busy && ratio >= 1.4) {
    return `That's about ${ratio.toFixed(1)} times the usual amount of trading.`;
  }
  if (quiet && ratio <= 0.7) {
    return `That's about ${Math.round(ratio * 100)}% of the usual amount of trading.`;
  }
  return null;
}

function btcFlow(flow) {
  const busy = ACTIVITY_WORDS[flow.activityLevel] || ACTIVITY_WORDS.normal;
  let side = "";
  let detail = null;

  if (flow.buySharePercent !== null && flow.usualBuySharePercent !== null) {
    const buy = flow.buySharePercent;
    const sell = 100 - buy;
    const usualBuy = flow.usualBuySharePercent;
    const usualSell = 100 - usualBuy;

    switch (flow.buySide) {
      case "much_above":
        side = ", and clearly more of it is people buying than selling";
        detail = `Buys made up ${percentText(buy)} of the trading, against a usual ${percentText(usualBuy)}.`;
        break;
      case "above":
        side = ", with a little more buying than usual";
        detail = `Buys made up ${percentText(buy)} of the trading, against a usual ${percentText(usualBuy)}.`;
        break;
      case "much_below":
        side = ", and clearly more of it is people selling than buying";
        detail = `Sells made up ${percentText(sell)} of the trading, against a usual ${percentText(usualSell)}.`;
        break;
      case "below":
        side = ", with a little more selling than usual";
        detail = `Sells made up ${percentText(sell)} of the trading, against a usual ${percentText(usualSell)}.`;
        break;
      default:
        side = ", with buyers and sellers about as evenly matched as usual";
        detail = `Buys made up ${percentText(buy)} of the trading - close to the usual ${percentText(usualBuy)}.`;
    }
  }

  // Say it plainly when the trades lean one way and the price went the
  // other - e.g. more selling, yet the price rose (buyers waiting with
  // orders took it all).
  const sellersAhead = flow.buySide === "below" || flow.buySide === "much_below";
  const buyersAhead = flow.buySide === "above" || flow.buySide === "much_above";
  let contrast = "";
  if (flow.priceChangePercent !== null) {
    if (sellersAhead && flow.priceDirection === "up") {
      contrast = ` - even though the price is up ${percentText(flow.priceChangePercent)} over the same 24 hours`;
    } else if (buyersAhead && flow.priceDirection === "down") {
      contrast = ` - even though the price is down ${percentText(flow.priceChangePercent)} over the same 24 hours`;
    }
  }

  const busiest = flow.busiestInDays ? ` It's the busiest 24 hours in ${flow.busiestInDays} days.` : "";

  return {
    sentence: `Trading in the last 24 hours is ${busy}${side}${contrast}.${busiest}`,
    detail: [amountText(flow.activityRatio, flow.activityLevel), detail].filter(Boolean).join(" ") || null,
    note: "Buys and sells are counted from trades on Binance, the largest Bitcoin exchange, and compared with the same 24 hours on each of the previous 20 days."
  };
}

function nvdaFlow(flow) {
  const when = sessionLabel(flow);
  const level = flow.activityLevel;
  const busy = ACTIVITY_WORDS[level] || ACTIVITY_WORDS.normal;
  const direction = flow.priceDirection;
  const move =
    flow.priceChangePercent === null
      ? null
      : `${direction === "up" ? "rose" : "fell"} ${percentText(flow.priceChangePercent)}`;
  const isBusy = level === "above" || level === "much_above";
  const isQuiet = level === "below" || level === "much_below";
  const tense = flow.window === "session_so_far" ? "is" : "was";

  let sentence;
  if (!move || direction === null) {
    sentence = `${when}, trading ${tense} ${busy}.`;
  } else if (direction === "flat") {
    sentence = isBusy
      ? `${when}, trading ${tense} ${busy} but the price barely moved - lots of trading, with no clear winner between buyers and sellers.`
      : isQuiet
        ? `${when}, it ${tense} a quiet day: light trading and little change in price.`
        : `${when}, trading ${tense} about as busy as usual and the price barely moved.`;
  } else if (isBusy) {
    const pressure = direction === "down" ? "the selling" : "the buying";
    sentence = `${when}, trading ${tense} ${busy} while the price ${move} - ${pressure} ${tense} broad, not a thin move.`;
  } else if (isQuiet) {
    sentence = `${when}, trading ${tense} ${busy} even as the price ${move} - fewer people than usual were behind the move.`;
  } else {
    sentence = `${when}, trading ${tense} about as busy as usual while the price ${move}.`;
  }

  return {
    sentence,
    detail: amountText(flow.activityRatio, flow.activityLevel),
    note: "Free stock data doesn't split NVDA trading into buys and sells, so this reads how busy trading was together with which way the price went. Compared with the same part of the previous 20 sessions."
  };
}

export function moneyFlowText(symbol, flow) {
  if (!flow || !flow.available) {
    if (flow?.reason === "session_just_opened") {
      return { sentence: "The session has only just opened - too early to compare trading with a normal day.", detail: null, note: null };
    }
    return null;
  }
  return symbol === "BTC" ? btcFlow(flow) : nvdaFlow(flow);
}

export function spanText(minutes) {
  if (minutes < 90) {
    return `${minutes} minutes`;
  }
  // To the nearest half hour, so 96 minutes reads "1.5 hours", not "2 hours".
  const hours = Math.round((minutes / 60) * 2) / 2;
  return hours === 1 ? "hour" : `${hours} hours`;
}

export function fearGreedText(fearGreed) {
  if (!fearGreed) {
    return null;
  }

  const { value, label, weekAgo, lowestInDays, highestInDays } = fearGreed;
  // Worded from the side of the scale the crowd is on, so it never reads
  // like "fear index 7 = low fear".
  const side = value < 50 ? "fearful" : "greedy";
  let change = "";
  if (weekAgo !== null) {
    const diff = value - weekAgo;
    const moreFear = diff <= -10;
    const lessFear = diff >= 10;
    if (moreFear) {
      change = ` More fearful than a week ago (${weekAgo}).`;
    } else if (lessFear) {
      change = value < 50 ? ` Less fearful than a week ago (${weekAgo}).` : ` Greedier than a week ago (${weekAgo}).`;
    } else {
      change = ` About as ${side} as a week ago (${weekAgo}).`;
    }
  }

  const extreme = lowestInDays
    ? ` The most fearful reading in ${lowestInDays} days.`
    : highestInDays
      ? ` The greediest reading in ${highestInDays} days.`
      : "";

  return {
    sentence: `The wider crypto crowd is in ${label.toLowerCase()}: ${value} on a scale where 0 is panic and 100 is euphoria.${change}${extreme}`,
    note: "Crypto Fear & Greed Index, updated once a day. Built from price swings, momentum, social media and search interest."
  };
}

const VERSUS_USUAL_WORDS = {
  much_above: "far more upbeat than usual",
  above: "more upbeat than usual",
  normal: "about as upbeat as usual",
  below: "gloomier than usual",
  much_below: "far gloomier than usual"
};

export function stocktwitsText(stocktwits) {
  if (!stocktwits) {
    return null;
  }

  const { bullishPercent, spanMinutes, baselineReady, usualBullishPercent, versusUsual } = stocktwits;
  const base = `On Stocktwits, ${bullishPercent}% of people who took a side in the last ${spanText(spanMinutes)} said they expect the price to rise`;

  if (baselineReady && versusUsual) {
    return {
      sentence: `${base} - ${VERSUS_USUAL_WORDS[versusUsual]} for this crowd (usually ${usualBullishPercent}%).`,
      note: "Based on the Bullish or Bearish tag people add to their own posts. Compared with this crowd's readings over the past two weeks."
    };
  }

  return {
    sentence: `${base}.`,
    note: "People posting there usually lean towards expecting a rise, so the number means most next to its usual level - we're still collecting a few days of readings to learn it."
  };
}
