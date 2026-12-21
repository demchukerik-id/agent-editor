---
name: <skill-name>
description: <What it does in one sentence>. Use when <situation>, when Erik says "<phrase>", "<phrase>", or <other trigger>. Not for <near-miss case> (use <other skill>).
---

# <Title>

<1-3 sentences: what this skill does and why it exists.>

## Read first

| Case | Read first | Why |
| --- | --- | --- |
| <variant A> | `references/<a>.md` | <the trap this file prevents> |
| <variant B> | `references/<b>.md` | <...> |
| Want a worked example | `references/examples.md` | <what one real case found; keeps the steps above general> |

<Delete this section if the skill has one path.>

## 1. <First action>

<Steps. Imperative. A reason after each rule that is not obvious.>

## 2. <Next action>

```
<exact command>
```

## Verify

```
python3 scripts/<check>.py <args>
```

PASS looks like: <what the output shows>.

## Gotchas

- <failure seen before, and how to avoid it>
