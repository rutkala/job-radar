"""Draft a one-page brief per company from what the pipeline knows.

The facts and the structure come from code. The situation summary and the first message are
left as clearly marked drafts: a person (or Claude in a session) reviews them before any contact.
"""
from .stage import offer_for, read

TRIGGER_TEXT = {
    "ownership_change": "a recent ownership change (new owners usually want faster, standard reporting)",
    "legacy_tool": "a legacy reporting tool still in use",
    "excel_vba": "reporting built on Excel and VBA macros",
    "reporting_role_reposted": "a reporting role that keeps being re-advertised",
    "first_bi_hire": "a first BI hire, or reporting being built from scratch",
    "fabric_move": "signs of a move to Microsoft Fabric",
    "power_bi_in_use": "Power BI already in use",
}


def brief(company, evidence_texts=(), contacts=(), signals=()):
    """company: a universe row (dict). evidence_texts: list of (label, url, text).
    contacts: list of dicts {name, role, source}. Returns markdown."""
    joined = "\n".join(t for _, _, t in evidence_texts)
    step, found, ev = read(joined)
    kinds = sorted({*found, *(s.get("kind") for s in signals)} & set(TRIGGER_TEXT))
    lines = [
        f"# {company.get('name')}",
        "",
        f"{company.get('industry') or 'Industry unknown'} · {company.get('size')} employees · "
        f"{', '.join(x for x in (company.get('locality'), company.get('country')) if x)}"
        + (f" · {company.get('website')}" if company.get("website") else ""),
        "",
        "## Situation (draft, check before use)",
        "",
        f"Likely maturity step: **{step}**. "
        + ("Evidence points to " + "; ".join(TRIGGER_TEXT[k] for k in kinds) + "."
           if kinds else "No public evidence yet; step 1 is assumed for a company of this size."),
        "",
        "## Evidence",
        "",
    ]
    if evidence_texts:
        for label, url, _ in evidence_texts:
            lines.append(f"- [{label}]({url})" if url else f"- {label}")
        for k, snippet in ev.items():
            if k in TRIGGER_TEXT:
                lines.append(f"  - {k}: \"…{snippet}…\"")
    else:
        lines.append("- None collected yet.")
    lines += ["", "## First offer", "", f"- {offer_for(step)}", "",
              "## Who to contact", ""]
    if contacts:
        for c in contacts:
            lines.append(f"- {c.get('name')}, {c.get('role')} (source: {c.get('source')})")
    else:
        lines.append("- Not found yet. Typical buyer: CFO / Finance Director, Head of Controlling, IT Manager.")
    lines += ["", "## First message (draft)", "",
              "_To write once the evidence is checked. Lead with their specific situation, "
              "offer the entry service above, keep it under 90 words._", ""]
    return "\n".join(lines)
