-- 2026-12-10: mood row 718 holds NVIDIA's text under BTC (old position-based
-- merge in n8n mixed the two assets). Rows are never deleted; instead a row can
-- be marked excluded so the site and the AI track record ignore it.
IF COL_LENGTH('dbo.Market_Mood', 'Is_Excluded') IS NULL
    ALTER TABLE dbo.Market_Mood ADD Is_Excluded bit NOT NULL
        CONSTRAINT DF_Market_Mood_Is_Excluded DEFAULT 0;
GO
IF COL_LENGTH('dbo.Market_Mood', 'Exclusion_Reason') IS NULL
    ALTER TABLE dbo.Market_Mood ADD Exclusion_Reason nvarchar(300) NULL;
GO
UPDATE dbo.Market_Mood
SET Is_Excluded = 1,
    Exclusion_Reason = N'NVIDIA text saved under BTC by the old n8n merge (fixed 2026-12-10)'
WHERE ID = 718 AND Asset_Symbol = 'BTC';
GO
-- Same view as 009, latest-mood filter also skips excluded rows.
CREATE OR ALTER VIEW dbo.vw_Dashboard_AssetOverview
AS
WITH LatestPrice AS
(
    SELECT
        ID,
        Asset_Symbol,
        Price AS Current_Price,
        Record_Time AS Current_Price_Time,
        ROW_NUMBER() OVER (
            PARTITION BY Asset_Symbol
            ORDER BY Record_Time DESC, ID DESC
        ) AS rn
    FROM dbo.Market_Prices
),
PriceStats24h AS
(
    SELECT
        Asset_Symbol,
        AVG(CAST(Price AS DECIMAL(18, 4))) AS Avg_Price_24h,
        MAX(Price) AS Max_Price_24h,
        MIN(Price) AS Min_Price_24h,
        COUNT(*) AS Price_Records_24h
    FROM dbo.Market_Prices
    WHERE Record_Time >= DATEADD(HOUR, -24, GETDATE())
    GROUP BY Asset_Symbol
),
Price24hAgo AS
(
    SELECT
        p.Asset_Symbol,
        p.Price AS Price_24h_Ago,
        p.Record_Time AS Price_24h_Ago_Time,
        ROW_NUMBER() OVER (
            PARTITION BY p.Asset_Symbol
            ORDER BY ABS(DATEDIFF(SECOND, p.Record_Time, DATEADD(HOUR, -24, GETDATE())))
        ) AS rn
    FROM dbo.Market_Prices p
    WHERE p.Record_Time >= DATEADD(HOUR, -30, GETDATE())
      AND p.Record_Time <= DATEADD(HOUR, -18, GETDATE())
),
LatestMood AS
(
    SELECT
        ID,
        Asset_Symbol,
        Market_Mood,
        What_Happened,
        Why_It_Matters,
        Short_Term_View,
        Long_Term_View,
        Biggest_Risk,
        Biggest_Opportunity,
        What_To_Watch_Next,
        Market_Lesson,
        Confidence,
        Record_Time AS Mood_Record_Time,
        ROW_NUMBER() OVER (
            PARTITION BY Asset_Symbol
            ORDER BY Record_Time DESC, ID DESC
        ) AS rn
    FROM dbo.Market_Mood
    -- Skip rows the n8n parser could not read (saved as 'Parsing Failed'), so a
    -- bad AI answer never replaces the last good summary on the page.
    WHERE Market_Mood IS NOT NULL AND Market_Mood <> 'Parsing Failed' AND Is_Excluded = 0
)
SELECT
    lp.Asset_Symbol,

    CASE 
        WHEN lp.Asset_Symbol = 'BTC' THEN 'Bitcoin'
        WHEN lp.Asset_Symbol = 'NVDA' THEN 'NVIDIA'
        ELSE lp.Asset_Symbol
    END AS Asset_Name,

    lp.Current_Price,
    lp.Current_Price_Time,

    ps.Avg_Price_24h,
    ps.Max_Price_24h,
    ps.Min_Price_24h,
    ps.Price_Records_24h,

    p24.Price_24h_Ago,

    CASE
        WHEN p24.Price_24h_Ago IS NULL OR p24.Price_24h_Ago = 0 THEN NULL
        ELSE 
            CAST(
                ((lp.Current_Price - p24.Price_24h_Ago) / p24.Price_24h_Ago) * 100
                AS DECIMAL(18, 4)
            )
    END AS Change_24h_Percent,

    lm.Market_Mood,
    lm.Confidence AS Mood_Confidence,

    lm.What_Happened AS What_Is_Happening_Now,
    lm.Why_It_Matters AS Why_Is_It_Moving,
    lm.Short_Term_View,
    lm.Long_Term_View,
    lm.Biggest_Risk,
    lm.Biggest_Opportunity,
    lm.What_To_Watch_Next,
    lm.Market_Lesson AS AI_Insight,
    lm.Mood_Record_Time

FROM LatestPrice lp
LEFT JOIN PriceStats24h ps
    ON ps.Asset_Symbol = lp.Asset_Symbol
LEFT JOIN Price24hAgo p24
    ON p24.Asset_Symbol = lp.Asset_Symbol
   AND p24.rn = 1
LEFT JOIN LatestMood lm
    ON lm.Asset_Symbol = lp.Asset_Symbol
   AND lm.rn = 1
WHERE lp.rn = 1;
