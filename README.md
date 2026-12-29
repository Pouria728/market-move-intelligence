**[▶ Open the live demo](https://pouria728.github.io/market-move-intelligence/)** - runs in your browser, nothing to install. Real measured results from a dated snapshot.

# Market Move Intelligence

**Measures what each headline really did to the price of Bitcoin and NVIDIA - and grades its own AI in public.**

### For engineers

| | |
|---|---|
| **Stack** | Python · FastAPI · SQL Server · React · n8n · Gemini API · Docker · GitHub Actions |
| **Data** | **2,734 headlines** measured against real prices (29 December 2026) |
| **AI accuracy** | **35 of 44** clear moves called right, against **28 of 44** for the simplest guess (29 December 2026) - for neither asset alone is that enough to rule out luck, and the site says so |
| **Tests** | **195 backend tests**, plus browser checks of every demo page and of every API failure |
| **Run it** | One command: `docker compose up --build` ([details](#running-it-locally)) |
| **Read more** | [Architecture diagram](#architecture) · [Decisions and why](#decisions) · [How the tests were tested](#tests) |

[![CI](https://github.com/Pouria728/market-move-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/Pouria728/market-move-intelligence/actions/workflows/ci.yml)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL%20Server-CC2927?logo=microsoftsqlserver&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google%20Gemini-LLM-8E75B2?logo=googlegemini&logoColor=white)
![n8n](https://img.shields.io/badge/n8n-workflow%20automation-EA4B71?logo=n8n&logoColor=white)

![30-second tour of the demo: results, NVIDIA page, checking a verdict by hand, the AI's track record, the method](docs/demo.gif)

*30-second tour of the [live demo](https://pouria728.github.io/market-move-intelligence/). Every picture on this page comes from it: real results from 29 December 2026. The full site also shows live prices, headline texts and the AI's plain-language summaries, which the public demo leaves out because their sources don't clearly allow republishing them.*

## Why this exists

Reading financial news is easy. Knowing whether it actually *mattered* is not. Most tools show a price chart; this one is a companion to them. It does three things most dashboards don't:

- **It measures, not just reports.** Every headline gets its real 1-hour and next-day price move, after taking out what similar assets did (chip stocks for NVIDIA, Ether and the Nasdaq 100 for Bitcoin), so a broad rally isn't mistaken for one story's effect.
- **It grades its own calls.** On 29 December 2026 the AI had called 26 of Bitcoin's 33 clear moves right (the simplest guess, always the more common direction: 22) and 9 of NVIDIA's 11 (guess: 6). Neither lead is big enough to rule out luck, and its *stated* confidence is not yet reliable. The page says both.
- **It writes for a human, not an analyst.** No unexplained jargon and no raw data dumps: every section ends in a plain-language verdict, with the supporting numbers there for anyone who wants them.

![Demo home page: 2,734 headlines measured, 44 clear moves, 35 called right against 28 for a simple guess](docs/screenshot-overview.png)

## What makes this technically interesting

This isn't just a CRUD app wired to an LLM. A few things it does that most portfolio projects don't bother with:

- **LLM-powered classification and synthesis, not a single prompt-and-done call.** Two separate Gemini agents - one classifies individual headlines (sentiment, importance, category) from engineered prompts with explicit voice/style rules and worked examples; the other periodically synthesizes 48 hours of signals into one coherent "state of the asset" read, reconciling cases where news tone and actual price action disagree instead of papering over them.
- **Benchmark-adjusted impact measurement.** Raw price moves are misleading - a stock drop during a sector-wide selloff isn't the headline's fault. Every measured reaction is computed against a live sector benchmark (SOX / ETH+QQQ) to take the broader market out. What is left is a move that followed the story, not proof that the story caused it.
- **A noise bar that follows the market's weather.** A move only counts as a headline's effect if it beats what ordinary moves reached 19 times in 20 over the 60 days before it - an event-study estimation window, taken from the readings themselves rather than a bell-curve formula (market moves have fat tails). One fixed bar had been counting December's turbulence as news: with the rolling bar, Bitcoin's clear moves went from 70 to 33 (December 2026).
- **A self-grading AI, not a black box.** The dashboard tracks its own historical accuracy per confidence bucket and surfaces when its stated confidence *doesn't* predict real-world accuracy - a calibration check most AI-powered products never build, because the honest answer is sometimes unflattering.
- **Full data pipeline, not a static dataset.** RSS ingestion → dedup → LLM classification → SQL persistence → REST API → React, running on a live schedule, not a one-time notebook export.

![NVIDIA page: how much of the week's move was its own, and how often the AI has been right](docs/screenshot-detail.png)

## Tests

The measurement is the part that has to be right, so that is what the tests check. They run on every push in GitHub Actions and need no database: every SQL call is replaced with small hand-made data whose correct answer is known in advance.

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

**195 backend tests:**

| What is tested | Examples |
|---|---|
| **Market hours** ([`test_market_hours.py`](backend/tests/test_market_hours.py)) | Friday-evening NVIDIA news is measured from Monday's open, not Saturday · holidays and 13:00 early closes are skipped · "next day" means next *trading* day |
| **Judging each headline** ([`test_judging_news.py`](backend/tests/test_judging_news.py)) | A move only counts if it clears the asset's normal noise · the same 1% move can be real for Bitcoin but noise for NVIDIA · Neutral/Mixed calls are never scored · a closed-market price is never used as the "before" price after the open |
| **Grading the AI honestly** ([`test_track_record.py`](backend/tests/test_track_record.py)) | Headlines on the same price move count once (3 bullish headlines on one rally = 1 call, not 3) · rival news inside the measurement window makes a reading inconclusive · weekend batches with important news pointing both ways are not scored · confidence vs real accuracy (calibration error) |
| **Freshness and spillover** ([`test_mood_and_spillover.py`](backend/tests/test_mood_and_spillover.py)) | How far price moved since the AI summary was written · failed or excluded AI rows never reach the track record · the Nvidia→Bitcoin significance bar ignores a single crash day |
| **Agreement and speed** ([`test_alignment.py`](backend/tests/test_alignment.py), [`test_news_impact_cache.py`](backend/tests/test_news_impact_cache.py)) | Every disagreement between news, mood and money comes with a plain reason, and "barely moved" names its time window · six simultaneous page requests trigger one measurement build, not six · the shared result expires |
| **Just happened** ([`test_just_happened.py`](backend/tests/test_just_happened.py)) | The headline shown as an event's result is the first important one that matches that kind of event, within 12 hours · Nvidia reacts to a weekend event at the first trade after it, Bitcoin at once · a normal hour is the median of quiet days at the same clock time, and needs at least 15 of them |
| **Company results** ([`test_fundamentals.py`](backend/tests/test_fundamentals.py)) | Nvidia's January year-end gives the right fiscal quarter · the fourth quarter is the full year minus nine months, but per-share profit is never derived that way · a later filing of the same quarter wins · numbers the SEC data doesn't have are left empty, not invented |
| **Whose move was it** ([`test_week_breakdown.py`](backend/tests/test_week_breakdown.py)) | Market, group and own layers always add up to the asset's move · a layer is only called the main driver if it is at least half of all the movement · at the weekend the stock market's "now" is Friday's close · prices older than a long weekend are not used |
| **Against a simple guess** ([`test_baseline.py`](backend/tests/test_baseline.py)) | The guess is the direction that was more common, picked with hindsight · the AI is only "clearly better" when it wins most of the cases where it disagreed with the guess (exact binomial test) · matching the guess is not better · fewer than 10 clear moves gives no verdict |
| **Sources for AI claims** ([`test_claim_sources.py`](backend/tests/test_claim_sources.py)) | Each claim in the AI summary is linked to the headline it came from · one shared word is not a match, and neither is the asset's own name · "U.S." and "Dec. 11" don't split a sentence |
| **The ordinary-move bar** ([`test_noise.py`](backend/tests/test_noise.py)) | The bar is the size ordinary readings stayed within 19 times in 20 over the 60 days before the headline · readings after the headline are never used · old readings drop out of the window · a stormy spell raises the bar · mood forecasts use the plain price bar · each move is judged against the bar its headline carries |
| **Following up on watch items** ([`test_watch_followup.py`](backend/tests/test_watch_followup.py)) | The headline the AI names as evidence must exist in our feed - copied exactly or with a small slip - and an invented one is rejected · "watched since" follows the unbroken run of summaries that kept the item · a later "no news yet" never erases a real verdict · a headline from before the item was watched is its cause, not its outcome |
| **Borrowed bets on Bitcoin** ([`test_leverage.py`](backend/tests/test_leverage.py)) | Binance's standard 0.01% fee is not called "crowded" · a fee above it and above 9 in 10 past readings is · a negative fee means those betting on a fall are paying · a rush of closed bets is flagged, an ordinary day is not |
| **TSMC's monthly sales** ([`test_tsmc.py`](backend/tests/test_tsmc.py)) | The month, sales and changes are read from the report's fixed opening sentence · "a decrease of" turns negative · thousands separators in billions · a filing that is not a sales report gives nothing |
| **The app loads** ([`test_app_loads.py`](backend/tests/test_app_loads.py)) | The whole API imports and lists its routes - catches circular imports that single-module tests miss |
| **Biggest movers** ([`test_distinct_moves.py`](backend/tests/test_distinct_moves.py)) | One crash caught by several headlines' day windows is listed once, with the others counted on it · back-to-back windows are different moves · a move that could not be adjusted for the benchmark is not ranked · a thinly traded benchmark with no price right at the pre-market open still gets its next-day reading |
| **Nvidia's own forecast** ([`test_guidance.py`](backend/tests/test_guidance.py)) | Both press-release wordings are read correctly, including the extra-week quarter · "74.9% and 75.0%, respectively" is GAAP vs non-GAAP, not a range · actual sales are placed above, within or below the forecast range · nothing is requested from the SEC without a contact email |
| **One trading calendar** ([`test_workflow_calendar.py`](backend/tests/test_workflow_calendar.py)) | The holidays and early closes the n8n prompt uses to tell the AI "the market is closed" match the site's own calendar |
| **What the public demo may contain** ([`test_demo_export.py`](backend/tests/test_demo_export.py)) | Headline text, price levels, AI prose and Stocktwits readings never reach the published files, even if the API gains a new field · every graded headline is in the demo, however old |
| **Time zones** ([`test_zoned_json.py`](backend/tests/test_zoned_json.py)) | Every time the API sends says its zone, so a visitor abroad doesn't read a fresh price as "1 hour ago" |
| **No price forecasts** ([`test_forecast_check.py`](backend/tests/test_forecast_check.py)) | Both AI instructions forbid them · the answer format has no field for one, and one the model adds is not saved · the daily count uses exactly the patterns the site's filter uses |
| **This count** ([`test_readme_count.py`](backend/tests/test_readme_count.py)) | The number of tests stated on this page is the number that really runs · the results quoted at the top are the ones in the published demo, with its date |

### What the page promises its reader

[`tests/trust.test.jsx`](tests/trust.test.jsx) (`npm test`) renders the real screens from a stand-in server and checks three promises:

- **The first price on screen is the real one** - no counting up from zero through prices that never existed.
- **A headline is never presented as the proven cause of a move** - the page says "after", counts the other headlines in the same stretch, and says it can't tell which one did it.
- **No sentence says where the price is going** - forbidden in the AI's instructions, with no field for it in the answer format; [`noForecast.js`](src/utils/noForecast.js) is the backup that removes one that slips through and leaves facts alone. How many it has to remove is [counted every day](#decisions).

**Do the tests actually catch mistakes?** Checked by breaking the code on purpose: ignoring holidays, moving the noise bar by a hair, shrinking the "same price move" window, or scoring mixed weekend news each made at least one test fail. So did painting a wrong first price, calling a headline the cause, and letting forecasts through.

### When a data source fails

The page has to stay honest when something breaks, not only when everything works. [`tools/failure-test.mjs`](tools/failure-test.mjs) makes each of the 28 API endpoints fail in turn and checks all five pages: no script error, no blank page, nothing stuck on "loading", and any part that disappears is replaced by a sentence saying it couldn't be loaded - never by a false "nothing to show yet".

```bash
npm run test:failures        # needs the site and the backend running
```

Every endpoint passes. Planting a silent failure on purpose makes it fail. Separately, the backend was run with every outside source unreachable (SEC, Binance, Stocktwits, Yahoo, Alternative.me): all 49 endpoint calls still answered, using the last good copy where one exists and saying "source unreachable" where not. Requests time out after 30 s (15 s for parts a page can do without), so a hung source can't leave a part loading forever.

## What this is **not**

- Not a charting tool - it deliberately doesn't replace TradingView, it reads alongside it.
- Not trading advice - there are no buy/sell signals anywhere in this project, by design.
- Not a price-target tool - the AI's up/down guess exists only to be graded in public. The site explains what already happened and how reliable the AI's read of it has been, nothing more.

## Architecture

```mermaid
flowchart LR
    subgraph collect["Collect"]
        RSS["9 news feeds"]
        PX["Prices and market data<br/>every 10 minutes"]
        SEC["SEC, Fed and BEA<br/>results and calendar"]
    end
    subgraph ai["Read (n8n, every 3 minutes)"]
        CLEAN["Clean up,<br/>drop repeats"]
        G1["Gemini: one call<br/>per headline"]
        G2["Gemini: overall read,<br/>every 2 hours"]
    end
    DB[("SQL Server")]
    subgraph measure["Measure (Python, FastAPI)"]
        M1["Price before, 1 hour after,<br/>next trading day"]
        M2["Minus what<br/>similar assets did"]
        M3["Bigger than an<br/>ordinary move?"]
        M4["Grade the AI,<br/>compare with a simple guess"]
        M1 --> M2 --> M3 --> M4
    end
    SITE["Full site (React)"]
    SNAP["Snapshot of allowed<br/>results (JSON)"]
    DEMO["Public demo<br/>(GitHub Pages)"]

    RSS --> CLEAN --> G1 --> DB
    DB --> G2 --> DB
    PX --> DB
    DB --> M1
    SEC --> SITE
    M4 --> SITE
    M4 -.->|"how past calls turned out"| G2
    M4 --> SNAP --> DEMO
```

1. An **n8n workflow** ([`n8n/workflow.json`](n8n/workflow.json), with personal details removed - see [its README](n8n/README.md)) pulls fresh headlines from a dozen+ RSS feeds, dedupes them, and sends each one to **Gemini** for classification (sentiment, importance, category) and - periodically - a synthesized "state of the asset right now" read across the last 48 hours of signals.
2. Real price ticks (collected independently every 10 minutes) and macro indicators (S&P 500, Nasdaq, VIX, Treasury yields) land in **SQL Server** alongside the AI's output.
3. A **FastAPI backend** (`backend/`) measures each headline's actual price reaction against the real price history, computes benchmark-adjusted moves, and aggregates everything into a track record.
4. This **React frontend** renders all of it as one coherent, honest read per asset - never a raw number without a sentence explaining what it means.

## Decisions

| Decision | Why | What it costs |
|---|---|---|
| **Subtract what similar assets did** instead of showing the raw move | A stock that falls 3% while its whole industry falls 3% did not react to its own headline | What is left is a move that *followed* the news, not proof the news caused it. The page says "after", never "because" |
| **An ordinary-move bar that follows the market**: what 95% of ordinary moves stayed within over the last 60 days | One fixed bar counted December's turbulence as news | Most headlines end up "inconclusive": 44 clear moves from 2,734 headlines (29 December 2026) |
| **One price move, one vote** | Thirty headlines on the same rally would count one lucky call thirty times | A much smaller sample, so conclusions come slowly |
| **Grade the AI against the simplest guess**, picked with hindsight | "80% right" means little if always saying "down" gets 64% | The honest result so far is "ahead, but maybe luck" |
| **No price forecasts, in three layers**: the instructions forbid them, the answer format has no field for them, and a filter removes what slips through | The site explains; it doesn't predict. A filter alone hides the problem instead of fixing it | The AI's up/down call still exists as a single word, because that is what gets graded |
| **Count what the filter removes** (`python -m app.forecast_check`, per day in `Forecast_Filter_Daily`) | Otherwise nobody would notice the instructions had stopped working. Until 29 December 2026 the answer format itself asked for three price paths, so all 205 summaries stored in that format had them (the site hid them) | The patterns can't recognise every wording, so a low count is a good sign, not proof |
| **n8n for collecting, Python for measuring** | Feeds and AI calls are easy to follow and retry on a canvas; the measurement has to be tested | Two places to look when something breaks |
| **The demo is a dated file built from an allow-list** | It opens without a server, and a new API field can't leak a source's data by accident | It is not live |

## Features

- Per-asset overview with a live "what's happening right now" synthesis
- Full news-impact history: every headline, its real 1h/24h price reaction, and whether the AI's call was confirmed, went against it, or was inconclusive
- "This week's biggest movers" - ranked by actual measured impact, not how loud the headline sounded; each one a different stretch of prices, so one big day is never listed twice
- "What happened to what we said to watch": each new AI summary reports on the previous one's watch items (good sign, bad sign, mixed, or no news yet) and names the headline; the site shows it only if that headline really exists in the feed, with the price move measured since the item was first raised
- What Nvidia's biggest customers are spending: Microsoft, Alphabet, Amazon and Meta's quarterly spending on buildings and equipment from their SEC filings, with the change on a year earlier
- TSMC's sales month by month - the earliest public read on chip demand - from its monthly reports filed with the SEC (its own website refuses automated requests, so the official filing is used instead)
- Borrowed bets on Bitcoin: open positions, the fee one side pays the other, and how many bet on a rise (Binance perpetual futures), each against its usual level - with a flag when a rush of closed bets, not news, is moving the price
- The page keeps itself current: every part re-fetches every 5 minutes and when you come back to the tab, plus a Refresh button (30-second wait between presses) - new data is swapped in place, so nothing flashes, jumps or loses its scroll position
- A "How we measure" page: the whole method in plain words - three prices per headline, taking the market out, when a move counts, the three verdicts, counting fairly, grading the AI, and the limits - with every number on it read live from the code and data
- "Check it yourself" on every judged headline: the price before and after, what its peers did over the same window, the difference, the size a move needs to count, and the call it was compared with - every verdict can be redone by hand
- An AI track record with an honest confidence-calibration check (is the AI's stated confidence actually predictive?)
- A macro-context read that compares each asset's move against the broader market in plain language, not a wall of index numbers
- A "new since your last visit" indicator and a first-time-visitor "how to read this" explainer
- Ongoing stories: follow-up headlines grouped into one story, with how much that story has moved the price so far
- Neighbours and spillover: does news about Nvidia's customers, suppliers and rivals move Nvidia - and does Nvidia news move Bitcoin?
- "What kinds of news really move it": which categories of headline have historically moved each asset, and which barely do
- Who is trading and how people feel: trading volume against the usual for that time of day, and the Stocktwits crowd against its own normal
- Upcoming scheduled events (inflation reports, Fed decisions, Nvidia earnings) with a countdown
- Every number carries its time: prices show "as of", and AI summaries say when they were written and warn when the price has moved since
- Plain-language hover explanations for every technical term, from one central glossary
- "Just happened": the result of a scheduled event from the last two days (e.g. a Fed decision), with the headline that reported it and the first-hour move against a normal hour
- Nvidia's business behind the price: reported quarters from SEC filings, the company's own forecast for next quarter, and how its past forecasts turned out
- "Whose move was it this week?": the week's move split into the whole market, the asset's group (chip stocks / Ether) and the asset's own share
- The AI's track record set against a simple guess, and every claim in the AI summary linked to the headline it came from

![The AI's track record for Bitcoin: 26 of 33 right, against 22 for a simple guess, and whether its confidence means anything](docs/screenshot-track-record.png)

![NVIDIA's results, its own forecast, and what its biggest customers spend](docs/screenshot-business.png)

Every verdict can be redone by hand - "Check it yourself" lays out the prices, what the peers did, the bar a move had to pass and the call:

![Check it yourself - the working behind one verdict](docs/screenshot-check-it-yourself.png)

The "How we measure" page explains the whole method in plain words, with live numbers:

![How we measure - when a move counts, and the three verdicts](docs/screenshot-how-we-measure.png)

## Running it locally

**With one command** - needs only Docker (about 2 GB of memory and disk for SQL Server):

```bash
docker compose up --build
```

Then open http://localhost:8088. It starts SQL Server, creates every table and view, fills them with **made-up sample data** (the page says so), and runs the Python service and the site. No accounts or keys. The collectors and the n8n AI pipeline are not part of it, so nothing new arrives. `docker compose down -v` removes everything again. Starting it accepts Microsoft's [licence for SQL Server Developer Edition](https://aka.ms/mssqllicense) (free, not for production).

**By hand**, against your own SQL Server:

**Frontend**
```bash
npm install
cp .env.example .env   # only needed if your backend runs somewhere other than localhost:5146
npm run dev
```

**Backend** - see [`backend/README.md`](backend/README.md) for the full setup (Python venv, SQL Server connection, endpoint list).

To read Nvidia's own forecast from its earnings press releases, set `SEC_CONTACT_EMAIL` in `backend/.env`: the SEC filings archive refuses automated requests without a contact email. Without it, that part is simply left out.

**Database** - `python -m tools.init_db` in `backend/` creates the database and runs every script in [`backend/sql`](backend/sql); add `--sample` for the made-up data. Without data the site loads but has nothing to show.

**The [live demo](https://pouria728.github.io/market-move-intelligence/)** is a build of the same site that reads a snapshot file instead of the API. To refresh it, run `python -m tools.export_demo` in `backend/` with the backend running and push the result; GitHub Actions checks it in a real browser (`npm run test:demo`) and publishes it. Only what each source's terms allow is exported - see [the source table](docs/PRODUCT.md#data-sources-cleared-for-public-display).

The pictures and the tour above are made from it with `npm run media`.

## Tech stack

**Frontend** — React 18 · Vite · JavaScript (JSX) · custom-built CSS design system (no UI library) · REST API consumption

**Backend** — Python · FastAPI · REST API design · pyodbc · SQL Server · parameterized queries

**AI / data pipeline** — Google Gemini (LLM) · prompt engineering · n8n workflow automation · RSS ingestion · scheduled ETL into SQL Server

**Verification** — pytest (195 backend tests on the measurement logic) · GitHub Actions (frontend build + backend compile + tests on every push) · Playwright failure test (every endpoint failing in turn, `npm run test:failures`) · Lighthouse and axe (WCAG 2.1 AA) checks

## Known limitations / what's next

Being upfront about the current state, not just the highlights:

- **Tests cover the measurement logic, not the whole app.** The 195 backend tests check how news is judged, timed and graded (see [Tests](#tests)). The screens are tested for what they promise the reader; the SQL queries and the rest of the interface are still checked by hand with Playwright against a live local instance.
- **The live demo is a snapshot, not a live feed.** The full site needs its database and collectors running, and some of its sources may not be shown publicly, so the demo shows this project's own computed results from one day, with links to the sources.
- **Part of the data pipeline runs outside this repo.** The n8n workflow is included ([`n8n/`](n8n/README.md), credentials removed), but the scheduled price collectors run as separate scripts on the machine that hosts it.
- **Possible next steps:** a historical backtest view (what a call would have been worth over time, framed as measurement - not advice), a source-credibility breakdown (which outlets' headlines are actually move-predictive), and a confidence/mood trend over time instead of just the current snapshot.

## License

All rights reserved. This repository is shared publicly for portfolio and demonstration purposes - feel free to read through it, but it isn't licensed for reuse or redistribution.
