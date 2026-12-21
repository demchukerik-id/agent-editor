#!/usr/bin/env python3
"""Build one weekly tab of the FedEx dispute ledger in the MMH sheet design code.

  fedex-ledger-tab.py <rows.json> <sheet_id> <week yyyy-mm-dd> <out.json> [--outcomes outcomes.json]

rows.json: [[invoice "2-749-48660", tracking, ship date, amount, country,
dispute id, filed date, comment], ...] read from FedEx's own records (the
in-page Billing APIs: invoices/activities/retrieve for disputes + comments,
invoices/shipments/retrieve for date + amount, shipments/summaries/retrieve
for the recipient country). outcomes.json: {dispute id: "Rejected ... /
Re-filed ..."} for the OUTCOME column.

Writes a Sheets batchUpdate body to out.json; apply it with
  composio proxy "https://sheets.googleapis.com/v4/spreadsheets/<id>:batchUpdate" \
    --toolkit googlesheets -X POST -H 'content-type: application/json' -d @out.json
It wipes the tab first, so keep a backup of the old values.

Design: ~/agent-editor/tools/skills/jev-suite/jev-fedex-disputes-skill/references/sheet-design-code.md
(title, subtitle, headers, one group row per invoice, 9 columns in three
colour zones, Roboto Mono, gridlines off, 3 rows frozen, no frozen column:
a frozen column cuts the overflowing title and invoice rows).
"""
import json, sys

def rgb(h):
    h = h.lstrip('#'); return {"red": int(h[0:2], 16) / 255, "green": int(h[2:4], 16) / 255, "blue": int(h[4:6], 16) / 255}

FONT, INK, MUTED = "Roboto Mono", '#1f1d2b', '#6b6880'
PAD = {"top": 2, "right": 6, "bottom": 2, "left": 6}
HAIR = {"style": "SOLID", "width": 1, "color": rgb('#e7e4f0')}
ZONE = ['#fdead1'] * 3 + ['#d9ead3'] * 2 + ['#e9e2f3'] * 3
HEADERS = ['TRACKING ID', 'SHIPPED', 'AMOUNT', 'COUNTRY', 'REASON', 'DISPUTE ID', 'FILED', 'OUTCOME']
# The reason is one of a few fixed texts: the row shows its code, the cell note holds the exact text
# FedEx saved, and a key under the title shows each text once (Erik, 2026-10-02: no long repeated text).
KEY = [('CUSMA', 'US, MX'), ('CUKTCA', 'GB'), ('CETA', 'EU')]
import os
KEY_TEXT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'playbooks', 'fedex-dispute-comments.json')))['comments']
WIDTHS = [120, 92, 84, 76, 92, 96, 92, 380]

def cell(v, bg, fg=INK, size=9, bold=False, italic=False, h=None, wrap='CLIP', pad=PAD, borders=None, num=None, link=None, note=None):
    tf = {"fontFamily": FONT, "fontSize": size, "bold": bold, "italic": italic, "underline": False, "foregroundColor": rgb(fg)}
    if link: tf["link"] = {"uri": link}
    f = {"backgroundColor": rgb(bg), "textFormat": tf, "verticalAlignment": "MIDDLE", "wrapStrategy": wrap, "padding": pad}
    if h: f["horizontalAlignment"] = h
    if borders: f["borders"] = borders
    if num: f["numberFormat"] = num
    c = {"userEnteredFormat": f}
    if note: c["note"] = note
    if v is not None:
        c["userEnteredValue"] = {"numberValue": v} if isinstance(v, (int, float)) and not isinstance(v, bool) else {"stringValue": str(v)}
    return c

def agreement(t):
    # CUKFTA: the name the UK text used before 2026-10-02 (the official short name is CUKTCA)
    return 'CUKTCA' if 'CUKTCA' in t or 'CUKFTA' in t else 'CETA' if 'CETA' in t else 'CUSMA' if 'CUSMA' in t else '?'

