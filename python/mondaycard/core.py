"""Monday Card core rules (pure Python, no IRIS needed).

Every function takes plain rows (dicts keyed by SCO attribute names, the same
names as the SC_Data tables) so the logic runs the same under Embedded Python
inside IRIS and in the unit tests on the CSV files.
"""
from collections import defaultdict
from datetime import datetime, timedelta

AS_OF = datetime(2026, 12, 11, 23, 59, 59)   # the contest dataset snapshot
MIN_SHELF_DAYS = 21                          # a lot needs 3 weeks to ship in time
HUMIDITY_WARN = 85.0
HUMIDITY_CLEAR = 75.0


def _d(v):
    """Parse an SCO date/datetime value (str or datetime) or return None."""
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v
    s = str(v).strip().replace("T", " ")[:19]
    for fmt, n in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d %H:%M", 16), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(s[:n], fmt)
        except ValueError:
            pass
    return None


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


# ---------- Task 1: supplier on-time delivery ----------
def supplier_on_time(shipments, suppliers=None, as_of=AS_OF):
    """On-time rate per supplier.

    A delivered shipment is on time when it arrived on or before the committed
    arrival day (else the requested day). Shipments still on the road count as
    late once their committed day has passed (they are already late, and
    leaving them out would flatter the supplier).
    """
    names = {s["uid"]: s.get("name", s["uid"]) for s in (suppliers or [])}
    agg = defaultdict(lambda: {"delivered": 0, "onTime": 0, "lateOpen": 0,
                               "open": 0, "delayDays": 0.0})
    for s in shipments:
        sup = s.get("supplierId")
        promised = _d(s.get("committedTimeOfArrival")) or _d(s.get("requestedTimeOfArrival"))
        arrived = _d(s.get("actualTimeOfArrival")) or _d(s.get("deliveredDateTime"))
        a = agg[sup]
        if arrived:
            a["delivered"] += 1
            if promised is None or arrived.date() <= promised.date():
                a["onTime"] += 1
            else:
                a["delayDays"] += (arrived.date() - promised.date()).days
        else:
            a["open"] += 1
            if promised and promised.date() < as_of.date():
                a["lateOpen"] += 1
    out = []
    for sup, a in agg.items():
        base = a["delivered"] + a["lateOpen"]
        late = a["delivered"] - a["onTime"]
        out.append({
            "supplierId": sup,
            "supplier": names.get(sup, sup),
            "delivered": a["delivered"],
            "onTime": a["onTime"],
            "onTimePct": round(100.0 * a["onTime"] / base, 1) if base else None,
            "avgDelayDays": round(a["delayDays"] / late, 1) if late else 0.0,
            "inTransit": a["open"],
            "overdueInTransit": a["lateOpen"],
        })
    out.sort(key=lambda r: (r["onTimePct"] is None, r["onTimePct"] or 0))
    return out


# ---------- Task 2: next expiring lot ----------
def next_lot(inventory, product_id, as_of=AS_OF, min_days=MIN_SHELF_DAYS, site=None):
    """The in-stock lot of `product_id` that expires next and can still ship.

    Skips lots with no stock, expired lots and lots expiring within
    `min_days` days of `as_of` (a lot expiring exactly on day 21 is kept).
    Returns (lot or None, list of skipped lots with the reason).
    """
    cutoff = as_of + timedelta(days=min_days)
    ok, skipped = [], []
    for r in inventory:
        if r.get("productId") != product_id:
            continue
        if site and r.get("siteLocationId") != site:
            continue
        qty = _f(r.get("quantity"))
        exp = _d(r.get("expirationDate"))
        lot = {"lot": r.get("lotNumber") or r.get("uid"), "productId": product_id,
               "site": r.get("siteLocationId"), "quantity": qty,
               "expirationDate": exp.strftime("%Y-%m-%d %H:%M") if exp else None,
               "daysLeft": (exp.date() - as_of.date()).days if exp else None}
        if qty <= 0:
            continue
        if exp is None:
            lot["reason"] = "no expiration date"
            skipped.append(lot)
        elif exp <= as_of:
            lot["reason"] = "expired"
            skipped.append(lot)
        elif exp.date() < cutoff.date():
            lot["reason"] = "expires within %d days" % min_days
            skipped.append(lot)
        else:
            ok.append((exp, lot))
    ok.sort(key=lambda t: t[0])
    skipped.sort(key=lambda l: l["expirationDate"] or "")
    return (ok[0][1] if ok else None), skipped


