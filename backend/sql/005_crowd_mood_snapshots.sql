-- Snapshots of what people posting about an asset on Stocktwits say they
-- think (each post's own Bullish/Bearish tag). Kept over time because this
-- crowd leans bullish most of the time - a reading only means something
-- next to what is normal for it. Filled by the API (app/crowd_mood.py),
-- at most once every 30 minutes per asset while the dashboard is open.
IF OBJECT_ID('dbo.Crowd_Mood_Snapshots', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Crowd_Mood_Snapshots (
        ID                  INT IDENTITY(1,1) PRIMARY KEY,
        Asset_Symbol        VARCHAR(10)   NOT NULL,
        Source              VARCHAR(20)   NOT NULL,
        Taken_At_UTC        DATETIME2(0)  NOT NULL,
        Posts               INT           NOT NULL,
        Bullish_Posts       INT           NOT NULL,
        Bearish_Posts       INT           NOT NULL,
        Oldest_Post_UTC     DATETIME2(0)  NOT NULL,
        Newest_Post_UTC     DATETIME2(0)  NOT NULL
    );
    CREATE INDEX IX_Crowd_Mood_Snapshots_Asset_Time
        ON dbo.Crowd_Mood_Snapshots (Asset_Symbol, Source, Taken_At_UTC);
END
