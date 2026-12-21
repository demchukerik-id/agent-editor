# Observations for deferred site docs (G11)

One line per finding: site, what slowed the agent, what info would have saved time.

- katanamrp.com: sign-in page is factory.katanamrp.com/login; 1Password icon sits in the email field.
- katanamrp.com: katanamrp.com/login redirects to factory.katanamrp.com/login; after sign-in lands on /sales (Sales orders). 1Password has two Katana logins: Katana (OPS) ops@, Katana Inventory (IT) it@.

- 2026-10-25 Katana: use factory.katanamrp.com/login directly. Public katanamrp.com/login/ added a slow redirect and first test timed out.
- 2026-10-25 Shopify: existing session goes to admin.shopify.com/store/...; preserved-session checks 1.16–1.19 s. Password/TOTP submit logic is fake-tested, fresh script login still unverified.
- 2026-10-25 ShipStation: existing session redirects ship.shipstation.com to ship14.shipstation.com/home; saved the user choice avoids the deactivated IT account.
- 2026-10-25 Wasp: new helper initially showed UserName/password. Background CDP input timed out until selecting that exact tab. Actual 1Password sign-in succeeded; a second new tab reached /Items/ViewItems with no login field.
- 2026-10-25 FedEx: secure-login/ reused the session in 2.94–4.92 s. These timings do not measure a fresh credential entry.
- signin.ebay.com: login is email-first; after password eBay often asks 'verify it's you' (email code to p***t@ = procurement group, lands in work@ Gmail as 'Here's your security code - NNNNNN'); landing page www.ebay.com.
