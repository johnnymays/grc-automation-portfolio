"""
coverage_mapper.py — NIST 800-53 Control Coverage Mapper.

Ingests two CSVs:
  data/nist_800_53_baseline.csv  — the target baseline (control IDs, families,
                                   priorities) an org has scoped itself against
  data/org_controls.csv          — the org's control inventory, each mapped to
                                   one or more 800-53 controls, with
                                   implementation status and evidence metadata

Produces:
  output/gap_report.csv       — every baseline control with its coverage
                                verdict and risk-ranked gap classification
  output/coverage_report.html — coverage summary by control family, gap list,
                                and evidence-hygiene issues

Gap classifications (worst wins), used to prioritize remediation:
  UNMAPPED        — no org control claims this baseline control      (highest risk)
  NOT_OPERATING   — mapped only to Planned org controls
  PARTIAL         — mapped, but only to Partial implementations
  EVIDENCE_GAP    — implemented, but evidence missing or stale (>180 days)
  COVERED         — implemented with current evidence

Risk score = baseline priority weight x gap severity weight. This turns days of
spreadsheet crosswalk work into a one-second, re-runnable report.

Run:  python coverage_mapper.py
Python 3.8+, standard library only.
"""

import csv
import os
from datetime import date

TODAY = date(2026, 7, 17)
STALE_DAYS = 180
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)

PRIORITY_W = {"High": 3, "Medium": 2, "Low": 1}
GAP_W = {"UNMAPPED": 5, "NOT_OPERATING": 4, "PARTIAL": 3, "EVIDENCE_GAP": 2, "COVERED": 0}

def load(fname):
    with open(os.path.join(BASE, "data", fname), newline="") as f:
        return list(csv.DictReader(f))

def days_since(iso):
    if not iso:
        return None
    y, m, d = map(int, iso.split("-"))
    return (TODAY - date(y, m, d)).days

baseline = load("nist_800_53_baseline.csv")
org = load("org_controls.csv")

# Invert the org inventory: baseline control ID -> list of org controls claiming it
claims = {}
for oc in org:
    for cid in [c.strip() for c in oc["mapped_800_53"].split(";") if c.strip()]:
        claims.setdefault(cid, []).append(oc)

rows = []
for ctrl in baseline:
    cid = ctrl["control_id"]
    mapped = claims.get(cid, [])
    statuses = {oc["implementation_status"] for oc in mapped}

    if not mapped:
        verdict, note = "UNMAPPED", "No org control mapped to this baseline control"
    elif statuses <= {"Planned"}:
        verdict = "NOT_OPERATING"
        note = "Mapped only to planned (not yet operating) org controls"
    elif "Implemented" not in statuses:
        verdict = "PARTIAL"
        note = "Mapped only to partially implemented org controls"
    else:
        # Implemented — check evidence hygiene on the implemented claim(s)
        impl = [oc for oc in mapped if oc["implementation_status"] == "Implemented"]
        issues = []
        for oc in impl:
            if not oc["evidence_ref"].strip():
                issues.append(f"{oc['org_control_id']}: no evidence reference")
            else:
                age = days_since(oc["evidence_date"])
                if age is None or age > STALE_DAYS:
                    issues.append(f"{oc['org_control_id']}: evidence "
                                  f"{'missing date' if age is None else f'{age} days old'}")
        if issues:
            verdict, note = "EVIDENCE_GAP", "; ".join(issues)
        else:
            verdict, note = "COVERED", "Implemented with current evidence"

    rows.append({
        "control_id": cid,
        "family": ctrl["family"],
        "title": ctrl["title"],
        "priority": ctrl["priority"],
        "verdict": verdict,
        "risk_score": PRIORITY_W[ctrl["priority"]] * GAP_W[verdict],
        "mapped_org_controls": ";".join(oc["org_control_id"] for oc in mapped) or "-",
        "detail": note,
    })

rows.sort(key=lambda r: -r["risk_score"])

with open(os.path.join(OUT, "gap_report.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)

# ---------------------------------------------------------------- HTML report
fams = {}
for r in rows:
    fams.setdefault(r["family"], []).append(r)

def pct(fam_rows):
    covered = sum(1 for r in fam_rows if r["verdict"] == "COVERED")
    return round(100 * covered / len(fam_rows))

verdict_color = {"UNMAPPED": "#c0392b", "NOT_OPERATING": "#d35400", "PARTIAL": "#e67e22",
                 "EVIDENCE_GAP": "#f39c12", "COVERED": "#27ae60"}

fam_html = ""
for fam in sorted(fams):
    p = pct(fams[fam])
    bar_color = "#27ae60" if p >= 80 else "#e67e22" if p >= 50 else "#c0392b"
    fam_html += (f"<div class='famrow'><div class='famname'>{fam} "
                 f"({len(fams[fam])} controls)</div>"
                 f"<div class='bar'><div class='fill' style='width:{p}%;"
                 f"background:{bar_color}'></div></div>"
                 f"<div class='pct'>{p}%</div></div>\n")

gap_rows = "".join(
    f"<tr><td><span class='pill' style='background:{verdict_color[r['verdict']]}'>"
    f"{r['verdict']}</span></td><td>{r['control_id']}</td><td>{r['title']}</td>"
    f"<td>{r['priority']}</td><td>{r['risk_score']}</td>"
    f"<td>{r['mapped_org_controls']}</td><td>{r['detail']}</td></tr>"
    for r in rows if r["verdict"] != "COVERED")

covered_n = sum(1 for r in rows if r["verdict"] == "COVERED")
html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>NIST 800-53 Coverage Report</title>
<style>
 body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 24px; color: #2c3e50; }}
 h1 {{ margin-bottom: 0; }} .sub {{ color: #7f8c8d; margin-top: 4px; }}
 .famrow {{ display: flex; align-items: center; gap: 12px; margin: 7px 0; }}
 .famname {{ width: 340px; font-size: 14px; }}
 .bar {{ flex: 1; height: 14px; background: #eee; border-radius: 7px; overflow: hidden; }}
 .fill {{ height: 100%; }} .pct {{ width: 44px; font-size: 13px; text-align: right; }}
 table {{ border-collapse: collapse; width: 100%; font-size: 13px; margin-top: 18px; }}
 th, td {{ border-bottom: 1px solid #eee; padding: 7px 9px; text-align: left; vertical-align: top; }}
 th {{ background: #f7f8fa; }}
 .pill {{ color: #fff; border-radius: 10px; padding: 2px 8px; font-size: 11px; white-space: nowrap; }}
 h2 {{ margin-top: 30px; }}
</style></head><body>
<h1>NIST 800-53 Control Coverage Report</h1>
<p class="sub">Run date {TODAY.isoformat()} &middot; {len(rows)} baseline controls assessed &middot;
{covered_n} fully covered &middot; {len(rows) - covered_n} requiring attention</p>
<h2>Coverage by control family</h2>
{fam_html}
<h2>Gap register (risk-ranked)</h2>
<table><thead><tr><th>Verdict</th><th>Control</th><th>Title</th><th>Priority</th>
<th>Risk</th><th>Mapped org controls</th><th>Detail</th></tr></thead>
<tbody>{gap_rows}</tbody></table>
</body></html>"""

with open(os.path.join(OUT, "coverage_report.html"), "w") as f:
    f.write(html)

n_gaps = len(rows) - covered_n
print(f"Assessed {len(rows)} baseline controls across {len(fams)} families.")
print(f"{covered_n} covered; {n_gaps} gaps written to output/gap_report.csv")
print("Report -> output/coverage_report.html")
