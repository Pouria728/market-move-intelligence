-- 5-minute prices including pre-market (4:00-9:30 New York) and after-hours
-- (16:00-20:00) trading, used only to measure how a stock reacted to news
-- that came out while the regular market was closed. Kept apart from
-- Market_Prices so the dashboard's current price and 24h change don't change.
-- Bar_End_Local is the moment the bar ends, on this PC's clock (same clock as
-- Market_Prices.Record_Time); Price is that bar's closing price.
IF OBJECT_ID('dbo.Market_Prices_Extended', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Market_Prices_Extended (
        ID            INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol  VARCHAR(10)    NOT NULL,  -- NVDA, or SMH (chip-sector fund used as the benchmark)
        Bar_End_Local DATETIME2(0)   NOT NULL,
        Price         DECIMAL(18, 6) NOT NULL,
        Session       VARCHAR(10)    NOT NULL,  -- pre / regular / post
        Source        VARCHAR(20)    NOT NULL,
        CONSTRAINT UQ_Market_Prices_Extended UNIQUE (Asset_Symbol, Bar_End_Local)
    );
END
GO
