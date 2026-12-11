-- Scheduled market-moving events (Fed decisions, inflation / jobs / spending
-- reports, Nvidia earnings), past and upcoming. Filled by
-- app.collect_events; used for the "coming up" countdowns and for "what the
-- price did the previous times".
IF OBJECT_ID('dbo.Economic_Events', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Economic_Events (
        ID              INT IDENTITY(1,1) PRIMARY KEY,
        Event_Kind      NVARCHAR(30)  NOT NULL,   -- fed / cpi / jobs / pce / nvda_earnings
        Event_Time_Local DATETIME2(0) NOT NULL,   -- same naive local clock as Market_Prices
        Title           NVARCHAR(200) NOT NULL,
        Source_Name     NVARCHAR(100) NOT NULL,
        Source_URL      NVARCHAR(400) NULL,
        Updated_At      DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT UQ_Economic_Events UNIQUE (Event_Kind, Event_Time_Local)
    );
END
