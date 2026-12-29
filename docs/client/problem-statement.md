# Problem statement: PharmaSignal

## User
Drug safety specialist who screens text for potential adverse events (AEs).

## Problem
Manual screening is slow and repetitive, and a missed AE can delay a safety signal.

## Proposed solution
A copilot that flags potential AEs, extracts drug and reaction, shows cited
  evidence, and routes uncertain cases to a human reviewer.

## Cost of errors
- False negative: a safety signal is missed. Severe.
- False positive: reviewer time is wasted. Moderate.

## KPIs (initial hypotheses, to be revised after the baseline)
| KPI | Definition | Target | Measured on |
|---|---|---|---|
| AE recall | share of true AE texts that are flagged or sent to review | >= 0.95 | frozen test set |
| Citation precision | share of citations that actually support the claim | >= 0.95 | golden set, human labelled |
| Triage time | median time to decide one case, vs manual | -50% | 30 cases, timed |

## Guardrail
- Share of cases sent to human review <= 30%.

## Non-goals
- No medical advice and no causality assessment.
- No automatic submission to any authority.
- No real patient data.
- Not a validated GxP system.

## Open questions
- Which text types come first: abstracts, case narratives, or scanned reports?
- What review capacity does the user have per day?

