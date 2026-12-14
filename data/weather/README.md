# Recorded weather feed

`harrisburg-recorded.json` is the hourly Open-Meteo archive answer for the CrunchCo
Distribution Center (Harrisburg, PA, 40.2641,-76.7954), 8–13 Dec 2026, local time
(America/New_York). It was saved on 14 Dec 2026 from
`https://archive-api.open-meteo.com/v1/archive?latitude=40.2641&longitude=-76.7954&start_date=2026-12-08&end_date=2026-12-13&hourly=relative_humidity_2m,temperature_2m&timezone=America%2FNew_York`.

The contest's "today" is 11 Dec 2026, so by default the humidity check reads this file
and looks at the 72 hours from 11 Dec 00:00. Set `MC_WEATHER=live` to call the live
forecast API (`api.open-meteo.com/v1/forecast`) instead. Weather data by Open-Meteo.com (CC BY 4.0).
