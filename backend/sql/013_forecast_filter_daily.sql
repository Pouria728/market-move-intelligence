-- 2026-12-29: how many price-forecast sentences the AI still writes, per day.
-- The site hides them (src/utils/noForecast.js); this shows whether the
-- instructions themselves work. Filled by app/forecast_check.py. Additive.
IF OBJECT_ID('dbo.Forecast_Filter_Daily', 'U') IS NULL
    CREATE TABLE dbo.Forecast_Filter_Daily (
        Day           DATE        NOT NULL,
        Kind          VARCHAR(20) NOT NULL,  -- 'headline' or 'summary'
        Ban_In_Prompt BIT         NOT NULL,  -- were forecasts already forbidden in the instructions?
        Answers       INT         NOT NULL,
        Sentences     INT         NOT NULL,
        Caught        INT         NOT NULL,
        PRIMARY KEY (Day, Kind, Ban_In_Prompt)
    );
