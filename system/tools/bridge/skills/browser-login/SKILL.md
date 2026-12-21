---
name: browser-login
description: Sign the user's accounts in for a browser agent before it starts, using 1Password through the bridge. Use whenever you hand a browser agent (Claude for Chrome panel) a task on a site that needs a login (Katana, Shopify, ShipStation, Wasp, FedEx, Slack, Gmail or any other), when an agent says "I can't sign in to <site>", or when the user asks to "log the agent in" / "open those accounts".
---

# browser-login

The browser agent cannot use 1Password: 1Password hides its menu from agents.
The bridge can. You (the terminal agent) sign the accounts in first, then
give the browser agent its task. The agent never sees a password, and
neither do you.

## Before every browser task on a logged-in site

1. Open the panel in the profile where 1Password works:
   `browser-bridge open-panel --account login --name <task>`
   (`login` is an alias in `~/.config/claude-web-bridge/accounts.json`).
2. Make sure the sites are signed in, all in one call:
   `bridge-login <panel-name> --ensure katana shopify` (site keys or hosts;
   the panel name tells it which Chrome profile to use, it never guesses)
   One line per site: `ok` (already in), `signed-in` (just did it),
   `needs-user` (a popup is on the user's screen, wait for it).
   An already signed-in site costs about 0.6 s.
3. Only then send the task. Name the site and what "done" means.

## When an agent says "I can't sign in to <site>"

The bridge server runs `bridge-login` on that agent's tab by itself and
tells the agent "You're signed in now, please continue." You do nothing
unless the user gets a popup.

## What bridge-login handles

- Picks the 1Password login: saved choice in
  `~/.config/claude-web-bridge/logins.json` > the account the page names >
  the only one offered > a popup asking the user (their answer is saved).
- Two-step pages (email, then password), sites that fill but do not submit
  (clicks the labelled Log in / Continue button), authenticator codes stored
  in 1Password.
- Codes sent by email: opens Gmail in the same profile, searches all mail
  (`in:anywhere from:<site> newer_than:15m`), types the code, closes Gmail.
- Robot checks (reCAPTCHA, Cloudflare): never solved. The user gets a popup with
  Open; it closes once the check is answered.

## Saved choices

`~/.config/claude-web-bridge/logins.json` lists the login chosen per site.
Read it to see which account a site uses.

## Rules

- Never read, print or log a password or code value except the emailed code
  you type in. Never sign out of a site unless the user says so.
- Ask the user before choosing between logins; the popup does that for you.
- If `bridge-login` fails twice for a site, stop and tell the user in one line
  which site and what the page said.
