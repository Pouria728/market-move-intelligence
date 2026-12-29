# Product definition

This page fixes what the product is for, what it is not, and when it counts as
finished. Every new idea is checked against it.

## Goal

Someone who holds or follows Bitcoin or NVIDIA should understand, in about a
minute, **why the price moved and which news actually mattered** - a job that
today takes an hour of reading and still ends in a guess.

## The job we take over

To answer "why did it move?" on their own, a retail investor has to:

1. read dozens of headlines across several sites,
2. line each headline's time up against the price,
3. check whether the whole market moved at the same moment,
4. follow related companies (rivals, suppliers, customers),
5. and still not know whether this kind of news has mattered before.

The dashboard does all five and says the answer in plain words. What sets it
apart is **honest measurement**: it does not only say "it was this headline",
it shows how often that kind of explanation has been right.

## The three questions

Every screen serves at least one of them:

1. **What is happening** in the real world of this company or asset right now?
2. **Why is the price changing** now?
3. **What did each piece of news actually do** to the price - measured an hour
   and a trading day later, after removing what the market did anyway?

## What we are not

- No buy or sell signals.
- No price charts - TradingView does that better; we complement it.
- No long list of assets - two assets, covered in depth.
- No price targets or "it will open lower" sentences - the AI's up/down guess exists only to be graded in public.

## Rule for new ideas

> Does it answer one of the three questions faster or more correctly for a
> normal reader?

If not, it goes on the "later" list, however interesting it is.

## Definition of done (build phase)

Hosting, uptime and round-the-clock data freshness belong to the release phase
and are left out here.

| Area | Done when | Status |
|---|---|---|
| Value | A first-time visitor answers all three questions in under 60 seconds | Built; not yet tried with real people |
| Honesty | Every number has a time and a source; every AI claim links its headline or says it has none | Done |
| Method | The measuring method is published; the track record is compared with a simple guess | Done |
| Code quality | Automated tests, green CI, complete README | Done |
| Accessibility | Meets WCAG 2.1 AA (keyboard, screen reader, contrast) | Automated scan (axe, WCAG 2.1 AA): 0 issues on all 5 pages, phone and desktop. Keyboard: every stop has a focus ring, every explanation opens. Not yet tried with a real screen reader |
| Speed and technical quality | Lighthouse 90+ on a simulated phone | Desktop 93-99. Phone 77-95 (median 85; varies with load on the test PC). Accessibility, best practices and SEO 100 on both. Layout shift 0.005. Main content on screen in 1.4-2.0 s measured; 2.9 s in Lighthouse's slow-4G estimate |
| Professional and legal | "Not financial advice" notice, privacy page, every data source's terms allow public display | Notice on every page and an "About this site" page (advice, privacy, sources) done; the one on-device setting is opt-in (ePrivacy); credits shown next to data. Four sources not yet cleared for public display - see below |
| Resilience | When a data source fails, the page says plainly what is missing instead of breaking | Done 2026-12-24: each of 28 endpoints failed in turn - every page stays honest (`npm run test:failures`); backend with all outside sources cut answers all 49 calls; requests time out (30 s, 15 s for optional parts) |
| Validation | 5 real people try it; at least half say it saved them time | To do |

## Road to "ready to release"

1. **Standards check** - Lighthouse and an accessibility scan on every page; fix what they find. *(Done 2026-12-24; see the table.)*
2. **Professional and legal** - disclaimer, privacy page, data-source terms; replace any source that may not be shown publicly. *(Notice, privacy and credits done 2026-12-24; source decisions below are due before release.)*
3. **Failure test** - cut each data source on purpose and check the page stays honest. *(Done 2026-12-24.)*
4. **Five real users** - each with a concrete task ("say why NVIDIA fell today"); time them, note what they say.
5. **Fix from that feedback** - then the product is ready to release.

## Data sources: cleared for public display?

Read from each source's own terms on 2026-12-24. This is our reading, not
legal advice.

| Source | Used for | Public display | What it needs |
|---|---|---|---|
| CoinGecko (free plan) | Bitcoin price | **Not clearly** (re-read 2026-12-29) | "Powered by CoinGecko" next to the price (done). Terms discourage storing the data and restrict redistributing it, so a public file with their prices is not clearly allowed; ask, or use a paid plan |
| Alternative.me | Crypto Fear & Greed | Yes, also commercial | Credit right next to the reading (done) |
| Binance | Volume, borrowed bets, historical Ether | Historical files yes (CC BY-NC-SA 4.0); live figures **not clearly** | Credit (done); non-commercial for the historical files; don't use the Binance name in our branding |
| SEC EDGAR, Federal Reserve, BEA | Results, outlook, filings, calendar | Yes - public records | Fair-access rules (declared contact, low request rate); no implied endorsement (stated) |
| **Yahoo Finance** (via yfinance) | NVIDIA price, extended hours, volume, market comparisons (S&P 500, Nasdaq, QQQ, SOX, ETH, VIX, rates) | **No** - personal use only; Yahoo's API terms bar deriving income without written permission | A licensed price source before release. No free stock-price API found that clearly allows public display |
| **Google News search feeds** | 89% of NVIDIA headlines, 35% of Bitcoin headlines (last 30 days) | **No** - terms allow personal, non-commercial use only | Move to publishers' own feeds (and/or a licensed news API) before release; NVIDIA coverage depends on it most |
| **Publishers' own feeds** (CoinDesk, Cointelegraph, The Block, Decrypt, Seeking Alpha, NVIDIA Newsroom) | Headlines | **No clear permission** (read 2026-12-29) - CoinDesk needs written consent; the others restrict republishing or don't say; Decrypt's terms could not be read | Name + link only, or written permission / a licensed news API |
| **Stocktwits** | "What people are posting" | **No** - terms bar automated collection without an approved developer agreement | Ask Stocktwits for access, or drop the card before release |
| **Google Gemini (free tier)** | AI summaries and headline ratings | **Not for EU/UK/Swiss visitors** - Gemini API terms require Paid Services for apps offered to users there | Switch the AI calls to a paid (billing-enabled) Gemini project before release; site must not target under-18s (stated) |

### The public demo

[The demo](https://pouria728.github.io/market-move-intelligence/) publishes only what this table allows. In place of
the rest it shows our own computed numbers and a link to the source:

| Blocked | Shown instead |
|---|---|
| Headline texts | Publisher's name + link |
| Price levels, volumes, index values (Yahoo Finance, CoinGecko, Binance) | Percentage moves computed here |
| Stocktwits readings, live Binance figures | Nothing |
| AI-written summaries (Gemini free tier) | Only the one-word call the track record grades |

The allow list is in [`export_demo.py`](../backend/tools/export_demo.py). Two
things are our own judgement: percentages computed from those prices, and the
AI's one-word calls, are treated as our own results.

Before release the site also needs: a named operator and contact for
privacy questions (GDPR), and the hosting server's log-retention period
written into the privacy section.
