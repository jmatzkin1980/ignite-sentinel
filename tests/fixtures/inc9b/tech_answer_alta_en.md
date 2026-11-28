# Answer to CTX-001

The supplier registration service exposes `POST /suppliers` and `GET /suppliers/{taxId}`. The tax id check calls the tax authority lookup before saving. Approvals are stored in the `approval_queue` table, one row per registration above the threshold.
