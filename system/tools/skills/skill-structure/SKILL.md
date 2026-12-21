---
name: skill-structure
description: Write or restructure a skill in Anthropic's skill layout (SKILL.md + references/ + scripts/ + assets/) with a small body, general enough for any agent and any task of its kind, and a checker script. Use whenever Erik or an agent creates a new skill, adds a skill to ~/agent-skills, says "make this a skill", "write a skill for X", "fix this skill's structure", "make the skill general", or a SKILL.md grows past ~150 lines. Not for running Anthropic's eval/benchmark loop (that is skill-creator).
---

# Skill structure

Skills follow the layout Anthropic uses for its own skills (docx, xlsx, pdf, google-workspace, plugin-authoring). The point is context cost: the description is always loaded, the body loads when the skill fires, and everything else loads only when the body points to it. A skill written this way costs an agent ~100 words until it is needed.

## 1. Layout

```
<skill-name>/            kebab-case, same as `name:`
├── SKILL.md             required, body under ~150 lines (hard limit 500)
├── references/          long or case-specific docs, read on demand
├── scripts/             code the agent runs instead of rewriting
├── assets/              files copied into output (templates, fonts, HTML)
├── examples/            complete working files to copy
└── evals/               test cases, one folder per case (optional)
```

Only create the folders the skill needs. Nothing else at the top level except LICENSE.txt or README.md.

## 2. Write SKILL.md

Copy `references/template.md` and fill it in. The rules it encodes:

1. **Description decides firing.** Say what it does, then when to use it, with the words Erik actually types ("make the image", "/handoff"), then one "Not for ..." line to stop false triggers. Max 1024 characters.
2. **Opening paragraph** says what the skill does and why it exists, in 1-3 sentences.
3. **Routing table** when the skill has variants: `| Case | Read first | Why |`, pointing to `references/<case>.md`. The agent reads only its row's file.
4. **Sections follow the job**: setup, steps, verify, gotchas. Headings name actions ("Verify the output"), not topics.
5. **Give the reason with each rule** instead of stacking MUST/NEVER. Imperative voice.
6. **Verify is a command**, a script in `scripts/` with its exact invocation and what PASS looks like.
7. **Move detail out.** Anything long, rare, or for one variant goes to `references/`. Say in the body when to read each file. A reference over 300 lines starts with a contents list.
8. **Repeated or checkable steps become scripts.** Code the agent would rewrite each time belongs in `scripts/`.

## 3. Make it general

A skill made from one project fits only that project unless you separate the method from the case. Read `references/general.md` before you finish, then:

1. Name the job, not the project, in the name, title and description.
2. Write the steps so any agent (Claude or Codex) can follow them for any task of that kind.
3. Move what one project found (names, counts, dates, the incident) to an `examples.md` in the skill's references; keep one clause of it only as the reason for a rule.
4. Use `~`, environment variables, placeholders or lookup commands instead of per-PC values (user paths, pane ids, session ids, hostnames).
5. Make scripts take paths and names as arguments.
6. Keep a rule only if the next agent would do worse without it.

Test it: reread SKILL.md as an agent doing a different task of the same kind, on the other PC. Rewrite or move every step that would not apply.

## 4. Check it

```
python3 ~/agent-editor/tools/skills/skill-structure/scripts/check_skill.py ~/agent-editor/tools/skills/<skill-name>
```

Fix every FAIL. WARN lines are judgment calls; fix them unless there is a reason. A "specific value" warning means a per-PC value is left in the body or a script (step 3). The check prints `PASS` on the last line when clean. Run it on a whole folder of skills with `--all ~/agent-editor/tools/skills`.

## 5. Install

New skills in `~/agent-editor/tools/skills` need `~/agent-editor/tools/skills/install.sh` once so Claude Code and Codex see them. Edits to an installed skill need nothing.

## Gotchas

- A long description is not the problem, a vague one is. Trigger phrases are worth their characters.
- Splitting a long body: keep the steps in SKILL.md and move tables, API notes and per-case detail out. Do not leave the body as a list of pointers with no steps.
- Do not commit `__pycache__/` or put `.py` files at the top level; they go in `scripts/`.
