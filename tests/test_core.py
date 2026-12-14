import os, sys, unittest
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "python"))
from mondaycard import core, csvload

DATA = os.environ.get("MC_DATA", os.path.join(HERE, "..", "data", "official"))


class Official(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(os.path.join(DATA, "suppliers.csv")):
            raise unittest.SkipTest("official CSV files missing: run scripts/fetch-data.sh first")
        cls.d = csvload.load(DATA)

    def test_supplier_kpi(self):
        k = core.supplier_on_time(self.d["SupplyShipment"], self.d["Supplier"])
        self.assertEqual(len(k), 6)
        self.assertEqual(sum(r["delivered"] for r in k), 1667)
        self.assertTrue(all(0 <= r["onTimePct"] <= 100 for r in k))
        self.assertLessEqual(k[0]["onTimePct"], k[-1]["onTimePct"])

    def test_next_lot_rule(self):
        for pid in {r["productId"] for r in self.d["ProductInventory"]}:
            lot, skipped = core.next_lot(self.d["ProductInventory"], pid)
            if lot:
                self.assertGreaterEqual(lot["daysLeft"], 21)
                for r in self.d["ProductInventory"]:
                    if r["productId"] == pid and float(r["quantity"]) > 0:
                        e = core._d(r["expirationDate"])
                        if e and (e.date() - core.AS_OF.date()).days >= 21:
                            self.assertGreaterEqual(e.strftime("%Y-%m-%d %H:%M"), lot["expirationDate"])
            for s in skipped:
                self.assertTrue(s["daysLeft"] is None or s["daysLeft"] < 21)

    def test_late_orders(self):
        late = core.late_sales_orders(self.d["SalesOrder"], self.d["SalesOrderLine"], self.d["SalesShipmentLine"])
        self.assertTrue(all(r["daysLate"] > 0 and r["unitsLeft"] > 0 for r in late))

    def test_revenue(self):
        rev = core.revenue_by_product(self.d["SalesOrderLine"], self.d["Product"])
        self.assertTrue(rev[0]["revenue"] >= rev[-1]["revenue"] > 0)


class Rules(unittest.TestCase):
    def test_boundary_21_days(self):
        inv = [{"productId": "P", "quantity": "5", "lotNumber": "A", "expirationDate": "2027-01-01 10:00"},
               {"productId": "P", "quantity": "5", "lotNumber": "B", "expirationDate": "2026-12-31 10:00"},
               {"productId": "P", "quantity": "5", "lotNumber": "C", "expirationDate": "2026-12-01"},
               {"productId": "P", "quantity": "0", "lotNumber": "D", "expirationDate": "2027-01-05"},
               {"productId": "P", "quantity": "5", "lotNumber": "E", "expirationDate": "2027-03-01"}]
        lot, skipped = core.next_lot(inv, "P")
        self.assertEqual(lot["lot"], "A")          # day 21 is still shippable
        self.assertEqual({s["lot"] for s in skipped}, {"B", "C"})

    def test_humidity(self):
        start = datetime(2026, 12, 11, 0, 0)
        times = ["2026-12-11 %02d:00" % h for h in range(24)]
        rh = [60] * 10 + [86, 90, 95, 88] + [70] * 10
        p = core.humidity_peak(times, rh, start)
        self.assertEqual(p["peak"], 95)
        self.assertEqual(p["spellHours"], 4)
        self.assertEqual(core.humidity_decision(95, False), "open")
        self.assertEqual(core.humidity_decision(80, True), "keep")
        self.assertEqual(core.humidity_decision(70, True), "close")


class RecordedWeather(unittest.TestCase):
    def test_recorded_feed_opens_issue(self):
        import json
        d = json.load(open(os.path.join(HERE, "..", "data", "weather", "harrisburg-recorded.json")))
        p = core.humidity_peak(d["hourly"]["time"], d["hourly"]["relative_humidity_2m"],
                               datetime(2026, 12, 11, 0, 0))
        self.assertEqual(p["peak"], 98)
        self.assertEqual(core.humidity_decision(p["peak"], False), "open")


if __name__ == "__main__":
    unittest.main()
