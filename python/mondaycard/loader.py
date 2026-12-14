"""Load the official contest CSV files into the SCO tables (SC_Data.*).

Runs under Embedded Python inside IRIS (namespace SC). Column names come from
mapping.json, so the CSV headers never leak into the SQL. Re-running the loader
is safe: every table we touch is emptied first (parents last on delete).
"""
import os
from datetime import datetime

import iris

from . import csvload

ORDER = ["Location", "Supplier", "Customer", "Carrier", "Product", "BOM",
         "ProductInventory", "InventoryThreshold", "PurchaseOrder",
         "PurchaseOrderLine", "SupplyShipment", "SupplyShipmentLine",
         "SalesOrder", "SalesOrderLine", "SalesShipment", "SalesShipmentLine",
         "DemandPlan"]


def _types(table):
    rs = iris.sql.exec(
        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA='SC_Data' AND TABLE_NAME=?", table)
    return {r[0]: r[1] for r in rs}


def _conv(v, typ):
    if v is None:
        return None
    v = str(v).strip()
    if v == "":
        return None
    if typ == "timestamp":
        s = v.replace("T", " ")[:19]
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass
        return None
    if typ == "bit":
        return 1 if v.upper() in ("1", "Y", "YES", "TRUE") else 0
    if typ in ("numeric", "integer", "bigint"):
        try:
            return float(v) if typ == "numeric" else int(float(v))
        except ValueError:
            return None
    return v


def _exec_quiet(sql, *args):
    """iris.sql.exec raises on SQLCODE 100 (no rows); that is fine here."""
    try:
        iris.sql.exec(sql, *args)
    except Exception as e:  # irisbuiltins.SQLError
        if getattr(e, "sqlcode", None) != 100:
            raise


def load(data_dir, verbose=True):
    """Empty the SC_Data tables we use and load the CSV files. Returns counts."""
    rows = csvload.load(data_dir)
    for t in reversed(ORDER):
        _exec_quiet("DELETE %%NOLOCK %%NOCHECK FROM SC_Data.%s" % t)
    counts = {}
    for t in ORDER:
        types = _types(t)
        data = rows.get(t, [])
        if not data:
            counts[t] = 0
            continue
        cols = [c for c in data[0].keys() if c in types]
        stmts = {}  # one prepared INSERT per set of non-empty columns
        n = 0
        for r in data:
            pairs = [(c, _conv(r.get(c), types[c])) for c in cols]
            pairs = [(c, v) for c, v in pairs if v is not None]  # NULL = leave out
            key = tuple(c for c, _ in pairs)
            if key not in stmts:
                stmts[key] = iris.sql.prepare(
                    "INSERT %%NOLOCK INTO SC_Data.%s (%s) VALUES (%s)"
                    % (t, ", ".join(key), ", ".join("?" * len(key))))
            stmts[key].execute(*[v for _, v in pairs])
            n += 1
        counts[t] = n
        if verbose:
            print("  %-20s %6d rows" % (t, n))
    return counts


def build_cubes(verbose=True):
    """Rebuild the SCO cubes that read the tables we just loaded."""
    for cube in ("SupplyShipmentCube", "ProductInventoryCube", "SalesOrderCube",
                 "SalesOrderLineCube", "SalesShipmentCube", "IssueCube"):
        sc = iris.cls("%DeepSee.Utils")._BuildCube(cube, 0, 0)
        if verbose:
            print("  cube %-22s %s" % (cube, "ok" if sc == 1 else iris.system.Status.GetErrorText(sc)))


def main(data_dir=None):
    data_dir = data_dir or os.environ.get("MC_DATA", "/opt/mondaycard/data/official")
    print("Monday Card: loading %s" % data_dir)
    load(data_dir)
    build_cubes()
