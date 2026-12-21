---
feature: {slug}
title: {title}
builder: {builder}
created: {created}
rollout: auto
commits:
{commits}
---

# {title}

## What changed
One or two sentences: what the feature does and what changed.

## Setup
pc-link installs the commits above on both PCs by itself (`rollout: auto`): it pulls each repo, runs its installer, copies the local extensions into VS Code (Agent Editor has them built in) and runs the repo tests, then writes `results/<slug>/<host>-rollout.md`. Read that first; it says what Erik must do (Reload Window).
Anything else a tester needs first (a throwaway session, a file).

## Steps
1. `<exact command or action>` → PASS when: <what you see>
2. ...
3. [erik] <what Erik should look at> → PASS when: <what he should see>. Testers attach a screenshot first.

## Cleanup
How to remove everything the test created.
