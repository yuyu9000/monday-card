"""Load the official contest CSV files into rows keyed by SCO attribute names
(used by the tests and by the loader). mapping.json describes the columns."""
import csv, json, os


def load(data_dir):
    m = json.load(open(os.path.join(data_dir, "mapping.json")))["tables"]
    cache, out = {}, {}

    def rows(f):
        if f not in cache:
            with open(os.path.join(data_dir, f), newline="", encoding="utf-8") as fh:
                cache[f] = list(csv.DictReader(fh))
        return cache[f]

    for table, spec in m.items():
        res = []
        for r in rows(spec["file"]):
            o = {}
            for attr, src in spec["map"].items():
                if isinstance(src, str):
                    o[attr] = r.get(src)
                elif "split" in src:
                    parts = (r.get(src["col"]) or "").split(src["split"])
                    o[attr] = parts[src["i"]].strip() if len(parts) > src["i"] else None
                elif "const" in src:
                    o[attr] = src["const"]
                elif "lookup" in src:
                    lk = src["lookup"]
                    idx = {x[lk["key"]]: x[lk["val"]] for x in rows(lk["file"])}
                    o[attr] = idx.get(r.get(lk["by"]))
            res.append(o)
        out[table] = res
    return out
