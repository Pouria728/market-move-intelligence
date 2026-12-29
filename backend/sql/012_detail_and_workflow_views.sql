-- Views that existed only in the live database until now, unchanged:
-- the asset page (reads vw_Dashboard_AssetOverview, so it comes after 010) and
-- the price context the n8n workflow gives the AI.
CREATE OR ALTER VIEW dbo.vw_Dashboard_AssetDetail
AS
WITH SignalStats AS
(
    SELECT
        Asset_Symbol,

        COUNT(*) AS Total_Signals,

        SUM(CASE WHEN Importance = 'High' THEN 1 ELSE 0 END) AS High_Importance_Signals,
        SUM(CASE WHEN Importance = 'Medium' THEN 1 ELSE 0 END) AS Medium_Importance_Signals,
        SUM(CASE WHEN Importance = 'Low' THEN 1 ELSE 0 END) AS Low_Importance_Signals,

        SUM(CASE WHEN Sentiment = 'Bullish' THEN 1 ELSE 0 END) AS Bullish_Signals,
        SUM(CASE WHEN Sentiment = 'Bearish' THEN 1 ELSE 0 END) AS Bearish_Signals,
        SUM(CASE WHEN Sentiment = 'Mixed' THEN 1 ELSE 0 END) AS Mixed_Signals,

        MAX(Event_Time) AS Last_Signal_Time
    FROM dbo.vw_Dashboard_EventMarkers
    GROUP BY Asset_Symbol
),
LatestSignal AS
(
    SELECT
        Signal_ID,
        Asset_Symbol,
        Event_Time,
        Event_Title,
        Sentiment,
        Importance,
        Trading_Signal,
        Market_State,
        Summary,
        Analyst_Summary,
        Market_Narrative,
        Confidence,
        ROW_NUMBER() OVER (
            PARTITION BY Asset_Symbol
            ORDER BY Event_Time DESC, Signal_ID DESC
        ) AS rn
    FROM dbo.vw_Dashboard_EventMarkers
)
SELECT
    ov.Asset_Symbol,
    ov.Asset_Name,

    ov.Current_Price,
    ov.Current_Price_Time,
    ov.Avg_Price_24h,
    ov.Max_Price_24h,
    ov.Min_Price_24h,
    ov.Price_Records_24h,
    ov.Price_24h_Ago,
    ov.Change_24h_Percent,

    ov.Market_Mood,
    ov.Mood_Confidence,
    ov.What_Is_Happening_Now,
    ov.Why_Is_It_Moving,
    ov.Short_Term_View,
    ov.Long_Term_View,
    ov.Biggest_Risk,
    ov.Biggest_Opportunity,
    ov.What_To_Watch_Next,
    ov.AI_Insight,
    ov.Mood_Record_Time,

    ISNULL(ss.Total_Signals, 0) AS Total_Signals,
    ISNULL(ss.High_Importance_Signals, 0) AS High_Importance_Signals,
    ISNULL(ss.Medium_Importance_Signals, 0) AS Medium_Importance_Signals,
    ISNULL(ss.Low_Importance_Signals, 0) AS Low_Importance_Signals,

    ISNULL(ss.Bullish_Signals, 0) AS Bullish_Signals,
    ISNULL(ss.Bearish_Signals, 0) AS Bearish_Signals,
    ISNULL(ss.Mixed_Signals, 0) AS Mixed_Signals,

    ss.Last_Signal_Time,

    ls.Signal_ID AS Latest_Signal_ID,
    ls.Event_Time AS Latest_Event_Time,
    ls.Event_Title AS Latest_Event_Title,
    ls.Sentiment AS Latest_Sentiment,
    ls.Importance AS Latest_Importance,
    ls.Trading_Signal AS Latest_Trading_Signal,
    ls.Market_State AS Latest_Market_State,
    ls.Summary AS Latest_Summary,
    ls.Analyst_Summary AS Latest_Analyst_Summary,
    ls.Market_Narrative AS Latest_Market_Narrative,
    ls.Confidence AS Latest_Signal_Confidence

FROM dbo.vw_Dashboard_AssetOverview ov
LEFT JOIN SignalStats ss
    ON ss.Asset_Symbol = ov.Asset_Symbol
LEFT JOIN LatestSignal ls
    ON ls.Asset_Symbol = ov.Asset_Symbol
   AND ls.rn = 1;
