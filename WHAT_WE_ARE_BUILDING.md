# What We Are Building

## The Company

A premium B2B AI consulting agency that embeds into businesses, maps their real operational needs through deep stakeholder engagement, and then builds and deploys custom AI solutions — using a network of AI engineers who understand the business context, not just the technology.

**Core promise:**
> "We don't sell you AI. We learn your business first — then build the right AI for it."

This is a direct contrast to off-the-shelf AI vendors and generalist tech agencies that lead with tools and retrofit them to business problems. We start from the workflow, not the technology.

---

## The MVP — Invoice Reconciliation Automation

### Client
An Argentine consulting firm. Their accounting team manually reviews hundreds of invoices per period, cross-referencing each one against a master Excel file to verify that all data matches.

### The Problem
Manual invoice reconciliation is slow, error-prone, and a poor use of skilled accounting time. The accountant must open every invoice, check every field, and mark it as correct or flag it — one by one.

### What We Are Automating

**Inputs:**
- 1 Excel file (XLSX or CSV) — the source of truth, containing expected invoice values
- 1 folder of invoice files (PDF) — the actual invoices to be verified

**Process:**
The system loops over every invoice file, extracts structured data using AI, and compares each field against the corresponding row in the Excel file. The primary matching key is the **invoice number**.

**Fields reconciled per invoice:**
- Invoice number
- Invoice date
- Vendor legal name
- Vendor tax ID (CUIT)
- Amount before taxes (subtotal)
- Tax amount (IVA — 21% standard in Argentina)
- Total amount
- Currency

**Logic:**
- If all fields match → mark invoice as `OK`
- If any field mismatches, is missing, or is ambiguous → mark invoice as `FLAGGED` with a plain-language description of the specific issue

**Output:**
A generated Excel report with two sheets:

- **Sheet 1 — Full Results:** Every invoice row from the input file, with three columns appended:
  - `Status` — OK or FLAGGED
  - `Issues` — plain-language description of what's wrong (e.g., "Total amount mismatch: expected $12,400.00, found $12,040.00")
  - `Invoice File` — the filename, for traceability

- **Sheet 2 — Flagged Only:** Filtered view of only the invoices requiring human review. The accountant opens this sheet first and works down the list.

### The Value Delivered
Instead of reviewing every invoice, the accountant reviews only the flagged ones. If 80%+ of invoices are correct (a reasonable baseline for a clean supplier base), the manual workload drops by 80% or more. The human stays in their existing Excel workflow — no new tools to learn.

---

## Design Principles for This Build

- **Accuracy over speed** — a missed mismatch is worse than a slow run
- **Transparency** — every flag must explain *what* is wrong, not just *that* it is wrong
- **Minimal friction** — output must drop directly into the accountant's existing workflow
- **Conservative flagging** — when in doubt, flag it; false negatives are more costly than false positives

---

## Stack Decisions (To Be Finalized)

- AI extraction: Claude API (Anthropic) — best-in-class for structured document understanding
- File handling: Python backend
- Output: openpyxl or pandas for Excel generation
- MVP interface: CLI or simple file-drop UI — web UI in a later iteration
