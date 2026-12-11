-- Traded volume per time bar, used to measure how strongly the market
-- reacted after a headline (not just how far price moved).
-- Bar_Time_UTC is the bar's opening time in UTC.
IF OBJECT_ID('dbo.Market_Volume', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Market_Volume (
        ID               INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol     VARCHAR(10)    NOT NULL,
        Bar_Time_UTC     DATETIME2(0)   NOT NULL,
        Interval_Minutes INT            NOT NULL,
        Volume           DECIMAL(28, 8) NOT NULL,
        Buy_Volume       DECIMAL(28, 8) NULL,  -- taker-buy volume; crypto only
        Trade_Count      INT            NULL,
        Source           VARCHAR(20)    NOT NULL,
        CONSTRAINT UQ_Market_Volume_Bar UNIQUE (Asset_Symbol, Interval_Minutes, Bar_Time_UTC)
    );
END
