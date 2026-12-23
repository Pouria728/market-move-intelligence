-- 2026-12-23: what happened to the things the AI said to watch.
-- Each new mood summary reports, for the previous summary's watch items,
-- whether a headline in its 48 hours shows the good sign, the bad sign, a
-- mix, or no news yet - with the headline title it based that on. Stored as
-- JSON: [{ "item", "outcome", "evidence" }]. Additive; NULL for old rows.
IF COL_LENGTH('dbo.Market_Mood', 'Watch_Followups_JSON') IS NULL
    ALTER TABLE dbo.Market_Mood ADD Watch_Followups_JSON NVARCHAR(MAX) NULL;
