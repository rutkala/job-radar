"""Market universe: every company of 51-1000 employees from an open company dataset, scored.

Input: the People Data Labs free company dataset (CC BY 4.0), as CSV, optionally .gz/.zip.
Its columns (per PDL docs): id, name, website, founded, size, locality, region, country,
industry, linkedin_url. Column names are matched loosely, so a later release still loads.

Output (written to the data folder you pass, never to this public repo):
    universe.csv.gz   one row per company in the size range, with score and score reasons

Run:  python -m market.universe <dataset.csv[.gz|.zip]> <out_dir> [--signals signals.jsonl]
"""
import argparse
import csv
import gzip
import io
import json
import os
import sys
import zipfile

SIZES = {"51-200": 1.0, "201-500": 1.0, "501-1000": 0.8}

# How much a company's reporting depends on many systems and manual work (0..1).
INDUSTRY = {
    1.0: ["manufactur", "machinery", "automotive", "food production", "food & beverages", "chemical",
          "plastics", "packaging", "building materials", "electrical", "industrial automation",
          "wholesale", "distribution", "logistics", "transportation", "warehous", "retail",
          "consumer goods", "apparel", "furniture", "medical device", "pharmaceutical"],
    0.8: ["construction", "real estate", "hospital", "health care", "facilities", "utilities",
          "renewable", "oil & energy", "mining", "agricultur", "hospitality", "leisure",
          "insurance", "financial services", "accounting", "staffing", "human resources",
          "e-learning", "education management", "telecommunications"],
    0.5: ["marketing", "media", "legal", "nonprofit", "government", "research", "higher education"],
    0.3: ["computer software", "information technology", "internet", "it services"],
}

# Countries reachable in English or Polish and in a nearby time zone; 0 = left out of the score.
COUNTRY = {
    1.0: ["poland", "united kingdom", "ireland", "germany", "netherlands", "belgium", "luxembourg",
          "denmark", "sweden", "norway", "finland", "austria", "switzerland", "czechia",
          "czech republic", "slovakia", "estonia", "latvia", "lithuania"],
    0.8: ["france", "spain", "portugal", "italy", "hungary", "romania", "slovenia", "croatia",
          "bulgaria", "greece", "malta", "cyprus", "iceland"],
    0.5: ["united states", "canada", "united arab emirates", "israel", "south africa",
          "australia", "new zealand", "singapore"],
}

SIGNAL_POINTS = {  # boosts from evidence; see market/signals.py
    "ownership_change": 30, "legacy_tool": 25, "excel_vba": 20, "reporting_role_reposted": 20,
    "first_bi_hire": 15, "fabric_move": 10, "power_bi_in_use": 5,
}


def _lookup(table, text):
    t = (text or "").lower()
    for weight in sorted(table, reverse=True):
        if any(k in t for k in table[weight]):
            return weight
    return 0.0


def score(row, signals=()):
    """Return (score 0-100+, reasons). Base = size x industry x country; signals add points."""
    size = SIZES.get((row.get("size") or "").strip(), 0.0)
    ind = _lookup(INDUSTRY, row.get("industry")) or 0.4      # unknown industry: still uses data
    cty = _lookup(COUNTRY, row.get("country"))
    base = round(60 * size * ind * cty) if size and cty else 0
    reasons = [f"size {row.get('size')}", f"industry {row.get('industry') or '?'} ({ind})",
               f"country {row.get('country') or '?'} ({cty})"]
    boost = 0
    for s in signals:
        pts = SIGNAL_POINTS.get(s.get("kind"), 0)
        boost += pts
        reasons.append(f"+{pts} {s.get('kind')}: {s.get('evidence', '')[:80]}")
    return base + min(boost, 60), reasons


def _open_rows(path):
    """Yield dict rows from a CSV, CSV.gz or a zip holding CSV files."""
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.lower().endswith((".csv", ".txt")):
                    with z.open(name) as f:
                        yield from _rows(io.TextIOWrapper(f, encoding="utf-8", errors="replace"))
        return
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
        yield from _rows(f)


def _rows(f):
    csv.field_size_limit(10_000_000)
    sample = f.readline()
    delim = "|" if sample.count("|") > sample.count(",") else ","
    header = [h.strip().lower() for h in next(csv.reader([sample], delimiter=delim))]
    for vals in csv.reader(f, delimiter=delim):
        yield dict(zip(header, vals))


def load_signals(path):
    out = {}
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                s = json.loads(line)
                out.setdefault(key_of(s), []).append(s)
    return out


def key_of(r):
    """Join key: website domain if known, else lowercase name + country."""
    web = (r.get("website") or r.get("domain") or "").lower()
    web = web.replace("https://", "").replace("http://", "").removeprefix("www.").split("/")[0]
    return web or f"{(r.get('name') or '').lower().strip()}|{(r.get('country') or '').lower()}"


FIELDS = ["score", "name", "country", "region", "locality", "size", "industry", "website",
          "linkedin_url", "founded", "id", "reasons"]


def build(src, out_dir, signals_path=None):
    sig = load_signals(signals_path)
    os.makedirs(out_dir, exist_ok=True)
    kept = total = 0
    counts = {}
    path = os.path.join(out_dir, "universe.csv.gz")
    with gzip.open(path, "wt", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=FIELDS)
        w.writeheader()
        for row in _open_rows(src):
            total += 1
            if (row.get("size") or "").strip() not in SIZES:
                continue
            s, reasons = score(row, sig.get(key_of(row), ()))
            kept += 1
            c = (row.get("country") or "?").lower()
            counts[c] = counts.get(c, 0) + 1
            w.writerow({**{k: row.get(k, "") for k in FIELDS}, "score": s, "reasons": "; ".join(reasons)})
    with open(os.path.join(out_dir, "universe_counts.json"), "w", encoding="utf-8") as f:
        json.dump({"read": total, "kept": kept,
                   "by_country": dict(sorted(counts.items(), key=lambda x: -x[1]))}, f, indent=1)
    return total, kept


def top(universe_path, n=200, min_score=1):
    """The n best-scored companies (for the weekly enrichment batch)."""
    with gzip.open(universe_path, "rt", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if int(r["score"]) >= min_score]
    rows.sort(key=lambda r: -int(r["score"]))
    return rows[:n]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out_dir")
    ap.add_argument("--signals")
    a = ap.parse_args()
    t, k = build(a.src, a.out_dir, a.signals)
    print(f"read {t} companies, kept {k} with 51-1000 employees", file=sys.stderr)
