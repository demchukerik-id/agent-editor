# The flow Erik recorded (2026-09-19 23:27, 350 s, OBS)

Source: `mmh-slackcommand-use-video/raw/2026-09-19 23-27-17.mp4`, transcript
next to it and in `video-transcript-2026-09-19.txt`. Frames were read at
every screen change (OBS canvas is 4K with the 1080p screen at offset
66,538; crop `1946:1094:66:538`).

| t | what Erik did | page facts |
| --- | --- | --- |
| 0:10 | Google "fedex", clicked the FedEx result | `fedex.com/en-ca/home.html` |
| 0:22 | clicked "Sign Up or Log In" (top nav) | `fedex.com/secure-login/en-ca/#/` then `#/credentials`: heading "Enter your user ID and password to log in", fields User ID, Password, checkbox "Remember my user ID.", orange LOG IN, links CREATE A USER ID, FORGOT YOUR USER ID OR PASSWORD? |
| 0:27 | 1Password suggestion under User ID: "FedEx erik@mymagichealer.com". Clicking it logs in. | lands on `fedex.com/en-ca/logged-in-home.html` |
| 0:43 | rule: if 1Password is not logged in, do not continue | |
| 1:03 to 1:27 | Erik hunted for the page (ignore) | used the disputes sheet, an invoice-details link, then INVOICES in the left menu |
| 1:27 | the page Jev must open | `fedex.com/online/billing/cbs/invoices`, "FedEx Billing Online", left menu SUMMARY, INVOICES, MANAGE PAYMENTS, ADMINISTRATION, REPORTING, HELP. Account number 2027-4496-7. Account balance $496,155.72, past due $456,269.45 |
| 1:39 | reads invoice numbers, says there are 100+ | table: filters INVOICE STATUS: OPEN, PAST DUE, +1; DOWNLOAD (UP TO 100); columns as in SKILL.md; first rows 2-748-38493 (Duty/Tax, Open, $5,306.62), 2-748-38494 (Duty/Tax, Closed), 2-748-21740 (Transportation, Open, $11,230.62), 2-748-05341, 2-748-05340, 2-747-89256, 2-747-89255 |
| 2:01 | what matters: INVOICE TYPE and INVOICE DATE | |
| 2:10 | skip Transportation, only Duty/Tax | |
| 2:23 | he will ask for the last 10, sometimes 7 | |
| 2:47 | click the invoice number (blue) | `invoice-details?...invoiceNumber=274838493...`, "Invoices > Invoice Details", ADD TO CART, SHOW INVOICE (PDF), text "To submit disputes quickly and easily, select the tracking id below > click the Dispute button > complete the dispute details and then click the Submit dispute button." |
| 2:54 | Shipments table | "Viewing 50 OF 156", columns ACCOUNT, TRACKING ID (blue), DATE, TYPE, PRODUCT GROUP, REFERENCE, PAYOR, STATUS, METER; scrolling loads more (150 OF 156 seen) |
| 3:13 | Dispute activity, under Payments and charges | accordion; "NO RECORDS LOADED" here |
| 3:35 | the bug: scrolling skips tracking IDs. Must end with N unique IDs. The magnifier search finds one ID. | |
| 4:15 | another invoice loading for a while | rule: after about 2 minutes, skip it |
| 5:04 | Dispute activity with records (invoice 274239615) | DISPUTE ID (blue), DISPUTE REASON Duty/Tax, DATE, NAME Robyn Bepple, AIR WAYBILL NUMBER = tracking ID |
| 5:28 | the ledger sheet | "2026_Logistics_FedExDutyDisputes_Vol1", tabs per date, columns Tracking ID, Ship Date, Service, Charge Type, Payor, Amount, Ship Status, Match, Dispute ID, Dispute Reason, Dispute Date, Filed By |

Erik forgot to file a dispute on video. From his screenshots afterwards:
row three-dot menu offers "Dispute" and "Pay Shipment"; the form shows
Tracking ID, Account number, Invoice number, Total original charges,
Balance Due, Dispute amount* (prefilled 72.82 for a $72.82 balance),
Dispute type* (Select: Incorrect account, Incorrect charge, Payment
previously sent, more below), Dispute reason* (Duty/Tax), Additional
dispute comments (0/1000 characters), BACK, SUBMIT DISPUTE. The comment
text is fixed: "Reason for dispute- Products are CUSMA compliant. COO is
Canada. FTN CCP 10221998 / PWDBW 7702060 Database and USMCA on file."
