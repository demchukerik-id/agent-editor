# MMH sheet design code (read from 3 live sheets, 2026-10-02)

Source sheets: 2026_IT_APIRegistry (tab Registry), MMH Composio Access
(Marketing, Admin & system), Mayfair Thermostat Settings Log (Settings).
All three use the same system. The FedEx dispute ledger follows the same
code with its own colours (bottom section).

## Structure (top to bottom)

| Row | Role | Height | Text | Fill / border |
| --- | --- | --- | --- | --- |
| 1 | Title bar, UPPERCASE, `NAME · SCOPE` | 34 px | 10 pt bold, left pad 10 | darkest fill, light text |
| 2 | One-line subtitle (Registry, Composio, Thermostat only; the FedEx ledger has none) | 22-26 px | 8 pt italic, muted | white |
| 3 | Column headers, UPPERCASE | 26-28 px | 8 pt bold, muted; key columns in the accent colour | header tint, 1 px bottom border (mid accent) |
| group | Section row (one per group: zone, system, invoice) | 28 px | 9 pt bold accent, left pad 10, overflows across | soft accent fill, 1 px bottom border (accent) |
| data | One record per row | 24 px | 9 pt, primary text; ID/secondary columns muted | white or column tint, 1 px top+bottom hairline |

- Font **Roboto Mono** everywhere. Gridlines **hidden**. Tab colour set.
- Freeze rows 1-3 (title, subtitle, headers); freeze the key column(s).
- Cell padding 2/6/2/6 (top/right/bottom/left); title and group rows left 10.
- Vertical align MIDDLE; wrap CLIP (long text never makes rows tall).
  Group/title rows OVERFLOW across columns, no merges needed.
- Dates `yyyy-mm-dd`. Units in the number format (`0"°C"`), not the text.
- Status is shown by **conditional formatting**, never typed colours:
  good = bold green text; warning = soft yellow fill; problem = soft red
  fill; retired rows = whole row greyed (#fafafa fill, muted text).
- Dropdowns (data validation) for every column with a fixed set of values.
- No empty decorative columns, no merged data cells, no emoji in data.

## Reference palette (Registry / Composio / Thermostat)

title #1c1a26 on #f3f1ff · subtitle #6b6880 · header fill #f7f6fb, text
#6b6880, border #a8a2c4 · group fill #eeecf4, text+border #4b4277 · data
text #1f1d2b, muted #6b6880, hairline #e7e4f0 · key column #f4f2fa.

## FedEx dispute ledger palette (kept from the existing tabs)

| Role | Colour |
| --- | --- |
| title bar | #1f1d2b fill, #fce5cd text |
| header row | #fce5cd fill, text #6b6880, bottom border #e6b98a |
| invoice group row | #b7e1cd fill, text + bottom border #2e6b4f |
| shipment columns (tracking, date, amount) | #fdead1 |
| country + reason columns | #d9ead3 |
| dispute columns (ID, date, status, note) | #e9e2f3 |
| hairlines | #e7e4f0 |
