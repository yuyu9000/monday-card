"""Thin JSON wrappers used by the ObjectScript REST class MondayCard.API."""
from . import service as s

j = s.to_json


def card():
    return j(s.card())


def suppliers():
    return j({"asOf": s.core.AS_OF.strftime("%Y-%m-%d"),
              "rule": "on time = arrived on or before the committed day (else requested day); "
                      "shipments still on the road past that day count as late",
              "suppliers": s.suppliers()})


def next_lot(product, site=None):
    return j(s.next_lot(product, site))


def short_lots():
    return j({"asOf": s.core.AS_OF.strftime("%Y-%m-%d"), "lots": s.short_lots()})


def humidity_view(mode=None):
    return j(s.humidity(mode, act=False))


def humidity_act(mode=None):
    return j(s.humidity(mode, act=True))


def late_orders():
    rows = s.late_orders()
    return j({"count": len(rows), "value": round(sum(r["value"] for r in rows), 2), "orders": rows})


def revenue():
    return j(s.revenue())
