---
name: api-token-registry-sheet
description: "Project 34 API-Token Registry Google Sheet, where MMH credentials are logged. Column G is plaintext secrets, never read it into chat."
metadata:
  type: reference
---

"Project 34 - API-Token Registry": https://docs.google.com/spreadsheets/d/1PkL-pCDzwRB8kh70E9tzpM4YGmfY-R7jnYlJcCBZB5s/edit (MMH shared drive).
One tab `Registry`, columns A to J: ID (`K-NN`), System / Platform, Credential Name, Type, Used by / Purpose, Owner, Secret value, Created, Expires, Status (strict dropdown Active / Review / Retired). 18 rows (`K-01` to `K-18`) on 2026-09-22.

It is the target sheet for the planned "API Token Submit" form in the IT HelpDesk Slack bot ([[slack-helpdesk-token-submit]]).

**How to apply:** read it with column G excluded (batch-get `A:F` and `H:J`) so secrets never enter the transcript. On 2026-09-22 it was shared "anyone at mymagichealer.com with the link can view", so check sharing before linking it anywhere in Slack.
