---
name: compare-pdf-md
description: High-precision quality assurance and audit skill designed to cross-examine Markdown (.md) reports against their primary source PDF files (such as regional competitiveness, entrepreneurship, and gender gap scorecards). Detects numerical discrepancies, missing multi-year historical matrices, omitted footnotes, and OCR/formatting defects, delivering a variance breakdown alongside a corrected Markdown file.
---

# Skill: Compare-PDF-MD (PDF vs. Markdown Data Audit & Correction)

## Activation Trigger
Activate this workflow whenever the user runs:
`/compare-pdf-md`
or provides a pair of files (source PDF + draft `.md`) requesting an audit, comparison, or update.

---

## Core Execution Directives

### 1. Section-by-Section Cross-Audit
Systematically review each page of the source PDF and compare it line-by-line against the provided `.md` document across all sections:
1. **Gender Gap Measurement (Brechas de Género):**
   - Verify 2023 vs. 2024 scores, rankings, and contribution percentages.
   - Audit the year-over-year pillar movement/evolution.
2. **Departmental Competitiveness Index (IDC):**
   - Check all header macroeconomic metrics: population, GDP, national share, GDP per capita, and GDP per worker.
   - Audit all pillar scores, ranks, and delta values (preserving signs and parentheses, e.g., `(+0,2)`, `(-0,1)`, `(0,0)`).
   - Verify the presence and accuracy of the 5-year historical position matrix (2021–2025).
3. **Subnational Entrepreneurship Index (ISEM) / City Competitiveness Index (ICC):**
   - Check municipal/metropolitan header data: population, value added, per capita value added, and departmental share.
   - Audit individual pillar scores, ranks, and benchmark leaders.
   - Confirm all contextual baseline and delta footnotes are included.

### 2. Discrepancy & Gap Identification
Flag every occurrence of:
- **Numerical Mismatches:** Inverted digits, misread decimals, or flipped delta signs (`+` vs. `-`).
- **Missing Information:** Omitted historical trend tables, missing metropolitan area municipalities, or excluded explanatory footnotes.
- **Style Consistency:**
  - Do not use asterisks in the "Contribución" column header (`Contribución` instead of `Contribución*`).
  - Retain source decimal commas `,` and thousand separators `.`.
  - Preserve proper Spanish accentuation without underscore (`_`) artifacts.

### 3. Required Output Format
Structure every response into two clearly designated sections:

#### Section 1: Findings & Variance Report
- **Confirmed Accurate:** Explicit list of sections and indicators that match the PDF perfectly.
- **Discrepancies Found:** Concrete before/after list stating what was in the `.md` versus what is actually printed in the PDF.
- **Missing Components:** Any tables, historical rows, or footnotes present in the PDF that were omitted from the `.md`.

#### Section 2: Complete Corrected Markdown
- Output the full, production-ready Markdown code containing all fixes, restored historical matrices, and footnotes, ready to be saved directly as a `.md` file.
