# Patterns in Erik's own pages (read from references/erik-pages/, 2026-10-25)

30 Apps Script pages edited 2026-09-29 to 2026-10-25 (`references/erik-pages/INDEX.md`). The FedEx dispute bot
guide is excluded. Open the page named next to a pattern when you need that pattern; take layout, density and
wording, never the business data.

## What almost every page does
- **The title is the verdict, often with the number in color.** "18 of 119 passwords need to change" ·
  "Katana MCP: 24 of 30 tests worked. It can't delete or undo." · "4 projects → 2 projects · nothing deleted" ·
  "Pick a PC, watch, one at a time." One muted line under it says what was checked and when. No intro paragraph.
- **A thin title bar**: `MMH · IT · TOPIC` left in small caps, right side the date and the source of truth as
  pills ("OCT 23, 2026 · SCANNED LIVE", "TESTED ON ERIK@", "READ LIVE", "DRAFT"), plus a DARK / THEME toggle.
- **Numbered sections `01`, `02`...** with a short title and a muted note on the same line
  ("01 How it connects · office network only, no router change").
- **Dense and small.** 11-13 px monospace, one line per fact, tables more than paragraphs. A section is usually
  one table, one list of rows or one grid of small cards.
- **Status as outlined tags at the right end of a row**, colored by meaning: WORKED / ASKED FIRST / BLOCKED,
  MATCHES WASP / NEEDS SETUP / DOESN'T MATCH, DONE, ERIK, NEW. Same words used everywhere on that page.
- **Light theme first**, the shared mono/violet/teal palette (`assets/base.css`), width 1000-1040 px for reports,
  780-860 px for guides and policies.

## Patterns and where to see them
| Need | Pattern | Look at |
| --- | --- | --- |
| results of asks or tests | numbered rows: Erik's ask in quotes, then `→ what happened`, tag at the right, rows grouped by area with a small caps group label | Katana-MCP-Beta-Review, Katana-MCP-Test-Report |
| one verdict + a few numbers | three stat boxes with a colored top border (21 tests run · 0 deletes allowed · owner only) | Katana-MCP-Test-Report |
| rules, then the items each rule found | 3 columns R1 / R2 / R3, each with a quote of the rule and chips of the items | 1Password-Audit |
| long inventory | table with group rows (A ERIK'S OWN, B SHARED...), a search box and HIDE ALL | 1Password-Audit, IT-Access-Review (1Password accounts) |
| step by step with two parties | big dark numbered step column, the action in the middle, a right column per party (teal = one side, violet = the other), arrows between steps, a solid green result bar at the end | Kickidler-Daily-Actions |
| what was done, in order | phase columns × actor rows, numbered chips in the cells, green result bar | Kickidler-Test-Setup |
| compare two options | feature rows with a verdict tag per row, then a test grid (three colored columns, one per tool) | WASP-vs-Katana |
| before / after | two columns with arrows between matching boxes, a strip of done steps on top, a bar chart of the cost before and now | Supabase-Consolidation-Plan |
| usage against limits | per-person mini bars "6.6 / 30", over-limit boxes in yellow | Google-Workspace-OU-Plan |
| people or accounts | grid of small name cards (name + email), one section per state (Have / Left out) | Google-Accounts-in-Vault |
| a guide people pick from | "What are you trying to do?" grid of task cards at the top, then "The 3 rules" as 3 numbered cards | MMH-Drive-Guide_v2 |
| a policy | jump-to grid of numbered parts, allowed / not allowed lists, an annotated example of a filled form | MMH-IT-Security-Policy |
| a review list with decisions | logo, name, one line, store link, KEEP IT? YES / NO buttons, a counter "0 of 8 decided" | Chrome-Extensions-Allow-List |
| a ticket answered in parts | numbered question cards with a highlighted title and a one-line answer, then the plan as two person cards | Google-Drive-in-Slack (Process.html) |
| a system explained | product types side by side, numbered steps from creation to live with an owner strip, request flow diagram with numbered badges | MMH-Composio-Access-System-Guide |
| a risk profile | a separate dark navy style with a sans font, overall rating meter, risk groups as cards, a blue recommended-action box | META-Ads-MCP-Risk-Console, Euka-MCP-Risk-Console |

## What this means for new pages
- Put the verdict in the title and keep the subtitle to one line. A status page can open with the verdict line
  inside the title box instead of a hero (Erik removed the hero with paragraph and tally on 2026-10-25).
- Prefer rows with a right-hand tag over prose. Prefer one table over three cards.
- Use Erik's own words in quotes when the page reports what he asked for.
- End a process with a result bar that says the outcome in one line.