def build(rows, sid, week, outcomes):
    out = {int(k): v for k, v in outcomes.items()}
    data, heights = [], []
    W = len(HEADERS)
    blank = lambda bg, fg, size, **k: [cell(None, bg, fg, size, **k) for _ in range(W - 1)]
    data.append({"values": [cell(f'FEDEX DISPUTES · WEEK OF {week}', '#1f1d2b', '#fce5cd', 10, True, wrap='OVERFLOW_CELL', pad={"left": 10})] + blank('#1f1d2b', '#fce5cd', 10, bold=True)}); heights.append(34)
    # no subtitle row (Erik, 2026-10-02)
    # reason key: a label row, then one hairline row per reason (code, countries, exact text)
    texts = {}
    for r in rows: texts.setdefault(agreement(r[7]), r[7])
    lb = {"bottom": {"style": "SOLID", "width": 1, "color": rgb('#e6b98a')}}
    data.append({"values": [cell('REASONS SENT TO FEDEX', '#ffffff', MUTED, 8, True, wrap='OVERFLOW_CELL', pad={"left": 10}, borders=lb)]
                 + [cell(None, '#ffffff', MUTED, 8, borders=lb) for _ in range(W - 1)]}); heights.append(22)
    for code, where in KEY:
        t = texts.get(code) or KEY_TEXT.get(code, '')
        kb = {"bottom": HAIR}
        data.append({"values": [cell(code, '#ffffff', '#2e6b4f', 9, True, pad={"left": 10}, borders=kb), cell(where, '#ffffff', MUTED, 8, borders=kb),
                                cell(t, '#ffffff', INK, 8, wrap='WRAP', borders=kb)] + [cell(None, '#ffffff', INK, 8, borders=kb) for _ in range(W - 3)]})
        heights.append(22 if len(t) <= 125 else 32)
    hb = {"bottom": {"style": "SOLID", "width": 1, "color": rgb('#e6b98a')}}
    data.append({"values": [cell(t, '#fce5cd', MUTED, 8, True, borders=hb, h='RIGHT' if t == 'AMOUNT' else None) for t in HEADERS]}); heights.append(28)
    order = list(dict.fromkeys(r[0] for r in rows))
    for n in order:
        rs = sorted([r for r in rows if r[0] == n], key=lambda r: (r[1], r[5]))
        tids = {r[1]: r[3] for r in rs}
        gtxt = f'INVOICE {n}  ·  {len(tids)} shipments  ·  {len(rs)} disputes  ·  ${sum(v or 0 for v in tids.values()):,.2f}'
        link = f'https://www.fedex.com/online/billing/cbs/invoices/invoice-details?accountNo=202744967&countryCode=CA&invoiceNumber={n.replace("-", "")}'
        gb = {"bottom": {"style": "SOLID", "width": 1, "color": rgb('#2e6b4f')}}
        data.append({"values": [cell(gtxt, '#b7e1cd', '#2e6b4f', 9, True, wrap='OVERFLOW_CELL', pad={"left": 10}, borders=gb, link=link)] + blank('#b7e1cd', '#2e6b4f', 9, bold=True, borders=gb)}); heights.append(28)
        for _, tid, ship, amount, cc, did, fdate, comment in rs:
            vals = [tid, ship, amount, cc, agreement(comment), str(did), fdate, out.get(int(did), '')]
            data.append({"values": [cell(v, ZONE[i], MUTED if i in (1, 6) else INK, 9, bold=i in (0, 4), borders={"top": HAIR, "bottom": HAIR},
                                         h='RIGHT' if i == 2 else ('CENTER' if i == 3 else None), note=comment if i == 4 else None,
                                         num={"type": "NUMBER", "pattern": "$#,##0.00"} if i == 2 else None) for i, v in enumerate(vals)]}); heights.append(24)
    N = len(data)
    FROZEN = 3 + len(KEY)
    # callers prepend deleteConditionalFormatRule requests for the tab's existing rules (a wipe keeps them)
    reqs = [{"unmergeCells": {"range": {"sheetId": sid}}},
            {"updateCells": {"range": {"sheetId": sid}, "fields": "*"}},
            {"updateSheetProperties": {"properties": {"sheetId": sid, "gridProperties": {"rowCount": max(N + 20, 300), "columnCount": W, "frozenRowCount": FROZEN, "frozenColumnCount": 0, "hideGridlines": True}, "tabColor": rgb('#e6b98a')},
                                       "fields": "gridProperties.rowCount,gridProperties.columnCount,gridProperties.frozenRowCount,gridProperties.frozenColumnCount,gridProperties.hideGridlines,tabColor"}},
            {"updateCells": {"start": {"sheetId": sid, "rowIndex": 0, "columnIndex": 0}, "rows": data, "fields": "userEnteredValue,userEnteredFormat,note"}}]
    for i, w in enumerate(WIDTHS):
        reqs.append({"updateDimensionProperties": {"range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1}, "properties": {"pixelSize": w}, "fields": "pixelSize"}})
    i = 0
    while i < N:
        j = i
        while j + 1 < N and heights[j + 1] == heights[i]: j += 1
        reqs.append({"updateDimensionProperties": {"range": {"sheetId": sid, "dimension": "ROWS", "startIndex": i, "endIndex": j + 1}, "properties": {"pixelSize": heights[i]}, "fields": "pixelSize"}})
        i = j + 1
    rng = lambda c0, c1: {"sheetId": sid, "startRowIndex": FROZEN, "endRowIndex": N, "startColumnIndex": c0, "endColumnIndex": c1}
    R = FROZEN + 1
    cf = [
        {"ranges": [rng(0, W)], "booleanRule": {"condition": {"type": "CUSTOM_FORMULA", "values": [{"userEnteredValue": f'=LEFT($H{R},8)="Rejected"'}]}, "format": {"backgroundColor": rgb('#f4f4f4'), "textFormat": {"foregroundColor": rgb('#9a98a8')}}}},
        {"ranges": [rng(7, 8)], "booleanRule": {"condition": {"type": "TEXT_STARTS_WITH", "values": [{"userEnteredValue": "Rejected"}]}, "format": {"backgroundColor": rgb('#fce8e6'), "textFormat": {"foregroundColor": rgb('#a4503f'), "bold": True}}}},
        {"ranges": [rng(7, 8)], "booleanRule": {"condition": {"type": "TEXT_STARTS_WITH", "values": [{"userEnteredValue": "Re-filed"}]}, "format": {"textFormat": {"foregroundColor": rgb('#2e6b4f'), "bold": True}}}},
        {"ranges": [rng(4, 5)], "booleanRule": {"condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": "CUKTCA"}]}, "format": {"textFormat": {"foregroundColor": rgb('#63549b'), "bold": True}}}},
        {"ranges": [rng(4, 5)], "booleanRule": {"condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": "CETA"}]}, "format": {"textFormat": {"foregroundColor": rgb('#63549b'), "bold": True}}}},
    ]
    reqs += [{"addConditionalFormatRule": {"rule": r, "index": k}} for k, r in enumerate(cf)]
    # key rows: the full text spans C..last column and wraps (the UK/EU texts are ~165 characters)
    for k in range(len(KEY)):
        r = 2 + k
        reqs.append({"mergeCells": {"range": {"sheetId": sid, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 2, "endColumnIndex": W}, "mergeType": "MERGE_ALL"}})
        reqs.append({"repeatCell": {"range": {"sheetId": sid, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 2, "endColumnIndex": 3}, "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP"}}, "fields": "userEnteredFormat.wrapStrategy"}})

    return {"requests": reqs}

if __name__ == "__main__":
    a = sys.argv[1:]
    outc = {}
    if "--outcomes" in a:
        k = a.index("--outcomes"); outc = json.load(open(a[k + 1])); del a[k:k + 2]
    rows, sid, week, outp = json.load(open(a[0])), int(a[1]), a[2], a[3]
    json.dump(build(rows, sid, week, outc), open(outp, "w"))
    print(f"{outp}: {len(rows)} dispute rows")
