# Read-only Dashboard

`app.py` listens on loopback by default, authenticates with a separate PBKDF2 password and only serves sanitized snapshots. `collector.py` gathers local Hiddify user totals and host metrics; it must run under a restricted account. `update_aws_cache.py` is a **manual** AWS CLI read-only snapshot helper. Safari refreshes never call AWS APIs. The source project used Tailscale Serve for private HTTPS; no AWS 8443 public inbound rule is required.

Before reuse, inspect the current Hiddify version and database schema, configure variables from `config/dashboard.example.env`, initialize a new Dashboard password locally, and verify anonymous `/api/snapshot` returns 401. The production authorization check depends on a currently verified `auth.py` hash and a separate live probe. A new Hiddify installation or update requires a fresh, authorized security review; a copied hash alone is not proof.

The source `deploy/*.service` units assume `/opt/dormvpn` and an existing `dormvpn-dashboard` service user. Review paths and sandbox permissions before deploying. This repository omits the original installer because it embedded hashes of private production artifacts.
