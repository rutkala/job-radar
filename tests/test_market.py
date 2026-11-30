"""Offline checks for the market pipeline."""
import csv
import gzip
import os
import sys
import tempfile

sys.path.insert(0, ".")
from market import universe, stage, brief


def test_universe():
    d = tempfile.mkdtemp()
    src = os.path.join(d, "pdl.csv")
    with open(src, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "website", "founded", "size", "locality", "region", "country",
                    "industry", "linkedin_url"])
        w.writerow(["1", "TT Plast", "ttplast.pl", "1990", "201-500", "targowisko", "malopolskie",
                    "poland", "plastics", "linkedin.com/company/tt-plast"])
        w.writerow(["2", "Tiny Co", "tiny.io", "", "11-50", "", "", "poland", "plastics", ""])
        w.writerow(["3", "Big SaaS", "bigsaas.com", "", "501-1000", "", "", "united states",
                    "computer software", ""])
        w.writerow(["4", "Far Away", "far.jp", "", "51-200", "", "", "japan", "machinery", ""])
    sig = os.path.join(d, "signals.jsonl")
    with open(sig, "w", encoding="utf-8") as f:
        f.write('{"website":"ttplast.pl","kind":"excel_vba","evidence":"VBA and Power Query reports"}\n')
    total, kept = universe.build(src, os.path.join(d, "out"), sig)
    assert (total, kept) == (4, 3), (total, kept)
    rows = universe.top(os.path.join(d, "out", "universe.csv.gz"), n=10, min_score=0)
    names = [r["name"] for r in rows]
    assert names[0] == "TT Plast" and int(rows[0]["score"]) > 60, rows[0]
    assert "excel_vba" in rows[0]["reasons"]
    far = next(r for r in rows if r["name"] == "Far Away")
    assert far["score"] == "0"                     # outside reachable countries
    assert int(next(r for r in rows if r["name"] == "Big SaaS")["score"]) < int(rows[0]["score"])


def test_stage():
    assert stage.read("Excel VBA macros for monthly reports")[0] == 0
    assert stage.read("Migration from QlikView, reports in Excel")[0] == 0
    assert stage.read("Power BI Desktop reports on Excel files in SharePoint")[0] == 1
    assert stage.read("Power BI service, gateway, row-level security, dataflows")[0] == 2
    assert stage.read("move to Microsoft Fabric lakehouse")[0] == 3
    assert stage.read("")[0] == 1
    s, sig, ev = stage.read("Power BI with gateway and RLS, but most reports still in VBA")
    assert s == 1 and "excel_vba" in sig and "excel_vba" in ev


def test_brief():
    md = brief.brief({"name": "TT Plast", "industry": "plastics", "size": "201-500",
                      "locality": "targowisko", "country": "poland", "website": "ttplast.pl"},
                     [("Reporting specialist ad", "https://example.com/ad",
                       "reports automated with VBA and Power Query, BI nice to have")],
                     [{"name": "Jan Kowalski", "role": "Board member", "source": "KRS"}])
    assert "# TT Plast" in md and "Likely maturity step" in md and "Jan Kowalski" in md
    assert "Power BI audit" in md or "Roadmap workshop" in md


if __name__ == "__main__":
    test_universe(); test_stage(); test_brief()
    print("market checks passed")
