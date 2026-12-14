"""Monday Card service layer: reads SC_Data.* with SQL and applies the rules in
core.py. Runs under Embedded Python in the SC namespace; the REST class
(MondayCard.API) calls these functions and returns their JSON."""
import json
import os
import urllib.request
from datetime import datetime, timedelta

import iris

from . import core

WAREHOUSE = "LOC-WARE-001"
LAT, LON = 40.2641, -76.7954          # CrunchCo Distribution Center, Harrisburg PA
HUMIDITY_ISSUE_UID = "MC-HUMIDITY-" + WAREHOUSE
DATA_DIR = os.environ.get("MC_DATA_ROOT", "/opt/mondaycard/data")


def _table(table, cols, where=""):
    sql = "SELECT %s FROM SC_Data.%s %s" % (", ".join(cols), table, where)
    return [dict(zip(cols, (None if v is None else str(v) for v in r)))
            for r in iris.sql.exec(sql)]


# ---------------- data access ----------------
def _suppliers():
    return _table("Supplier", ["uid", "name"])


def _products():
    return _table("Product", ["uid", "name", "productCategory", "productFamily", "type"])


def _inventory():
    return _table("ProductInventory", ["uid", "lotNumber", "productId", "siteLocationId",
                                       "quantity", "expirationDate"])


def _supply_shipments():
    return _table("SupplyShipment", ["uid", "supplierId", "status", "committedTimeOfArrival",
                                     "requestedTimeOfArrival", "actualTimeOfArrival",
                                     "deliveredDateTime"])


# ---------------- Task 1 ----------------
def suppliers():
    return core.supplier_on_time(_supply_shipments(), _suppliers())


# ---------------- Task 2 ----------------
def next_lot(product_id, site=None):
    names = {p["uid"]: p["name"] for p in _products()}
    lot, skipped = core.next_lot(_inventory(), product_id, site=site)
    return {"productId": product_id, "product": names.get(product_id),
            "asOf": core.AS_OF.strftime("%Y-%m-%d"), "minShelfDays": core.MIN_SHELF_DAYS,
            "lot": lot, "skipped": skipped,
            "message": None if lot else "No lot of %s can still ship (all expired or "
                                         "expiring within %d days)." % (product_id, core.MIN_SHELF_DAYS)}


def short_lots():
    """Lots on hand that are expired or inside the 21-day window (pull them)."""
    names = {p["uid"]: p["name"] for p in _products()}
    cutoff = (core.AS_OF + timedelta(days=core.MIN_SHELF_DAYS)).date()
    out = []
    for r in _inventory():
        q = core._f(r["quantity"])
        e = core._d(r["expirationDate"])
        if q > 0 and e and e.date() < cutoff:
            days = (e.date() - core.AS_OF.date()).days
            out.append({"lot": r["lotNumber"] or r["uid"], "productId": r["productId"],
                        "product": names.get(r["productId"]), "site": r["siteLocationId"],
                        "quantity": q, "expirationDate": e.strftime("%Y-%m-%d"),
                        "daysLeft": days, "state": "expired" if days < 0 else "too short to ship"})
    out.sort(key=lambda x: x["daysLeft"])
    return out


# ---------------- Task 3: humidity ----------------
def _weather(mode=None):
    mode = (mode or os.environ.get("MC_WEATHER", "recorded")).lower()
    if mode == "live":
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
               "&hourly=relative_humidity_2m&forecast_days=4&timezone=America%%2FNew_York"
               % (LAT, LON))
        try:
            with urllib.request.urlopen(url, timeout=15) as f:
                d = json.load(f)
            start = datetime.now().replace(minute=0, second=0, microsecond=0)
            return d["hourly"], start, "Open-Meteo live forecast"
        except Exception as e:  # fall back to the recording, say so
            mode = "recorded (live call failed: %s)" % e.__class__.__name__
    with open(os.path.join(DATA_DIR, "weather", "harrisburg-recorded.json")) as f:
        d = json.load(f)
    start = datetime(core.AS_OF.year, core.AS_OF.month, core.AS_OF.day)
    return d["hourly"], start, "Open-Meteo recorded feed" + ("" if mode == "recorded" else ", " + mode)


