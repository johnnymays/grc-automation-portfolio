# NIST 800-53 Control Coverage Mapper

Automates the control crosswalk and gap analysis that normally lives in
spreadsheets: given a scoped NIST 800-53 baseline and an organization's control
inventory, it maps coverage, classifies every gap, risk-ranks the results, and
produces a family-by-family coverage report.

## How it works

```
data/nist_800_53_baseline.csv     data/org_controls.csv
 (target baseline + priorities)    (org controls -> 800-53 mappings,
              \                     status, evidence metadata)
               \                  /
                coverage_mapper.py
                       |
        +--------------+---------------+
        |                              |
  output/gap_report.csv       output/coverage_report.html
  (risk-ranked workpaper)     (coverage by family + gap register)
```

Every baseline control receives a verdict (worst condition wins):

| Verdict | Meaning |
|---|---|
| UNMAPPED | No org control claims this baseline control |
| NOT_OPERATING | Mapped only to planned (not yet operating) controls |
| PARTIAL | Mapped only to partially implemented controls |
| EVIDENCE_GAP | Implemented, but evidence missing or older than 180 days |
| COVERED | Implemented with current evidence |

Risk score = baseline priority weight × gap severity weight, so remediation
effort goes to high-priority unmapped controls first — the same judgment an
assessor applies manually, encoded once and re-run in seconds.

## Run it

```
python coverage_mapper.py
```

Python 3.8+, standard library only. Open `output/coverage_report.html` in a
browser. Swap in your own CSVs (same headers) to assess a real environment;
the sample data ships with seeded gaps so the report has something to show.

## Design notes

- The baseline CSV is a representative 30-control subset across 10 families —
  swap in a full Rev 5 catalog export (or an 800-171 / CMMC / ISO 27001 Annex A
  baseline; the engine is framework-agnostic) without code changes.
- Evidence hygiene is assessed only on Implemented claims: a control can be
  "implemented" and still fail its audit because the evidence trail lapsed —
  the EVIDENCE_GAP verdict surfaces exactly that before an auditor does.
- Companion project: [continuous-access-monitoring]
  (https://github.com/johnnymays/continuous-access-monitoring) — the same
  philosophy applied to operating-effectiveness testing rather than design
  coverage.
