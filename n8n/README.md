# The news and AI pipeline (n8n)

`workflow.json` is the n8n workflow that feeds the dashboard: it reads the news,
has Gemini classify each headline, and every two hours writes the AI's overall
read of each asset. It is an export of the live workflow with everything
personal taken out - owner details, credential IDs and the workflow's dedup
memory. Nothing else was changed.

## What it does, every 3 minutes

1. **Read the news** - 9 RSS feeds: Google News searches for Bitcoin and Nvidia
   (major outlets only), Nvidia's newsroom, CoinDesk, Cointelegraph, Decrypt,
   The Block and Seeking Alpha.
2. **Clean up** - each feed is normalized to one shape, the same story from
   several outlets becomes one item (`Deduplicate News`), and headlines already
   in the database are dropped (`Check Existing Source URLs`).
3. **Classify each headline** - Gemini reads it with a strict prompt
   (`Build Signal AI Prompt`) and returns: good / bad / mixed for the asset, how
   important it is, the kind of news (from a fixed list), the ongoing story it
   belongs to (reusing the label only for the same saga), and any related
   company. Saved to `Market_Signals`.
4. **The overall read, every 2 hours per asset** (`Hourly Mood Gate`) - a second
   Gemini call reads the last 48 hours of headlines, the real price action, its
   own previous summary and how its recent up/down calls turned out
   (`Read Mood Feedback`). It writes what is happening, why the price is moving,
   risks and opportunities (new or ongoing), which events would help or hurt
   (never where the price is going - the instructions forbid it), what to watch -
   and what happened to the previous summary's watch items, naming the headline
   (the backend only shows it if that headline really exists). Saved to
   `Market_Mood`.

Failed AI calls are retried after 5, 10, 20 and 40 minutes; a lighter Gemini
model takes over when the main one is overloaded; and the gate only marks an
asset done once a parseable summary is saved.

## Running it yourself

1. Create the tables with the scripts in [`backend/sql`](../backend/sql).
2. In n8n, import `workflow.json`.
3. Create two credentials and select them in the nodes that show
   `REPLACE_WITH_YOUR_CREDENTIAL`:
   - **Google Gemini API** - a key from Google AI Studio (the free tier is enough
     at this schedule).
   - **Microsoft SQL** - your SQL Server connection.
4. Activate the workflow. Prices are collected separately (see the main README).

The SQL in the nodes uses the database name `BTC-NVDA-Dashoard`; change it if
yours is different.
