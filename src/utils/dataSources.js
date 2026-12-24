// Every outside source the site's numbers and words come from, in one place.
// The "About this site" page lists them all, and the credit lines next to the
// data (SourceCredit) read from here, so the two can't drift apart.
//
// `credit` is the exact wording a source asks for, shown right next to its
// data. `note` is what a visitor should know (licence, no endorsement).
// Whether each source may be shown on a public site is tracked in
// docs/PRODUCT.md, not here.

export const DATA_SOURCES = {
  coingecko: {
    name: "CoinGecko",
    url: "https://www.coingecko.com/en/api",
    credit: "Powered by CoinGecko",
    provides: "Bitcoin's price, every few minutes.",
    note: null
  },
  yahoo: {
    name: "Yahoo Finance",
    url: "https://finance.yahoo.com/",
    credit: "Prices: Yahoo Finance",
    provides:
      "NVIDIA's price (including before and after the regular session) and trading volume, and the market " +
      "comparisons: S&P 500, Nasdaq, Nasdaq-100 (QQQ), chip index (SOX), Ether, volatility index (VIX) and US " +
      "interest rates.",
    note: null
  },
  binance: {
    name: "Binance",
    url: "https://www.binance.com/",
    credit: "Data: Binance",
    provides:
      "Bitcoin trading volume and \"borrowed bets\" (open positions, funding fee, share betting on a rise); " +
      "historical 5-minute Ether prices from Binance Data Collection.",
    note: "The historical files are shared under the CC BY-NC-SA 4.0 licence."
  },
  alternative: {
    name: "Alternative.me Crypto Fear & Greed Index",
    url: "https://alternative.me/crypto/fear-and-greed-index/",
    credit: "Data: Alternative.me Crypto Fear & Greed Index",
    provides: "The daily crypto Fear & Greed reading.",
    note: null
  },
  stocktwits: {
    name: "Stocktwits",
    url: "https://stocktwits.com/",
    credit: "Posts: Stocktwits",
    provides: "How many recent posts lean bullish or bearish on each asset.",
    note: null
  },
  news: {
    name: "News feeds",
    url: null,
    credit: null,
    provides:
      "Headlines, through Google News search feeds and the publishers' own feeds (CoinDesk, Cointelegraph, " +
      "Decrypt, The Block, Seeking Alpha, NVIDIA Newsroom). Only the headline, its source and a link are shown; " +
      "the link always goes to the original article.",
    note: "Headlines belong to their publishers."
  },
  sec: {
    name: "SEC EDGAR",
    url: "https://www.sec.gov/edgar/search/",
    credit: "Source: SEC EDGAR filings",
    provides:
      "NVIDIA's quarterly results and its own outlook, the four big cloud companies' spending on data centres, " +
      "and TSMC's monthly sales - all from official filings.",
    note: "Official US public records."
  },
  calendar: {
    name: "Federal Reserve, BEA and FRED",
    url: "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
    credit: null,
    provides: "Dates of interest-rate decisions and major economic reports.",
    note: "This site is not endorsed by, or affiliated with, the Federal Reserve or the Federal Reserve Bank of St. Louis."
  },
  gemini: {
    name: "Google Gemini (AI)",
    url: "https://ai.google.dev/",
    credit: null,
    provides: "The written summaries and each headline's first rating (good / bad / neutral news).",
    note: "AI-written text can be wrong. Every price move on this site is measured from real prices, not written by the AI."
  }
};

// Where each asset's live price comes from.
export const PRICE_SOURCE = { BTC: "coingecko", NVDA: "yahoo" };
