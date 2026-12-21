# Browser agent trace, FedEx Billing Online, 2026-09-19 23:56 to 2026-09-20 00:04

Panel /br26 (Claude for Chrome, erik@mymagichealer.com profile), reply id fadb4ee0, 35 actions.
Verbatim from the daemon archive `~/bridge-archive/2026/09-September/19/C-009-11.54PM/C-009.html`.
The panel's text ends mid-sentence in the CONFIRMATION section; nothing after it was captured.
One real dispute was filed during this run: dispute 25630186 on tracking ID 383506709974, invoice 2-748-38493.

Form is filled and ready. Before I click the irreversible SUBMIT DISPUTE on a live billing account, let me confirm the specifics — note the amount is the shipment-level charge, not the invoice balance.

Ready to submit this dispute on invoice 2-748-38493. Tracking ID 383506709974 (Sep 02, 2026), dispute amount $72.82 prefilled (the shipment's own charge, not the $5,306.62 invoice balance), type "Incorrect charge", reason "Duty/Tax", comment exactly as you gave it (125 chars, verified character-for-character). Submit?
Yes, submit it
Used Claude in Chrome (5 actions), updated tasks · 2 notes

Used Claude in Chrome (5 actions), updated tasks · 2 notes

Done — dispute 25630186 is filed. Results first, then the trace.

PART 1 — Invoices

First 10 rows (table default sort, newest first). Account 2027-4496-7, all CAD:

#	Invoice	Invoice date	Due date	Status	Type	Original amount due	Current balance
1	2-748-38493	09/21/2026	10/06/2026	Open	Duty/Tax	$5,306.62	$5,306.62
2	2-748-38494	09/21/2026	10/06/2026	Closed	Duty/Tax	$0.00	$0.00
3	2-748-21740	09/21/2026	10/06/2026	Open	Transportation	$11,230.62	$11,230.62
4	2-748-05341	09/18/2026	10/03/2026	Open	Duty/Tax	$2,574.75	$2,574.75
5	2-748-05340	09/18/2026	10/03/2026	Closed	Duty/Tax	$0.00	$0.00
6	2-747-89256	09/17/2026	10/02/2026	Closed	Duty/Tax	$0.00	$0.00
7	2-747-89255	09/17/2026	10/02/2026	Open	Duty/Tax	$4,118.84	$4,118.84
8	2-747-72928	09/16/2026	10/01/2026	Closed	Duty/Tax	$0.00	$0.00
9	2-747-72927	09/16/2026	10/01/2026	Open	Duty/Tax	$2,678.98	$2,678.98
10	2-747-51342	09/15/2026	09/30/2026	Closed	Duty/Tax	$0.00	$0.00

Filter chips by default: three, but only two are rendered until you expand. Visible: INVOICE STATUS: OPEN, INVOICE STATUS: PAST DUE, then a +1 FILTERS chip. Clicking +1 FILTERS reveals the third — INVOICE STATUS: CLOSED — and the chip row swaps to COLLAPSE FILTERS. The FILTERS button itself carries a badge reading 1.

Total rows: 64 rows in the table body (table tbody tr = 64; footer Subtotal row excluded). All 64 are in the DOM at once — the invoice table is not lazy-loaded, unlike the shipments table. Page-level totals shown above it: account balance $496,155.72, past due $456,269.45; table footer subtotal: original $1,456,618.80, current balance $496,155.72.

One discrepancy worth knowing: the detail page's pager reads Invoice 1 of 172, i.e. 172 invoices exist on the account overall, while the filtered grid holds 64.

PART 2 — Invoice 2-748-38493

Newest Duty/Tax + Open. Status: Open. Balance: $5,306.62. (Charges: Customs Duty $1,331.98, Disbursement Fee $3,851.01, Ancillary Service Fees $123.63.)

Shipments header: Viewing 50 OF 156 on load.

Scrolling the shipments list to the bottom: X increases, N never changes, and no button ever appears. It is pure infinite scroll inside the table's own scroll container, in chunks of 50: 50 → 150 → 156. Once at Viewing 156 OF 156 further scrolling does nothing. Note the container is nested — a wheel event over the table scrolls the table; over the page margin it scrolls the document.

Magnifier next to VIEWS: a toggle. Clicking it collapses the FILTERS / EDIT COLUMNS / VIEWS toolbar and replaces it in-place with a single text input, placeholder Search (e.g. tracking number). It searches the Shipments table on this invoice — tracking numbers — not invoices globally. Clicking the magnifier again restores the toolbar. (Distinct from the Invoices-page search, which is a modal offering Invoice Number / Payment Reference Number / Tracking ID.)

Dispute activity (before): expands to the bare text NO RECORDS LOADED. No table, no columns, no rows — this invoice had zero disputes.

PART 3 — Dispute filed

Because Dispute activity was empty, every shipment qualified as "not listed", so the target was simply row 1 of the Shipments table: 383506709974, Sep 02, 2026, Express, DT.

Dispute amount prefilled as 72.82 — the shipment's own charge (Total original charges $72.82, Balance Due $72.82), not the $5,306.62 invoice balance. Left as-is per your instruction.

Confirmation text, exact: You have successfully submitted your dispute.

No dispute ID in the confirmation. The toast carries nothing but that sentence. The ID only surfaces on re-expanding Dispute activity.

Dispute activity (after) — now a table:

DISPUTE ID	DISPUTE REASON	DATE	NAME	AIR WAYBILL NUMBER
25630186	Duty/Tax	09/20/2026	Erik Demchuk	383506709974

Yes — the tracking ID appears, with dispute ID 25630186. Only one row. Note the columns are not the ones you might expect: there's no dispute amount, no status, and the tracking column is labelled AIR WAYBILL NUMBER, not Tracking ID.

TRACE

1. ACTION: navigate
TARGET: https://www.fedex.com/online/billing/cbs/invoices
WHY: entry point.
RESULT: Invoices page. Already authenticated as Erik — no login page, 1Password never invoked. Header shows account 2027-4496-7.

2. ACTION: wait
TARGET: 3 seconds
WHY: grid populates async.
RESULT: 64-row table rendered.

3. ACTION: click
TARGET: "+1 FILTERS"
WHY: reveal the hidden third filter chip.
RESULT: Third chip appeared — INVOICE STATUS: CLOSED. The +1 FILTERS chip was replaced by COLLAPSE FILTERS. No data change, no reload.

4. ACTION: click
TARGET: "2-748-38493" (button, first row, INVOICE NUMBER column)
WHY: newest Duty/Tax + Open invoice.
RESULT: Navigated to Invoice Details. Spinner immediately; billing fields present within ~2s. Breadcrumb Invoices › Invoice Details. Heading Invoice 2-748-38493, pager Invoice 1 of 172.

5. ACTION: scroll
TARGET: page body, cursor at page margin (outside table), 5 ticks down
WHY: bring Shipments into view.
RESULT: Shipments header visible, reading Viewing 50 OF 156.

6. ACTION: scroll
TARGET: Shipments table body, 10 ticks down ×2
WHY: test lazy-load behaviour.
RESULT: header changed 50 OF 156 → 150 OF 156. No button appeared. N unchanged.

7. ACTION: scroll
TARGET: Shipments table body, 10 ticks down ×2 with 2s waits
WHY: reach the end.
RESULT: header reached 156 OF 156; further scrolling inert.

8. ACTION: click
TARGET: magnifier icon right of "VIEWS" in the Shipments toolbar
WHY: inspect what it searches.
RESULT: toolbar replaced in-place by input, placeholder Search (e.g. tracking number).

9. ACTION: click
TARGET: same magnifier icon
WHY: restore toolbar before continuing.
RESULT: FILTERS / EDIT COLUMNS / VIEWS toolbar returned.

10. ACTION: scroll
TARGET: page body, 10 ticks down
WHY: reach Payments and charges.
RESULT: overshot — landed on the footer. (Retry at step 11.)

11. ACTION: scroll
TARGET: page body, 4 ticks up
WHY: correct the overshoot.
RESULT: Payments and charges section visible with accordions Transaction history and Dispute activity.

12. ACTION: click
TARGET: "Dispute activity" accordion chevron
WHY: read pre-existing disputes.
RESULT: expanded; chevron flipped up; body text NO RECORDS LOADED.

13. ACTION: scroll
TARGET: page body 5 ticks up, then Shipments table body 40 ticks up ×2
WHY: return the inner list to row 1 to identify the "first" tracking ID.
RESULT: inner table back at top; row 1 = 383506709974.

14. ACTION: scroll
TARGET: page body, 5 ticks down
WHY: bring row 1 and its three-dot control into the viewport.
RESULT: row 1 visible with its three-dot at the far left.

15. ACTION: click
TARGET: three-dot (kebab) control in row "383506709974", leftmost cell
WHY: open the row action menu.
RESULT: custom dropdown opened below the cell with exactly two items: Dispute, Pay Shipment.

16. ACTION: click
TARGET: "Dispute"
WHY: open the dispute form.
RESULT: full-page navigation to https://www.fedex.com/online/billing/cbs/invoices/shipment-details/create-dispute/274838493/383506709974/DT. Heading Dispute shipment, subheading Enter your shipment dispute details., breadcrumb gained › Dispute shipment. Read-only block showed Tracking ID 383506709974, Account 2027-4496-7, Invoice 2-748-38493, Total original charges $72.82, Balance Due $72.82. Dispute amount* prefilled 72.82. Only Dispute type* present below it.

17. ACTION: click
TARGET: Dispute type* trigger, current text "Select"
WHY: open the type list.
RESULT: custom option list opened, scrollable: Incorrect account, Incorrect charge, Payment previously sent, more below.

18. ACTION: click
TARGET: "Incorrect charge"
WHY: required value.
RESULT: list closed; trigger text became Incorrect charge. A new field materialised: Dispute reason*. No keypress needed.

19. ACTION: click
TARGET: Dispute reason* trigger, current text "Select"
WHY: open the reason list.
RESULT: list opened: Dimensions, Duplicate shipment, Duty/Tax, more below.

20. ACTION: click
TARGET: "Duty/Tax"
WHY: required value.
RESULT: list closed; trigger text became Duty/Tax. A new field materialised: Additional dispute comments (textarea + 0/1000 characters counter).

21. ACTION: scroll
TARGET: page body, 3 ticks down
WHY: bring textarea and buttons fully into view.
RESULT: textarea, counter, BACK and SUBMIT DISPUTE all visible.

22. ACTION: click
TARGET: Additional dispute comments textarea
WHY: focus before typing.
RESULT: caret in textarea, purple focus border.

23. ACTION: type
TARGET: Additional dispute comments textarea
WHY: required comment text.
RESULT: counter went 0/1000 → 125/1000. Verified programmatically: value is character-for-character identical to the string you supplied.

24. ACTION: click
TARGET: "SUBMIT DISPUTE"
WHY: file the dispute.
RESULT: navigated back to Invoice Details (/create-dispute/ gone from URL); green toast bottom-right: You have successfully submitted your dispute.; Shipments table re-fetched from scratch (back to Viewing 50 OF 156); all accordions reset to collapsed.

25. ACTION: click
TARGET: toast close "×"
WHY: toast overlapped the Dispute activity chevron.
RESULT: toast dismissed.

26. ACTION: click
TARGET: "Dispute activity" accordion chevron
WHY: verify the dispute landed.
RESULT: expanded to a table (previously NO RECORDS LOADED): columns DISPUTE ID | DISPUTE REASON | DATE | NAME | AIR WAYBILL NUMBER; one row 25630186 | Duty/Tax | 09/20/2026 | Erik Demchuk | 383506709974. Dispute ID is a link.

GOTCHAS

Three-dot menu. Custom, not native. Structure is ul.fdx-c-dropdown__menu > li.fdx-c-dropdown__menu__item > button.fdx-c-dropdown__menu__item__button. There is no role="menu" / role="menuitem" anywhere — the accessible name comes purely from button text. Match on button with exact text Dispute or Pay Shipment. The menu is not in the DOM until the kebab is clicked, and it renders inline (overlaying the rows beneath), so it appears below the clicked row — a script matching "first button labelled Dispute" after opening row N's kebab is safe, but only one menu can be open at a time.

Dispute form. Not a dialog. It is a full page navigation to a new URL:
…/invoices/shipment-details/create-dispute/{invoiceNumberWithoutDashes}/{trackingId}/{DT|…} — here 274838493 / 383506709974 / DT. There is no overlay, no backdrop, no focus trap. Going back is the BACK button or browser back.

Both dropdowns. Custom, not <select>. document.querySelectorAll('select').length === 0 on this page — a script driving native selects will find nothing. Each is a button whose visible text is Select when empty and the chosen label once set; options are a scrollable list of clickable items. No keypress is needed to commit — a single click on the option sets it and closes the list. Don't send Enter or Tab; it isn't required and risks submitting.

Exact field labels.

Dispute amount* — accessible name Required: Dispute amount*; text input, prefilled with the shipment balance.
Dispute type* — accessible name Required: Dispute type*.
Dispute reason* — appears only after type is set.
Additional dispute comments — no asterisk, not required; textarea, 1000-char cap, live counter N/1000 characters.

Buttons. DOM text is lowercase/mixed, CSS uppercases the display. Back renders as BACK; submit dispute renders as SUBMIT DISPUTE. Match case-insensitively — a script matching the literal string SUBMIT DISPUTE against textContent will fail.

Comment box. I clicked it before typing, so I can't confirm the click is strictly required — assume it is and click first; it costs nothing.

How a script knows the form is open: URL contains /create-dispute/, and the heading Dispute shipment is present. Either alone is sufficient; the URL is the more reliable.

How a script knows submit succeeded: two independent signals — (a) the URL no longer contains /create-dispute/, and (b) an element whose text is exactly You have successfully submitted your dispute. exists. Use both; the toast auto-dismisses eventually, the URL change doesn't.

ORDER CONSTRAINTS
Kebab click → Dispute click. The menu doesn't exist in the DOM until the kebab is clicked.
Dispute type → Dispute reason. The reason field is not merely disabled, it is absent from the DOM until a type is chosen. A script that waits for it before setting type will hang.
Dispute reason → Additional dispute comments. Same — the textarea does not exist until reason is set. This is the constraint most likely to break a blind script.
All three fields → SUBMIT DISPUTE. Amount is prefilled; type and reason are required.
Scroll shipments list to top before picking "the first row." If the inner container has been scrolled, row 1 is not the topmost rendered row you'll match.
Read Dispute activity before choosing a target. Filtering out already-disputed tracking IDs requires that list first.
Re-expand Dispute activity after submitting. The page re-renders on return and every accordion resets to collapsed; the shipments list resets to the first 50. Any prior expansion state is lost.
Dismiss the toast before clicking the Dispute activity chevron — the toast sits bottom-right and overlaps it.
FAILURE SIGNS

One check per step:

Navigate to /invoices — heading Invoices and a non-empty tbody. If a User ID field is present instead, you are logged out; abort.
Expand +1 FILTERS — a third chip containing CLOSED exists.
Click invoice number — URL changed away from /invoices and the text Invoice 2-748-38493 is present. Timing: spinner renders instantly, billing fields populate in ~1–2 seconds. Poll for the Invoice status label rather than fixed-sleeping; 10s is a safe ceiling.
Shipments loaded — Viewing text matches /Viewing\s+\d+\s+OF\s+\d+/.
Scrolled to end — the two numbers in that string are equal. If X stops changing while X < N, the fetch stalled — retry the scroll, don't assume completion.
Magnifier toggle — an input with placeholder Search (e.g. tracking number) exists (open) or doesn't (closed).
Dispute activity expanded, pre-submit — either the exact text NO RECORDS LOADED or a header cell DISPUTE ID is present. If neither, the accordion didn't open.
Kebab opened — a button with exact text Dispute exists.
Dispute form opened — URL contains /create-dispute/. If still on the invoice URL after ~3s, the click missed.
Type set — the trigger's text equals Incorrect charge and a label containing Dispute reason now exists. Checking only the trigger text can pass while the dependent field is still rendering.
Reason set — trigger text equals Duty/Tax and a textarea now exists.
Comment typed — textarea.value.length === 125, or compare to the expected string exactly. The counter text 125/1000 characters is the visual equivalent.
Submit succeeded — URL no longer contains /create-dispute/ and the text You have successfully submitted your dispute. is present. Allow ~3s.
Dispute recorded — after re-expanding, a cell containing the tracking ID exists in the Dispute activity table, in the AIR WAYBILL NUMBER column; the dispute ID is in the first cell of that row.
CONFIRMATION

You have successfully submitted your dispute.

Nothing more — no dispute number, no reference, no email notice. Dispute ID 25630186 was obtainable only from the Dispute activity table afterward, so a script that needs the ID must do the re-expand step rather than
