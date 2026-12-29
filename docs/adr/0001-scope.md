# ADR 0001: Scope of the first version

- Status: accepted
- Date: <YYYY-MM-DD>

## Context
We need a realistic regulated-domain project that one person can build in 45 lessons.

## Decision
Build a human-in-the-loop AE screening copilot on public English text.
The system proposes; a human decides.

## Alternatives considered
- Generic document chatbot: easy, but no measurable decision and weak domain value.
- Fully automated AE processing: unacceptable risk and not verifiable here.

## Consequences
- We must measure recall and reviewer workload together.
- We need an audit trail and a review UI.
- Results from public data do not prove performance on company data.