GO
-- Replaces the all-history, always-"Strong Bullish" price context fed to the
-- AI with a recent-window one: 24h and 7d change, where price sits in the
-- 7-day range, and the broad market/macro backdrop (VIX, 10Y yield, S&P 500
-- 24h move) so the AI can tell an asset-specific move from a market-wide one.
CREATE OR ALTER VIEW dbo.VW_Market_Intelligence AS
WITH Current_ AS (
    SELECT Asset_Symbol, Price AS Current_Price, Record_Time AS Current_Price_Time,
           ROW_NUMBER() OVER (PARTITION BY Asset_Symbol ORDER BY Record_Time DESC) AS rn
    FROM dbo.Market_Prices
),
Price_24h_Ago AS (
    SELECT Asset_Symbol, Price AS Price_24h_Ago,
           ROW_NUMBER() OVER (PARTITION BY Asset_Symbol
               ORDER BY ABS(DATEDIFF(SECOND, Record_Time, DATEADD(HOUR, -24, GETDATE())))) AS rn
    FROM dbo.Market_Prices
    WHERE Record_Time BETWEEN DATEADD(HOUR, -30, GETDATE()) AND DATEADD(HOUR, -18, GETDATE())
),
Price_7d_Ago AS (
    SELECT Asset_Symbol, Price AS Price_7d_Ago,
           ROW_NUMBER() OVER (PARTITION BY Asset_Symbol
               ORDER BY ABS(DATEDIFF(MINUTE, Record_Time, DATEADD(DAY, -7, GETDATE())))) AS rn
    FROM dbo.Market_Prices
    WHERE Record_Time BETWEEN DATEADD(DAY, -8, GETDATE()) AND DATEADD(DAY, -6, GETDATE())
),
Range_7d AS (
    SELECT Asset_Symbol, MIN(Price) AS Low_7d, MAX(Price) AS High_7d, COUNT(*) AS Records_7d
    FROM dbo.Market_Prices
    WHERE Record_Time >= DATEADD(DAY, -7, GETDATE())
    GROUP BY Asset_Symbol
),
Macro_Latest AS (
    SELECT Indicator_Symbol, Value,
           ROW_NUMBER() OVER (PARTITION BY Indicator_Symbol ORDER BY Record_Time DESC) AS rn
    FROM dbo.Macro_Indicators
),
Macro_24h_Ago AS (
    SELECT Indicator_Symbol, Value,
           ROW_NUMBER() OVER (PARTITION BY Indicator_Symbol
               ORDER BY ABS(DATEDIFF(SECOND, Record_Time, DATEADD(HOUR, -24, GETDATE())))) AS rn
    FROM dbo.Macro_Indicators
    WHERE Record_Time BETWEEN DATEADD(HOUR, -36, GETDATE()) AND DATEADD(HOUR, -12, GETDATE())
)
SELECT
    c.Asset_Symbol,
    c.Current_Price,
    ROUND((c.Current_Price - a24.Price_24h_Ago) / NULLIF(a24.Price_24h_Ago, 0) * 100, 2) AS Change_24h_Percent,
    ROUND((c.Current_Price - a7.Price_7d_Ago) / NULLIF(a7.Price_7d_Ago, 0) * 100, 2) AS Change_7d_Percent,
    r7.Low_7d,
    r7.High_7d,
    CASE WHEN r7.High_7d = r7.Low_7d THEN 50.0
         ELSE ROUND((c.Current_Price - r7.Low_7d) / (r7.High_7d - r7.Low_7d) * 100, 1)
    END AS Position_In_7d_Range_Percent,
    CASE
        WHEN (c.Current_Price - a24.Price_24h_Ago) / NULLIF(a24.Price_24h_Ago, 0) * 100 <= -3 THEN 'Sharp drop (last 24h)'
        WHEN (c.Current_Price - a24.Price_24h_Ago) / NULLIF(a24.Price_24h_Ago, 0) * 100 < -0.3 THEN 'Falling (last 24h)'
        WHEN (c.Current_Price - a24.Price_24h_Ago) / NULLIF(a24.Price_24h_Ago, 0) * 100 < 0.3 THEN 'Flat (last 24h)'
        WHEN (c.Current_Price - a24.Price_24h_Ago) / NULLIF(a24.Price_24h_Ago, 0) * 100 < 3 THEN 'Rising (last 24h)'
        ELSE 'Sharp rally (last 24h)'
    END AS Trend_Label,
    mv.Value AS VIX,
    my.Value AS US10Y_Yield,
    ROUND((ms.Value - ms24.Value) / NULLIF(ms24.Value, 0) * 100, 2) AS SP500_Change_24h_Percent
FROM Current_ c
JOIN Price_24h_Ago a24 ON a24.Asset_Symbol = c.Asset_Symbol AND a24.rn = 1
JOIN Price_7d_Ago a7 ON a7.Asset_Symbol = c.Asset_Symbol AND a7.rn = 1
JOIN Range_7d r7 ON r7.Asset_Symbol = c.Asset_Symbol
LEFT JOIN Macro_Latest mv ON mv.Indicator_Symbol = 'VIX' AND mv.rn = 1
LEFT JOIN Macro_Latest my ON my.Indicator_Symbol = 'US10Y' AND my.rn = 1
LEFT JOIN Macro_Latest ms ON ms.Indicator_Symbol = 'SP500' AND ms.rn = 1
LEFT JOIN Macro_24h_Ago ms24 ON ms24.Indicator_Symbol = 'SP500' AND ms24.rn = 1
WHERE c.rn = 1;
GO