def expiring_share(inventory, as_of=AS_OF, min_days=MIN_SHELF_DAYS):
    """% of units on hand that are expired or inside the 21-day window."""
    total = bad = 0.0
    cutoff = (as_of + timedelta(days=min_days)).date()
    for r in inventory:
        q = _f(r.get("quantity"))
        if q <= 0:
            continue
        total += q
        exp = _d(r.get("expirationDate"))
        if exp and exp.date() < cutoff:
            bad += q
    return round(100.0 * bad / total, 1) if total else 0.0


# ---------- Task 4 helpers ----------
def late_sales_orders(orders, lines, shipment_lines, as_of=AS_OF):
    """Open sales orders past their committed (else requested) ship date that
    still have something left to ship."""
    shipped = defaultdict(float)
    for sl in shipment_lines:
        shipped[sl.get("salesOrderLineId")] += _f(sl.get("quantityShipped"))
    remaining = defaultdict(float)
    for l in lines:
        left = _f(l.get("quantity")) - shipped[l.get("uid")]
        if left > 0:
            remaining[l.get("salesOrderId")] += left
    late = []
    for o in orders:
        if str(o.get("orderStatus", "")).lower() in ("closed", "cancelled", "canceled", "delivered"):
            continue
        due = _d(o.get("committedShipDate")) or _d(o.get("requestedShipDate"))
        if due and due.date() < as_of.date() and remaining[o.get("uid")] > 0:
            late.append({"order": o.get("uid"), "customerId": o.get("customerId"),
                         "dueShip": due.strftime("%Y-%m-%d"),
                         "daysLate": (as_of.date() - due.date()).days,
                         "unitsLeft": remaining[o.get("uid")],
                         "value": _f(o.get("orderValue"))})
    late.sort(key=lambda r: -r["daysLate"])
    return late


def revenue_by_product(lines, products=None):
    names = {p["uid"]: p.get("name", p["uid"]) for p in (products or [])}
    rev = defaultdict(float)
    for l in lines:
        rev[l.get("productId")] += _f(l.get("value"))
    out = [{"productId": k, "product": names.get(k, k), "revenue": round(v, 2)}
           for k, v in rev.items()]
    out.sort(key=lambda r: -r["revenue"])
    return out


# ---------- Task 3: humidity ----------
def humidity_peak(hourly_times, hourly_rh, start, hours=72):
    """Peak relative humidity in the next `hours` from `start`, and the spell
    (consecutive hours at or above HUMIDITY_WARN) around it."""
    end = start + timedelta(hours=hours)
    pts = [( _d(t), _f(v)) for t, v in zip(hourly_times, hourly_rh) if v is not None]
    pts = [(t, v) for t, v in pts if t and start <= t < end]
    if not pts:
        return None
    i = max(range(len(pts)), key=lambda k: pts[k][1])
    lo = hi = i
    if pts[i][1] >= HUMIDITY_WARN:
        while lo > 0 and pts[lo - 1][1] >= HUMIDITY_WARN:
            lo -= 1
        while hi < len(pts) - 1 and pts[hi + 1][1] >= HUMIDITY_WARN:
            hi += 1
    return {"peak": pts[i][1], "at": pts[i][0].strftime("%Y-%m-%d %H:%M"),
            "spellFrom": pts[lo][0].strftime("%Y-%m-%d %H:%M"),
            "spellTo": pts[hi][0].strftime("%Y-%m-%d %H:%M"),
            "spellHours": (hi - lo + 1) if pts[i][1] >= HUMIDITY_WARN else 0}


def humidity_decision(peak, issue_open):
    """'open', 'close' or 'keep' with hysteresis (85% opens, under 75% closes)."""
    if peak is None:
        return "keep"
    if peak >= HUMIDITY_WARN and not issue_open:
        return "open"
    if peak < HUMIDITY_CLEAR and issue_open:
        return "close"
    return "keep"


# humidity-sensitive parts (chocolate melts/blooms, cookies go soft)
SENSITIVE_CATEGORIES = ("Chocolate", "Cookies", "Candy")


def at_risk_stock(inventory, products):
    cat = {p["uid"]: p.get("productCategory") for p in products}
    name = {p["uid"]: p.get("name") for p in products}
    agg = defaultdict(float)
    for r in inventory:
        if cat.get(r.get("productId")) in SENSITIVE_CATEGORIES:
            agg[r.get("productId")] += _f(r.get("quantity"))
    return sorted(({"productId": k, "product": name.get(k, k), "units": v}
                   for k, v in agg.items() if v > 0), key=lambda r: -r["units"])
