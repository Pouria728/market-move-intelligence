// The site promises no price predictions. The AI is told that too, but it
// still slips one in now and then ("momentum will likely push prices higher",
// "trading opens lower on Monday"). Sentences like that are taken out of every
// AI text before it is shown.
//
// Left alone on purpose: what already happened ("the stock opened lower") and
// what could matter ("a ban could hurt sales") - neither says where the price
// is going.

const PRICE = "(?:prices?|stocks?|shares?|bitcoin|btc|nvidia|nvda|coins?|trading|markets?)";
const FUTURE = "(?:will|won't|likely|set to|expected to|poised to|bound to|should|going to|about to)";
const MOVE =
  "(?:open(?! market)|drop|fall|rise|climb|slide|slip|sink|jump|rally|bounce|dip|decline|recover|rebound|surge|tumble|lower|higher|sideways|pullback)";

const FORECASTS = [
  // "the stock will likely slide", "Bitcoin is set to climb"
  new RegExp(`\\b${PRICE}\\b[^.,;]{0,40}\\b${FUTURE}\\b[^.,;]{0,40}\\b${MOVE}\\b`, "i"),
  // "momentum will likely push prices higher"
  new RegExp(`\\b${FUTURE}\\b[^.,;]{0,40}\\b${PRICE}\\b[^.,;]{0,20}\\b${MOVE}\\b`, "i"),
  // "opens lower on Monday", "trading opens with a mild pullback"
  new RegExp(`\\bopens\\b[^.,;]{0,25}\\b(?:lower|higher|pullback|flat)\\b`, "i"),
  // "expect the price to fall"
  new RegExp(`\\bexpect(?:ing)?\\b[^.,;]{0,30}\\b${PRICE}\\b[^.,;]{0,15}\\bto\\b[^.,;]{0,20}\\b${MOVE}\\b`, "i")
];

export function isPriceForecast(sentence) {
  return FORECASTS.some((pattern) => pattern.test(sentence));
}

// Text without its forecasting sentences ("" when nothing else is left).
export function withoutForecasts(text) {
  if (typeof text !== "string" || !text.trim()) {
    return "";
  }
  return text
    .trim()
    .split(/(?<=[.!?])\s+(?=[A-Z"'“])/)
    .filter((sentence) => !isPriceForecast(sentence))
    .join(" ");
}
