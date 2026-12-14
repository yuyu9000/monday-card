# Monday Card

**TL;DR** One screen (and a printable A4 card) that tells a warehouse lead what to do first on Monday. Five numbered lines, each with the number, why it matters and the action: the worst supplier, the lots to pick first (21-day rule), the humidity risk for the next 72 hours (opens an SCO Issue), the late store orders and where the money is. Built on InterSystems Supply Chain Orchestrator with Embedded Python, a native SCO KPI and a REST API. One command to run.

Made by Yuyu Studio for the InterSystems "Holiday Rush Supply Chain" programming contest.

![Monday Card](docs/card.png)

## Run it

You need Docker with Compose and about 4 GB of free disk.

```bash
git clone https://github.com/yuyu9000/monday-card.git
cd monday-card
docker compose up -d --build
```

The first build pulls the SCO Community image, downloads the official contest dataset from the organizers' setup repository ([isc-chlangle/sc-developer-contest-setup](https://github.com/isc-chlangle/sc-developer-contest-setup), `dataset/`), compiles the classes and loads the data (about two minutes). The CSV files are not stored in this repository. Then open:

| What | URL |
|---|---|
| Monday Card dashboard | http://localhost:52773/mondaycard/index.html |
| Card as JSON | http://localhost:52773/api/mondaycard/v1/card |
| Management Portal (`_SYSTEM` / `SYS`) | http://localhost:52773/csp/sys/UtilHome.csp |

## The five lines

| # | Line | Contest task | Rule |
|---|---|---|---|
| 1 | Call the worst supplier | Task 1, supplier on-time KPI | A delivered shipment is on time when it arrived on or before the committed day (else the requested day). Shipments still on the road past that day count as late, so a supplier cannot look good by not delivering. Also published as a native SCO KPI (below). |
| 2 | Pick these lots first | Task 2, next expiring lot | Per item, the in-stock lot that expires next and can still ship: lots already expired or expiring within 21 days of "today" (11 Dec 2026) are skipped. A lot that expires exactly on day 21 still ships. The card also lists the lots to pull from the pick face. |
| 3 | Protect chocolate from humidity | Task 3, external weather alert | Hourly relative humidity for the CrunchCo warehouse (Harrisburg, PA) from Open-Meteo. If the peak in the next 72 hours reaches 85%, an SCO Issue is opened on the warehouse location with the stock at risk (chocolate, cookies, candy). It closes again only when the peak drops under 75%, so it does not flap. |
| 4 | Ship the late store orders | Task 4, dashboard | Open sales orders past their committed (else requested) ship date that still have units left to ship, oldest first. |
| 5 | Know where the money is | Task 4, dashboard | Order value by basket. |

## REST API

Base: `http://localhost:52773/api/mondaycard/v1` (read-only, no login).

| Method | Path | Returns |
|---|---|---|
| GET | `/card` | the five lines with their numbers and detail data |
| GET | `/suppliers` | on-time % per supplier, worst first |
| GET | `/lots/next?item=PART007` (or `/lots/next/PART007`) | the next shippable lot and the lots skipped with the reason; 404 when no lot can ship |
| GET | `/lots/short` | lots expired or inside the 21-day window |
| GET | `/humidity` | 72-hour peak, spell, decision and stock at risk (no side effects) |
| POST | `/humidity/check` | same check, and opens or closes the SCO Issue |
| GET | `/orders/late` | late store orders |
| GET | `/revenue` | order value by product |

Example:

```bash
curl "http://localhost:52773/api/mondaycard/v1/lots/next?item=PART007"
```

## How it uses Supply Chain Orchestrator

* **Data model.** The official CSV files (downloaded at build time) are loaded into the SCO tables (`SC_Data.Supplier`, `SupplyShipment`, `ProductInventory`, `SalesOrder` and the rest) by an Embedded Python loader (`python/mondaycard/loader.py`). Column mapping lives in `data/official/mapping.json`. The SCO cubes are rebuilt after the load.
* **KPI.** `kpi/SupplierLateDelivery.json` is registered as an SCO KPI on the built-in `SupplyShipmentCube` (late = more than 8 hours after the committed arrival). Check it with
  `curl -u _SYSTEM:SYS http://localhost:52773/api/SC/scbi/v1/kpi/values/SupplierLateDelivery` → 41% late, so 59% on time across all suppliers.
* **Issues.** The humidity alert is a regular `SC_Data.Issue` (uid `MC-HUMIDITY-LOC-WARE-001`, category Weather, trigger `externalEvent`), so it shows up wherever SCO lists issues, for example `GET /api/SC/scdata/v1/issues`.
* **Scheduling.** The Task Manager job `MondayCard humidity check` runs every hour.

## Weather source

By default the check reads a recorded Open-Meteo feed for 8–13 Dec 2026 (`data/weather`), because the contest's "today" is 11 Dec 2026. That window peaks at 98% on 11 Dec 01:00, so the Issue opens on the first run. Set `MC_WEATHER=live` in `docker-compose.yml` to call the live forecast API; if the call fails, the check falls back to the recording and says so in the `source` field.

## Tests

The rules are plain Python (`python/mondaycard/core.py`) and are tested on the official data without IRIS:

```bash
./scripts/fetch-data.sh                 # downloads the 17 official CSV files into data/official
python3 -m unittest discover -s tests
```

## Project layout

```
Dockerfile, docker-compose.yml, iris.script   build and install
src/MondayCard/      API.cls (REST), Setup.cls (installer), HumidityTask.cls (hourly job)
python/mondaycard/   core.py (rules), loader.py, service.py, api.py
kpi/                 SCO KPI definition
web/                 dashboard (one HTML file, no framework, prints on one A4)
data/official/       mapping.json (CSV columns -> SCO attributes); the CSV files are fetched at build time
scripts/             fetch-data.sh for running the tests outside Docker
data/weather/        recorded Open-Meteo feed
tests/               unit tests
```

## Bonus points claimed

| Bonus | Where |
|---|---|
| Docker container usage | `Dockerfile`, `docker-compose.yml` |
| Embedded Python | loader, rules and REST handlers run as Embedded Python inside IRIS |
| InterSystems BI / KPI | SCO KPI on `SupplyShipmentCube`, cubes rebuilt on load |
| Online demo / article / video | to be added |

## Notes

Built with AI assistance (Claude). Dataset © 2026 InterSystems Corporation, MIT license, downloaded from the official contest setup repository. Weather data by Open-Meteo.com (CC BY 4.0). Code MIT, © 2026 Yuyu Studio.
