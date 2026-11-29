# Existing backlog: supplier registration (built outside Sentinel)

Synthetic Purchasing material for the scenario "a project that already started". The team built it before using Sentinel.

## Epic E1: Registration entry

- S1. As the Purchasing analysts, I want to enter the supplier's tax details, so that the registration has a validated tax id.
  - Criterion: the tax id is checked against the register when the field is left.
- S2. As the Purchasing analysts, I want to attach the registration certificate, so that the registration is documented.
  - Criterion: a PDF or an image of up to 5 MB is accepted.
- S3. As the Purchasing analysts, I want to save a draft of the registration, so that what was entered is not lost.
  - Criterion: the draft does not get a case number.

## Epic E2: Approval

- S4. As the Head of Purchasing, I want to see the high-amount registrations in a queue, so that I can approve them without searching.
  - Criterion: the queue shows the oldest registrations first.
- S5. As the Head of Purchasing, I want to reject a registration with a reason, so that the analyst knows what to correct.
  - Criterion: the reason is required and has at least 20 characters.
- S6. As the internal auditor, I want to read the history of each registration, so that I can review who did each step.
  - Criterion: the history cannot be edited.
