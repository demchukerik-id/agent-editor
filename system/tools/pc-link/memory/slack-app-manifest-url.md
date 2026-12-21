---
name: slack-app-manifest-url
description: The Slack app manifest editor moved off api.slack.com; use the app.slack.com/app-settings URL instead.
metadata:
  type: reference
---

Slack's manifest editor is at `https://app.slack.com/app-settings/<TEAM_ID>/<APP_ID>/app-manifest`. For MyMagicHealer that is team `T06AJ79FVHR`, and the MMH Bot app is `A0BT82B79G9`.

**Why:** the older `https://api.slack.com/apps/<APP_ID>/app-manifest` path now returns a 404 "Sorry, we couldn't find that page". Other `api.slack.com/apps/<APP_ID>/...` pages (install-on-team, oauth) still resolve, so only the manifest path moved — which makes the failure look like a bad app id rather than a moved page.

**How to apply:** link the `app.slack.com/app-settings` form when sending anyone to edit a manifest. Two more things about that editor: it is a CodeMirror instance, so typing raw JSON into it corrupts the text via auto-inserted brackets and quotes — replace the whole document via select-all rather than typing. And a saved manifest silently restores omitted fields to their defaults, so `pkce_enabled` and `is_mcp_enabled` must be present in any manifest you paste or a non-default value would be reset without warning.
