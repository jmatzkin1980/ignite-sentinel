# SAD of the current supplier service (synthetic)

The current supplier service stores suppliers in a relational table and exposes no public API.

Backoffice connection used by the batch job: password={{SECRET}}

The batch job runs nightly and reports failures to the Purchasing mailbox.
