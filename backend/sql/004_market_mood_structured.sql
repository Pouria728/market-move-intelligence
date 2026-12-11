-- Richer hourly mood output (2026-12-07 prompt rewrite). All nullable: rows
-- written before the rewrite keep only the old single-sentence fields, and the
-- old fields (Biggest_Risk, Biggest_Opportunity, What_To_Watch_Next, ...) are
-- still filled for every new row, so nothing that reads them breaks.
--   Risks_JSON / Opportunities_JSON : [{"text": "...", "status": "new"|"ongoing"}]
--   Scenarios_JSON                  : {"base": {"text"}, "better": {"text","trigger"}, "worse": {"text","trigger"}}
--   Watch_Items_JSON                : [{"when": "Dec 10"|"Date not set", "item", "good_sign", "bad_sign"}]
--   What_Changed                    : what is different from the previous hourly summary
--   Case_For_Up / Case_For_Down     : the strongest reasons each way, written before the 24h call
IF COL_LENGTH('dbo.Market_Mood', 'Risks_JSON') IS NULL
    ALTER TABLE dbo.Market_Mood ADD
        Risks_JSON         NVARCHAR(MAX) NULL,
        Opportunities_JSON NVARCHAR(MAX) NULL,
        Scenarios_JSON     NVARCHAR(MAX) NULL,
        Watch_Items_JSON   NVARCHAR(MAX) NULL,
        What_Changed       NVARCHAR(MAX) NULL,
        Case_For_Up        NVARCHAR(MAX) NULL,
        Case_For_Down      NVARCHAR(MAX) NULL;
GO