def _open_issue():
    r = list(iris.sql.exec("SELECT ID, status FROM SC_Data.Issue WHERE uid = ?", HUMIDITY_ISSUE_UID))
    if r and str(r[0][1]).lower() != "closed":
        return r[0][0]
    return None


def humidity(mode=None, act=True):
    """Peak humidity for the next 72 h at the warehouse and the Issue decision.
    With act=True the SCO Issue is opened/closed."""
    hourly, start, source = _weather(mode)
    peak = core.humidity_peak(hourly["time"], hourly["relative_humidity_2m"], start)
    issue_id = _open_issue()
    decision = core.humidity_decision(peak and peak["peak"], issue_id is not None)
    at_risk = core.at_risk_stock(_inventory(), _products())
    if act and decision == "open":
        _create_issue(peak, at_risk, source)
    elif act and decision == "close":
        _close_issue(peak)
    return {"location": WAREHOUSE, "source": source,
            "windowStart": start.strftime("%Y-%m-%d %H:%M"), "hours": 72,
            "warnAt": core.HUMIDITY_WARN, "clearBelow": core.HUMIDITY_CLEAR,
            "peak": peak, "decision": decision,
            "issueOpen": (_open_issue() is not None), "issueUid": HUMIDITY_ISSUE_UID,
            "atRisk": at_risk[:8]}


def _create_issue(peak, at_risk, source):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    units = int(sum(a["units"] for a in at_risk))
    desc = ("Humidity %d%% at %s on %s (%d h >= %d%%): move %d units of chocolate/cookies/candy to dry room"
            % (peak["peak"], WAREHOUSE, peak["at"], peak["spellHours"], core.HUMIDITY_WARN, units))[:128]
    data = json.dumps({"peak": peak["peak"], "at": peak["at"], "spellHours": peak["spellHours"],
                       "spellFrom": peak["spellFrom"], "spellTo": peak["spellTo"],
                       "source": source[:60], "unitsAtRisk": units,
                       "top": [a["productId"] for a in at_risk[:5]]})[:512]
    exists = list(iris.sql.exec("SELECT ID FROM SC_Data.Issue WHERE uid = ?", HUMIDITY_ISSUE_UID))
    if exists:
        iris.sql.exec("UPDATE SC_Data.Issue SET status='open', closeTime=NULL, resolutionType=NULL, "
                      "resolutionNote=NULL, description=?, issueData=?, lastUpdatedTime=? WHERE uid=?",
                      desc, data, now, HUMIDITY_ISSUE_UID)
    else:
        iris.sql.exec(
            "INSERT INTO SC_Data.Issue (uid, status, issueCategory, triggerType, triggerObjectId, "
            "impactedObjectType, impactedObjectId, severity, urgency, source, processName, "
            "description, issueData, issueRegion) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            HUMIDITY_ISSUE_UID, "open", "Weather", "externalEvent", "open-meteo:%s,%s" % (LAT, LON),
            "Location", WAREHOUSE, 2, 2, "MondayCard", "MondayCard.Humidity", desc, data, "PA")


def _close_issue(peak):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    iris.sql.exec("UPDATE SC_Data.Issue SET status='closed', closeTime=?, resolutionType='noLongerValid', "
                  "resolutionUser='MondayCard', resolutionNote=? WHERE uid=?",
                  now, "Peak humidity back to %d%% (under %d%%)." % (peak["peak"], core.HUMIDITY_CLEAR),
                  HUMIDITY_ISSUE_UID)


