---
name: agent-login
description: Sign in to the user's own accounts in a separate agent browser and create API keys, without ever seeing a password. Use when a task needs a site the user is signed in to (Google first), when an agent says "I need to log in", "sign in to Google", or when a task needs a new API key ("make a Gemini key", "create a Google Cloud API key"). Not for the user's own browser, and never for typing passwords any other way.
---

# agent-login

`agent-login` signs agents in to the accounts the user listed in `~/.config/agent-logins/accounts.txt`, inside a separate agent browser (Tern with its own profile, debugging port on 127.0.0.1:9411). The tool reads the file and types the values itself. You never see a password, a 2-step code or an API key, and none may ever enter a prompt, a command line or a transcript.

## Commands

```bash
agent-login list                                  # accounts and which fields are filled (no values)
agent-login <account> [url]                       # sign in or confirm; with url, leaves a tab open there
agent-login gcloud <account>                      # Google's gcloud, once per account (stays signed in)
agent-login apikey <account> <NAME> --api <service>   # new Google Cloud API key, saved as NAME
agent-login off                                   # kill switch: stops every sign-in until the user re-enables it
agent-login --own <command>                       # same, in the user's own Tern (control port 9412) instead
agent-login --own fill <url> [--as <text>]        # any site, with the user's 1Password: the tool picks the login
                                                  # in 1Password's own menu and 1Password types it
```

Each prints one line. `signed in` / `already signed in` / `saved NAME (39 chars) in <file>`: go on. `needs: user (...)`: tell the user exactly what the line says and stop; the agent browser tab stays open on that page. `refused: ...`: the page was not on the account's allowed domains; do not work around it.

## Use a key

```bash
source ~/.config/api-keys/load.sh <file-name-without-.env>   # exports NAME
```
Pass it in a header or env var. Never echo it, never put it in a URL you print, never write it anywhere else.

## Rules

- Never read, cat, grep or copy `~/.config/agent-logins/` or a key file's value. Only the tool reads them.
- Never ask the user to paste a password or a share link into chat: chats are saved to disk. They edit the accounts file.
- On Google, never loop sign-ins: one `needs:` result means stop and ask (lockout risk).
- After `needs: user`, the next run continues in the same tab, so a second password submit does not happen.
- Keys from `apikey` land in one project per account (`agent-keys-...`), so the user can find and revoke them in one place.
- Every sign-in, key and refusal is logged without values in `~/.local/state/agent-login/audit.log`.

Source and design: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-logins/` (PROJECT.md).
