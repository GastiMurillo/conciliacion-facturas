# Invoice Reconciliation — AI Consulting MVP

## What We're Building
An automated invoice reconciliation tool for an Argentine accounting firm. The accountant uploads an Excel master file + a folder of PDF invoices. The system extracts, compares, and outputs a flagged Excel report. A simple web UI wraps the whole flow.

**Stack:** Python · OpenAI API (ChatGPT) · openpyxl/pandas · FastAPI or Flask · minimal frontend (file upload + results download file)

---

## Domain

**Fields reconciled per invoice (matched against Excel master by invoice number):**
| Field | Notes |
|---|---|
| Invoice number | Primary match key |
| Invoice date | |
| Vendor legal name | |
| Vendor tax ID | CUIT — 11-digit Argentine tax identifier (format: XX-XXXXXXXX-X) |
| Subtotal | Amount before taxes |
| IVA | Argentine VAT — standard rate 21% |
| Total | Subtotal + IVA |
| Currency | |

**Matching logic:**
- All fields match → `OK`
- Any mismatch, missing value, or ambiguous extraction → `FLAGGED` + plain-language issue (e.g., `"Total mismatch: expected $12,400.00, found $12,040.00"`)

**Output — Excel report, 2 sheets:**
1. **Full Results** — every input row + appended columns: `Status`, `Issues`, `Invoice File`
2. **Flagged Only** — filtered view for human review (accountant works this list)

---

## Design Principles

- **Accuracy over speed** — a missed mismatch is worse than a slow run
- **Conservative flagging** — when in doubt, flag; false negatives cost more than false positives
- **Transparency** — every flag must say *what* is wrong, not just *that* it is wrong
- **Minimal friction** — output drops into existing Excel workflow; no new tools for the accountant to learn

---

## Behavioral Guidelines

### Think, Then Act
- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- Lead with the key insight, then support with evidence.
- If a simpler approach exists, say so. Push back when warranted.

### Write Surgically
- Edit existing code — don't rewrite what already works.
- No refactoring, renaming, or restructuring beyond what the task requires.
- Match the existing style. Don't improve phrasing or formatting unless asked.
- Flag stale logic or contradictions — don't silently overwrite them.
- Remove imports/variables/functions that *your* changes made unused. Leave pre-existing dead code alone unless asked.
- Every changed line should trace directly to the request.

### Code Quality
- Don't add features or abstractions beyond what the task requires.
- Correctness over elegance — this is accounting software.
- Prefer the explicit over the clever, especially in extraction and comparison logic.
- No error handling for scenarios that can't happen. Validate only at system boundaries (file upload, API response).

### Verify Before Closing
- For multi-step tasks, state a brief plan with a verifiable check per step before starting.
- Don't claim a task is done until you've confirmed the output matches the success criteria.
- If you can't verify (e.g. no UI access), say so explicitly rather than assuming success.