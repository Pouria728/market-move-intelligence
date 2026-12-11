-- 006: what kind of news each headline is, which ongoing story it belongs
-- to, and - when it is mainly about another company - which one and how it
-- relates (customer / supplier / competitor / partner). Filled by the signal
-- AI in n8n from 2026-12-08 on; older rows stay NULL (the backend falls back
-- to its keyword guess for the kind of news). Additive only.
IF COL_LENGTH('dbo.Market_Signals', 'News_Type') IS NULL
    ALTER TABLE dbo.Market_Signals ADD News_Type nvarchar(50) NULL;
IF COL_LENGTH('dbo.Market_Signals', 'Story') IS NULL
    ALTER TABLE dbo.Market_Signals ADD Story nvarchar(120) NULL;
IF COL_LENGTH('dbo.Market_Signals', 'Related_Company') IS NULL
    ALTER TABLE dbo.Market_Signals ADD Related_Company nvarchar(100) NULL;
IF COL_LENGTH('dbo.Market_Signals', 'Relation') IS NULL
    ALTER TABLE dbo.Market_Signals ADD Relation nvarchar(30) NULL;