# ---------------- Task 4 helpers ----------------
def late_orders(limit=None):
    orders = _table("SalesOrder", ["uid", "customerId", "orderStatus", "committedShipDate",
                                   "requestedShipDate", "orderValue"])
    lines = _table("SalesOrderLine", ["uid", "salesOrderId", "quantity"])
    ship = _table("SalesShipmentLine", ["salesOrderLineId", "quantityShipped"])
    names = {c["uid"]: c["name"] for c in _table("Customer", ["uid", "name"])}
    late = core.late_sales_orders(orders, lines, ship)
    for r in late:
        r["customer"] = names.get(r["customerId"], r["customerId"])
    return late[:limit] if limit else late


def revenue():
    lines = _table("SalesOrderLine", ["productId", "value"])
    return core.revenue_by_product(lines, _products())


def card():
    """The five lines of the Monday card, each with number, why and action."""
    sup = suppliers()
    worst = sup[0] if sup else None
    inv = _inventory()
    short = short_lots()
    hum = humidity(act=False)
    late = late_orders()
    rev = revenue()
    total_rev = sum(r["revenue"] for r in rev) or 1
    top = rev[0] if rev else None
    pick = []
    for pid in sorted({r["productId"] for r in inv if r["productId"]}):
        lot, _ = core.next_lot(inv, pid)
        if lot:
            pick.append(lot)
    pick.sort(key=lambda l: l["daysLeft"])
    pnames = {p["uid"]: p["name"] for p in _products()}
    for l in pick:
        l["product"] = pnames.get(l["productId"])
    lines = [
        {"n": 1, "title": "Call the worst supplier",
         "number": worst and "%s%% on time" % worst["onTimePct"],
         "detail": worst and "%s: %d of %d deliveries on time, %d shipments still on the road past their date."
                   % (worst["supplier"], worst["onTime"], worst["delivered"] + worst["overdueInTransit"],
                      worst["overdueInTransit"]),
         "action": "Ask for new dates on the overdue shipments before you promise stores anything.",
         "data": sup},
        {"n": 2, "title": "Pick these lots first",
         "number": "%d lots to pull" % len(short),
         "detail": "%s%% of units on hand are expired or expire within %d days. Next shippable lot per item listed below."
                   % (core.expiring_share(inv), core.MIN_SHELF_DAYS),
         "action": "Pull the short lots from the pick face; pick the listed lots first (FEFO).",
         "data": {"short": short[:15], "pickFirst": pick[:10]}},
        {"n": 3, "title": "Protect chocolate from humidity",
         "number": hum["peak"] and "%d%% peak" % hum["peak"]["peak"],
         "detail": hum["peak"] and "Peak %d%% at %s, %d h at or above %d%% in the next 72 h (%s)."
                   % (hum["peak"]["peak"], hum["peak"]["at"], hum["peak"]["spellHours"],
                      core.HUMIDITY_WARN, hum["source"]),
         "action": "Move chocolate and cookie stock to the dry room; an SCO Issue is opened at %d%%."
                   % core.HUMIDITY_WARN,
         "data": hum},
        {"n": 4, "title": "Ship the late store orders",
         "number": "%d late orders" % len(late),
         "detail": "Worth $%s; the oldest is %d days past its ship date."
                   % (format(round(sum(r["value"] for r in late)), ","), late[0]["daysLate"] if late else 0),
         "action": "Ship oldest first; call the stores with more than 5 days late.",
         "data": late[:15]},
        {"n": 5, "title": "Know where the money is",
         "number": top and "$%s" % format(round(top["revenue"]), ","),
         "detail": top and "%s brings %d%% of all order value."
                   % (top["product"], round(100 * top["revenue"] / total_rev)),
         "action": "Keep its parts in stock first when you reorder.",
         "data": rev[:10]},
    ]
    return {"asOf": core.AS_OF.strftime("%Y-%m-%d"), "site": WAREHOUSE, "lines": lines}


def to_json(obj):
    return json.dumps(obj, default=str)
