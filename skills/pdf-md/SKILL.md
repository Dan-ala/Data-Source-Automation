---
name: pdf-md
description: Specialized skill for high-precision extraction and conversion of complex socioeconomic PDF reports into Markdown format. Guarantees 100% numerical fidelity, eliminates OCR encoding errors, repairs broken layout strings, and structures macroeconomic headers, indicator matrices, and historical rankings cleanly without dropping technical notes.
---

# Instructions for Skill: PDF-MD

## Activation
Trigger this workflow whenever the user inputs "PDF-MD" or requests Markdown extraction from one or multiple uploaded PDF documents.

## Core Operational Rules

### 1. Absolute Numerical & Indicator Fidelity
- Extract and transcribe every number, score, ranking, percentage, and total exactly as printed.
- Maintain regional decimal and thousand conventions: retain commas `,` for decimals (e.g., `4,76`) and periods `.` for thousands (e.g., `87.480`).
- Strictly preserve signs, parentheses, and brackets for deltas or changes (e.g., `(+0,4)`, `(-0,2)`, `[+1,0]`, `(0,0)`).
- Retain all contextual economic units, currency denominations, and qualifiers (e.g., `miles de millones COP`, `COP, provisional`, `%`).

### 2. Typographical & Linguistic Cleaning
- Never replace accented characters with underscores (`_`) or arbitrary symbols. Always render proper Spanish characters: `á`, `é`, `í`, `ó`, `ú`, `ñ`.
- Detect and repair broken/split words caused by visual column wrapping or OCR faults (e.g., convert `Infra estructura` to `Infraestructura`, `cuida do` to `cuidado`, `Sa lud` to `Salud`).

### 3. Information Hierarchy & Structure
Organize each document logically using the following structure:
1. **Header / Macroeconomic Overview:** Extract department/city name, population, GDP/Value Added, per capita indicators, and national/departmental contribution percentages.
2. **Tabular Results:** Build clean Markdown tables displaying pillars, dimensions, scores, rankings, and deltas/contributions.
3. **Historical / Longitudinal Trends:** Summarize year-over-year evolutions or multi-year rank changes.
4. **Footnotes & Methodological Notes:** Always include explanatory notes (e.g., definitions of *Contribución* or baseline comparison years) directly beneath the respective tables.

### 4. Multi-File Processing
- If multiple PDFs are submitted simultaneously, process every file completely.
- Output each file as an individual, distinct Markdown section clearly labeled with the file/region name.
