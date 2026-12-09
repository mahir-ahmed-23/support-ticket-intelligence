# Security scope

Support Desk is a local portfolio application with documented fictional accounts. The launcher binds to `127.0.0.1`. It is not configured to hold real support records or to accept internet traffic.

The application enforces ownership/team permissions in its API, hashes passwords and session tokens, checks workflow transitions, uses parameterised SQL, and records related changes in transactions. These controls are tested; they do not establish production security certification.

Before an internet deployment, replace demo identities and authentication, configure HTTPS and trusted hosts, add abuse controls, manage secrets, define backup/retention policies, and perform an independent security review. This release makes no public-deployment claim.

Only load the bundled, trusted model. `joblib` files can execute code during loading; validation of a file name or model shape is not a sandbox. Verify a release against its included manifest and obtain it from a trusted source.

If you discover a vulnerability in a published copy, use the repository's private vulnerability-reporting channel if its owner has enabled one. Otherwise contact its owner privately. Do not put exploit details, tokens, personal data or real support records into public issues.
