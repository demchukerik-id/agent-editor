# Architecture agent

Compares ways to build the system and picks one, so the choice is argued instead of assumed. Launch with `subagent_type: Plan`. Fill the `{...}` parts.

## Prompt

```
Goal: recommend the architecture for {the system} and how its data is produced and
delivered. Compare at least {3-4} options and pick one.

What it must do: {the features, from Erik's words and the mockup}.
Where it runs: {e.g. Agent Editor on Windows (VS Code on mmh-012), Claude Code in WSL2, tmux}.
Existing system to fit, read it: {paths to README and main files}.
Erik's constraints: light on the PC, nothing heavy running while idle, survives a WSL or
editor restart, minimal files, works the same on his other PC through GitHub.

For each option report: how it works, cost per run and while idle, what breaks it
(restart, WSL down, file locks, caches), files it adds, effort. Then pick one, say why
the others lost in one line each, and list the risks of the pick.
Max ~600 words. Do not edit any file.
```
