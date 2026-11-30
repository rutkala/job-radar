"""Read a company's Power BI maturity step and its signals from public text (job ads, website).

Steps (see the service catalogue):
    0 before Power BI (Excel/VBA or a legacy BI tool)   -> migration, first reports, roadmap
    1 early Power BI (Desktop, files on SharePoint)      -> audit, roadmap
    2 growing (gateways, RLS, many reports, slow)        -> performance, standards, training
    3 moving to Fabric                                   -> Fabric roadmap and move
"""
import re

R = lambda p: re.compile(p, re.I)

LEGACY = R(r"\b(qlikview|qlik sense|crystal reports|business ?objects|web intelligence|webi|ssrs|"
           r"reporting services|cognos|microstrategy|hyperion)\b")
EXCEL_VBA = R(r"\bvba\b|\bmakr\w*|\bmacros?\b|visual basic")
STEP1 = R(r"power ?bi desktop|sharepoint|excel files?|plik\w* excel|power query")
STEP2 = R(r"\bgateway\b|row[- ]level security|\brls\b|dataflows?|semantic models?|deployment pipelines?|"
          r"power bi service|premium per user|\bppu\b")
STEP3 = R(r"\bfabric\b|lakehouse|onelake|f-?sku|data warehouse in fabric")
POWER_BI = R(r"power ?bi")
FIRST_HIRE = R(r"first (data|bi|analytics) (hire|analyst|person)|build (our|the) reporting from scratch|"
               r"pierwsz\w+ analityk|od podstaw|from scratch")

OFFER = {0: "Roadmap workshop, then migration and first reports",
         1: "Power BI audit, then roadmap for the next phases",
         2: "Power BI audit focused on performance and clean-up, then standards and training",
         3: "Fabric roadmap and move"}


def read(text):
    """Return (step, signals, evidence). Highest step with evidence wins; no evidence -> step 1 assumed."""
    t = text or ""
    sig, ev = [], {}

    def hit(name, rx):
        m = rx.search(t)
        if m:
            sig.append(name)
            ev[name] = t[max(0, m.start() - 60): m.end() + 60].replace("\n", " ").strip()
        return bool(m)

    legacy = hit("legacy_tool", LEGACY)
    vba = hit("excel_vba", EXCEL_VBA)
    pbi = hit("power_bi_in_use", POWER_BI)
    s1 = hit("step1_files", STEP1)
    s2 = hit("step2_growing", STEP2)
    s3 = hit("fabric_move", STEP3)
    hit("first_bi_hire", FIRST_HIRE)
    if s3:
        step = 3
    elif s2 and pbi:
        step = 2
    elif pbi or s1:
        step = 1
    elif legacy or vba:
        step = 0
    else:
        step = 1          # a company of this size most likely has early Power BI or Excel
    if (legacy or vba) and step > 1:
        step = 1          # legacy still in use alongside: treat as early
    return step, sig, ev


def offer_for(step):
    return OFFER.get(step, OFFER[1])
