-- The tables the project started with, as they were before migration 001.
-- Safe to run on an existing database: tables are only created when missing.
-- Names and types match the live database, including its history (sizes that
-- grew, columns nobody would choose today).
IF OBJECT_ID('dbo.Market_Prices', 'U') IS NULL
    CREATE TABLE dbo.Market_Prices (
        ID           INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol VARCHAR(10)    NOT NULL,
        Price        DECIMAL(18, 2) NOT NULL,
        Record_Time  DATETIME       NULL DEFAULT GETDATE(),
        Source       VARCHAR(20)    NULL
    );
GO
-- Peers and the broad market: ETH, QQQ, SOX, SP500, NASDAQ, VIX, US10Y, US3M.
IF OBJECT_ID('dbo.Macro_Indicators', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Macro_Indicators (
        ID               INT IDENTITY(1,1) PRIMARY KEY,
        Indicator_Symbol VARCHAR(20) NOT NULL,
        Value            FLOAT       NOT NULL,
        Record_Time      DATETIME    NOT NULL DEFAULT GETDATE(),
        Source           VARCHAR(20) NULL
    );
    CREATE INDEX IX_Macro_Indicators_Symbol_Time ON dbo.Macro_Indicators (Indicator_Symbol, Record_Time);
END
GO
-- One row per headline, with the AI's reading of it.
IF OBJECT_ID('dbo.Market_Signals', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Market_Signals (
        ID               INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol     VARCHAR(10)    NULL,
        Sentiment        VARCHAR(50)    NULL,
        Importance       VARCHAR(50)    NULL,
        Trading_Signal   VARCHAR(100)   NULL,  -- not used or shown
        Summary          NVARCHAR(MAX)  NULL,
        Record_Time      DATETIME       NULL DEFAULT GETDATE(),
        Market_State     NVARCHAR(MAX)  NULL,
        Short_Term_View  NVARCHAR(MAX)  NULL,
        Long_Term_View   NVARCHAR(MAX)  NULL,
        Confidence       VARCHAR(50)    NULL,
        Analyst_Summary  NVARCHAR(MAX)  NULL,
        Market_Narrative NVARCHAR(MAX)  NULL,
        Source_URL       NVARCHAR(1000) NULL,
        Source_Name      NVARCHAR(200)  NULL,
        Article_Title    NVARCHAR(500)  NULL,
        Source_URL_Hash  AS CONVERT(VARBINARY(32), HASHBYTES('SHA2_256', ISNULL(Source_URL, N''))) PERSISTED,
        Published_Time   DATETIME2      NULL
    );
END
GO
-- A filtered index needs these settings (sqlcmd turns the first one off).
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Market_Signals_Source_URL_Hash')
    CREATE INDEX IX_Market_Signals_Source_URL_Hash ON dbo.Market_Signals (Source_URL_Hash) WHERE Source_URL IS NOT NULL;
GO
-- One row per "state of the asset" summary.
IF OBJECT_ID('dbo.Market_Mood', 'U') IS NULL
    CREATE TABLE dbo.Market_Mood (
        ID                 INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol       VARCHAR(20)   NOT NULL,
        Market_Mood        NVARCHAR(100) NULL,
        What_Happened      NVARCHAR(MAX) NULL,
        Why_It_Matters     NVARCHAR(MAX) NULL,
        Short_Term_View    NVARCHAR(MAX) NULL,
        Long_Term_View     NVARCHAR(MAX) NULL,
        Biggest_Risk       NVARCHAR(MAX) NULL,
        Biggest_Opportunity NVARCHAR(MAX) NULL,
        What_To_Watch_Next NVARCHAR(MAX) NULL,
        Market_Lesson      NVARCHAR(MAX) NULL,
        Confidence         DECIMAL(5, 2) NULL,
        Record_Time        DATETIME      NULL DEFAULT GETDATE(),
        Mood_Sentiment     VARCHAR(50)   NULL
    );
GO
CREATE OR ALTER VIEW dbo.vw_Dashboard_EventMarkers
AS
SELECT
    ID AS Signal_ID,
    Asset_Symbol,
    Record_Time AS Event_Time,

    LEFT(ISNULL(Summary, N''), 120) AS Event_Title,

    Sentiment,
    Importance,
    Trading_Signal,
    Market_State,

    Short_Term_View,
    Long_Term_View,
    Summary,
    Analyst_Summary,
    Market_Narrative,

    TRY_CAST(Confidence AS DECIMAL(10, 4)) AS Confidence,

    CASE
        WHEN Sentiment = 'Bullish' THEN '#22c55e'
        WHEN Sentiment = 'Bearish' THEN '#ef4444'
        WHEN Sentiment = 'Mixed' THEN '#f59e0b'
        ELSE '#94a3b8'
    END AS Marker_Color,

    CASE
        WHEN Sentiment = 'Bearish' THEN 'belowBar'
        ELSE 'aboveBar'
    END AS Marker_Position,

    CASE
        WHEN Importance = 'High' THEN 3
        WHEN Importance = 'Medium' THEN 2
        ELSE 1
    END AS Marker_Size

FROM dbo.Market_Signals;
GO
CREATE OR ALTER VIEW dbo.vw_Dashboard_PriceHistory
AS
SELECT
    ID,
    Asset_Symbol,
    Price,
    Record_Time
FROM dbo.Market_Prices;
GO
