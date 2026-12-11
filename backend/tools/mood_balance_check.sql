-- Is the rewritten mood prompt (live since 2026-12-08) more balanced and
-- more honest about confidence than the old one?
-- New-prompt rows are the ones with Scenarios_JSON filled.
-- Run:  sqlcmd -S . -d BTC-NVDA-Dashoard -E -W -i mood_balance_check.sql
SET NOCOUNT ON;

SELECT
    CASE WHEN Scenarios_JSON IS NULL THEN '1 old prompt' ELSE '2 new prompt' END AS Prompt,
    Asset_Symbol,
    COUNT(*)                                                         AS Summaries,
    SUM(CASE WHEN Mood_Sentiment = 'Bullish' THEN 1 ELSE 0 END)      AS Bullish,
    SUM(CASE WHEN Mood_Sentiment = 'Bearish' THEN 1 ELSE 0 END)      AS Bearish,
    SUM(CASE WHEN Mood_Sentiment = 'Mixed'   THEN 1 ELSE 0 END)      AS Mixed,
    SUM(CASE WHEN Mood_Sentiment = 'Neutral' THEN 1 ELSE 0 END)      AS Neutral,
    CAST(AVG(CAST(Confidence AS FLOAT)) * 100 AS DECIMAL(5,1))       AS Avg_Confidence_Pct,
    CAST(MIN(Confidence) * 100 AS DECIMAL(5,1))                      AS Min_Confidence_Pct,
    CAST(MAX(Confidence) * 100 AS DECIMAL(5,1))                      AS Max_Confidence_Pct,
    MIN(Record_Time)                                                 AS First_Summary,
    MAX(Record_Time)                                                 AS Last_Summary
FROM dbo.Market_Mood
WHERE Record_Time >= '2026-11-01'
GROUP BY CASE WHEN Scenarios_JSON IS NULL THEN '1 old prompt' ELSE '2 new prompt' END, Asset_Symbol
ORDER BY Prompt, Asset_Symbol;

-- Did the new prompt fill every structured part? (A row with gaps means the
-- AI skipped a field or the parser fell back.)
SELECT
    ID, Asset_Symbol, Record_Time, Mood_Sentiment,
    CASE WHEN Risks_JSON         IS NULL OR Risks_JSON = ''         THEN 'missing' ELSE 'ok' END AS Risks,
    CASE WHEN Opportunities_JSON IS NULL OR Opportunities_JSON = '' THEN 'missing' ELSE 'ok' END AS Opportunities,
    CASE WHEN Watch_Items_JSON   IS NULL OR Watch_Items_JSON = ''   THEN 'missing' ELSE 'ok' END AS Watch_Items,
    CASE WHEN What_Changed       IS NULL OR What_Changed = ''       THEN 'missing' ELSE 'ok' END AS What_Changed,
    CASE WHEN Case_For_Up IS NULL OR Case_For_Down IS NULL          THEN 'missing' ELSE 'ok' END AS Case_Both_Ways
FROM dbo.Market_Mood
WHERE Scenarios_JSON IS NOT NULL
ORDER BY ID DESC;
