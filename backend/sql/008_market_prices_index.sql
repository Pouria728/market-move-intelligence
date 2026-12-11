-- Market_Prices had only its ID index, so every "latest price" / "price 24h ago"
-- lookup (n8n's VW_Market_Intelligence, the dashboard API) scanned the whole
-- table. While the price collector was writing, those scans waited behind it and
-- n8n's 15-second SQL timeout stopped whole runs (seen 2026-12-10).
-- Same shape as the existing IX_Macro_Indicators_Symbol_Time. Additive only.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Market_Prices_Symbol_Time'
               AND object_id = OBJECT_ID('dbo.Market_Prices'))
    CREATE NONCLUSTERED INDEX IX_Market_Prices_Symbol_Time
        ON dbo.Market_Prices (Asset_Symbol, Record_Time)
        INCLUDE (Price);
