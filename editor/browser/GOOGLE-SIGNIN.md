# Google sign-in in an editor-owned browser: legitimate routes

Research date: 2026-11-15. All linked sources were checked on that date; “live” marks current documentation accessed on that date, not a claimed publication date; publication/last-update dates are identified separately where stated. No editor/window started, package installed, sign-in attempted or account touched. Only this note was written.

## Facts and decision first

F1 There is no proven, supported drop-in fix for our Electron views. Google explicitly restricts embedded sign-in; switching to CEF Chrome style is not evidence of an exception. This is a conclusion from the policies below, not a claim that every embedded attempt always fails. [Google browser guidance, 2020-08-28][G1] [OAuth policy, updated 2026-08-05][G2]
F2 Distinguish three results: a Google website's session (Gmail/Drive/YouTube), signing into our own application with Google, and Chrome profile/sync sign-in. Google separately restricted private Chrome sync APIs in third-party Chromium products from 2021-03-15; that restriction does not itself describe ordinary Google website sessions. [Chromium announcement, 2021-01-15][G11] OAuth grants for our application are not a documented way to mint Google's website cookies. [Desktop OAuth, live][G4] [ID-token verification, live][G8]
D1 Pursue a policy/maintainer feasibility gate before an engine replacement: describe the intended genuinely identified, user-only browser and ask whether Google will support it; then, only with authorization, test a stock supported sample. Do not budget a CEF integration on the assumption that “Chrome style” fixes authentication. This is an engineering recommendation based on [G1], [G2], [C1], not vendor approval.

## What Google actually requires

| Finding | Primary source and date |
|---|---|
| Google says embedded frameworks make legitimate authentication difficult to distinguish from interception of passwords/second factors. Its 2019 announcement specifically names CEF; this is a trust/control boundary, not a published missing-JavaScript-object test. | [Google Security, 2019-04-18][G0] |
| The 2020 browser guidance announced embedded-framework blocking from 2021-01-04. Browser requirements include JavaScript, security updates, reasonably complete standards/features, clear own identity, and no network rewriting/automation; it names CEF and Node.js. These are stated requirements, not a sufficient acceptance checklist or published detector implementation. | [Google, 2020-08-28][G1] |
| Current OAuth policy forbids directing authorization into a developer-controlled embedded user-agent, including libraries permitting arbitrary script insertion, routing changes or cookie access. Users must be able to inspect the requested URI and connection security. An address bar alone does not remove the developer-control issue. | [OAuth policy, modified 2026-08-05][G2] |
| Google may stop sign-in for disabled/missing JS, unsafe/unsupported extensions, software automation and browsers embedded in other apps. It recommends current supported browsers, gives Chrome/Safari/Firefox/Opera/Edge examples, and advises CEF apps to use browser OAuth or a PWA. | [Google Account Help, live][G3] |
| Google separately announced all embedded webviews would be blocked at its OAuth authorization endpoint from 2021-09-30. That statement concerns OAuth requests; it must not be used to pretend that every Google website navigation is the same flow. | [Google Identity, 2021-06-29][G5] |

F3 No public desktop-browser certification/allowlisting application guaranteeing our case was found in these sources. The 2020 article's allowlist reference is a legacy compatibility test that **disables** an allowlist, not an enrollment procedure; do not treat it as an exemption. [Google, 2020-08-28][G1]
F4 OAuth brand/scope verification approves an application's identity/data access, not its embedded browser. Workspace OAuth-client allowlisting is not authorization to override the secure-user-agent policy. [Google brand verification, live][G9] [Google OAuth policy, 2026-08-05][G2]
F5 An official support inquiry is possible, but browser-approval routing is unverified: Google Workspace lists administrator support and issue/community channels; ask for routing to the Google Accounts/Identity browser-compatibility owner. Historical Chromium embedder correspondence shows Google engineers coordinating with the sign-in team, but is not a current approval channel or promise. No inquiry was sent. [Workspace developer support, updated 2026-10-06][G10] [Chromium embedder thread, 2019-04/05][C4]

## What other engines and browsers establish

| Product/path | Evidence and what it does NOT establish |
|---|---|
| Electron-based Min | Its own tracker records the same rejection, mixed success and maintainer-confirmed non-universal results. Changes discussed include content-blocking fixes and identity workarounds, so success reports cannot prove truthful-identity acceptance. This is historical evidence through 2026 comments, not a fresh Min test. [Min #868, opened 2019-12-04; maintainer 2023-09-08/12][E1] |
| Electron apps generally | Electron's maintainers say it is not a web browser and warn about arbitrary remote content. No official general Google-web-session approval was found. Renderer sandbox/context isolation improve safety, not Google approval. [Electron security documentation, live][E2] |
| CEF Chrome style | Current CEF headers distinguish the full Chrome UI/browser layer from Alloy's content layer; Chrome style supports windowed browser hosting, while off-screen/windowless rendering uses Alloy. This is genuine added functionality, not Google Chrome branding or an authentication contract. [CEF runtime API, live source, checked 2026-11-15][C1] |
| CEF sign-in evidence | CEF's maintainer advised expecting Google login not to work in unbranded CEF (2021), and specifically warned that Google blocks embedded services when discussing Chrome runtime (2023). Neither is a current Chrome-style acceptance test. No primary source proving reliable, genuinely identified Chrome-style Google web login was found. [CEF maintainer, 2021-02-01][C2] [CEF maintainer, 2023-10-12][C3] |
| WebView2 | Microsoft documents Google's embedded-webview authentication block, linking the OAuth-endpoint policy; this establishes unsupported embedded OAuth, not that every Google website-session path was tested. Its Edge engine does not extend Edge's full-browser support to WebView2. A replacement would add integration cost without solving the documented policy. [Microsoft documentation, live][M1] |
| Edge | Google itself lists full Edge as a supported browser example; that does not extend to WebView2. This concerns website sign-in, not whether a browser profile uses Google sync. [Google help, live][G3] [Microsoft, live][M1] |
| Brave | Brave documents working Google third-party login flows and explains its extension OAuth option separately from Chrome first-party identity. Its own UA documentation also describes Chrome-compatible UA and selective Brave-brand suppression, so it is not proof for our stricter no-masking requirement. [Brave support, updated 2025-08-29][B1] [Brave detection documentation, edited 2026-05-20][B2] |
| Vivaldi | Its vendor documents default UA/client-hint brand masking and a user option to expose its own brand. “Google works in Vivaldi” therefore does not demonstrate acceptance with an unmasked identity; no controlled unmasked sign-in proof was found. [Vivaldi developer help, live][V1] |
| Arc | The vendor calls desktop Arc a Chromium browser, not Electron/CEF. That architecture statement provides no unmasked Google sign-in guarantee. Its announced desktop sunset is 2026-12-22, so it is not a new integration recommendation. [Arc privacy/security, live][A1] [Arc sunset notice, live; announcement 2026-10-22][A2] |

F7 One stated requirement we demonstrably miss today: the browser "must clearly identify itself in its User-Agent and must not use another browser's User-Agent string" [G1]. `chromeUserAgent()` sends a plain Chrome UA with no own product token (reviewer check of source, 2026-11-15). Fixing it is required honesty, not a known unlock.
F6 The defensible technical line is **browser capability plus Google's trust/policy decision**, not “Blink works” or one missing API. CEF's two real runtime styles have different capabilities, yet the embedded-agent policy still applies; Edge/WebView2 is a documented counterexample to engine equivalence for OAuth authorization, not proof about every website-session path. Google's exact live risk classifier is not published in the cited material. [CEF API][C1] [Google policy, 2026-08-05][G2] [Microsoft, live][M1]

## Honest implementation work worth distinguishing from bypasses

These are genuine features or safety corrections, not established causes of our screenshot. Evidence strength is stated; none is claimed to turn an embedded engine into an approved browser.

| Work we could genuinely do | Evidence it matters / limit |
|---|---|
| Identify Agent Editor as itself and make headers/JS metadata accurately describe implemented engine capabilities; stop unnecessary auth-network rewriting. | Explicit identity/network requirements exist. Applied `agentEditorBrowser.ts:36–44,67–69` currently emits a Chrome-compatible UA without an Agent Editor token and adds client hints in a request hook; consistent Chromium hints alone are not evidence of satisfying Google's own-identity rule. Source inspected 2026-11-15; [Google, 2020-08-28][G1]. No source edit proposed as a login guarantee. |
| Keep JS enabled, HTTPS/security UI, timely security patches, renderer Node isolation and sandboxing; prevent editor/agent injection or automation into the human auth surface. | General safety and Google's criteria support this. Applied `browserView.ts:146–154` already sets nodeIntegration=false/contextIsolation=true/sandbox=true; `browserSession.ts:396–399` still registers a frame preload. This is source inspection, not proof of exposed Node or the rejection trigger. The host still being Electron is not changed by these flags. [Google browser guidance][G1] [Electron security][E2], inspected 2026-11-15. |
| Correct cookie persistence, storage access, same-account popup inheritance, redirects and user-gesture handling. Preserve appropriate privacy controls; fix accidentally blocked required requests. | Real compatibility evidence: Min's maintainer proposed allowing Google's browser-info endpoint in its content blocker, and Brave documents legacy Google login needing third-party-cookie permission. Neither establishes our own root cause or overrides policy. Named `persist:` partitions themselves are Electron storage-selection metadata, not a documented Google rejection criterion. [Min, 2023-09-08][E1] [Brave, 2025-08-29][B1] [Electron session API, live][E3] |
| Implement real FedCM, passkey/WebAuthn, autofill and extension services when product requirements justify them. | Google documents FedCM/browser differences affecting its Sign-in button/One Tap. It does not say adding these unlocks accounts.google.com in an embedder. No evidence found that password storage, a chrome.runtime marker or extension support is a required Google-website-login test. Only implement functioning APIs, never fake window.chrome objects. [Google supported platforms, live][G6] [FedCM migration, live][G7] |

## Options that keep something inside the app

Engineering estimates below are ours (2026-11-15), not measurements or vendor commitments. Policy-dependent options remain conditional; no compatibility test ran.

| Option | What Erik gets; cost and risk | Recommendation / proof gate |
|---|---|---|
| O1 Native CEF Chrome-style host for human tabs, Electron Agents kept separate | Real browser UI/extension infrastructure can be hosted as a native child; not a captured Chrome desktop window. Additional native engine, packaging, focus/DPI, popup/profile lifecycle and security updates. Roughly 1–2 days feasibility after authorization, 3–6 weeks initial integration if viable. Google sign-in remains unsupported/unproven without clarification, regardless of a sample's transient success. [CEF runtime API][C1] [Google policy][G2] | Investigate only after Google clarifies policy eligibility and CEF maintainers confirm technical capability, then a no-editor-build sample test. Not an approved workaround. |
| O2 System-browser OAuth with PKCE and callback into an in-editor Google-data client | Documented consent yields scoped API access; editor could show its own mail/calendar/Drive views or its own authenticated app session. It does not deliver Gmail/Drive/YouTube website cookies to our webviews. Roughly 1–3 days auth proof, weeks for a useful custom data UI plus scope/privacy obligations. It would require ordinary OAuth token management for our own application, not passwords or credentials imported from Chrome; none is authorized or implemented by this research. [Desktop OAuth][G4] [ID tokens][G8] | Legitimate for a changed API-client requirement, not fulfillment of “Google websites signed in inside our browser.” No token-handling implementation authorized here. |
| O3 Build a real full-Chromium browser product with the editor as its UI/workspace | Could place both editor and genuine human browsing in one browser application without grabbing an existing Chrome window. A Chromium fork/product, not merely changing an Electron flag. Months of work and ongoing security-release maintenance; own identity and Google acceptance must be resolved first. This is an architectural inference from [C1], [G1], [G2], not a supported embedding recipe. | Only strategic redesign if Google confirms the intended architecture qualifies. Do not start this to discover later that policy still blocks it. |
| O4 Run the editor as a PWA in a supported real browser | Google's help explicitly suggests PWA migration for affected CEF apps. The browser retains its legitimate web sessions; this changes the editor shell, not an automatic way to insert arbitrary signed-in Google sites as editor panes. Native terminal/files/extensions need redesign. Weeks–months for this editor; no claim of current feasibility. [Google help][G3] | Alternative only if Erik accepts that product change. |

D2 Best next step is confirmation, not another identity experiment. Provide Google/CEF maintainers a diagram of the human-only session boundary, own UA/CH, address/security UI, updates, preload/network hooks and absence of credential/cookie/automation access. Ask Google whether CEF Chrome style is eligible and whether a Windows embedded full-browser approval route exists; ask CEF maintainers about implementation only. The support-to-Accounts routing is an unverified suggestion, not a documented approval process. This is an unsent inquiry proposal, grounded in [G1], [G2], [G10].
D3 Smallest technical test, only if separately authorized: an official current prebuilt cefclient Chrome-style sample with a fresh disposable profile, its genuine identifiable branding verified before authentication, no UA/property spoofing, no request rewrites/preloads, no debugging/automation. Erik manually attempts Google website login, then opens Gmail/Drive, restarts and checks persistence. Compare with a full supported browser as control; record versions/style and outcome, never credentials/cookies. [CEF API][C1] [Google browser requirements][G1]. No download, installation or test occurred here.
D4 Stop at rejection or unclear identity/policy. A passing sample proves one build/account/path only, not production permission or future acceptance. If stock sample cannot express the required honest identity without a build, a no-build proof is unavailable; request a suitable sample first. Integrate only after both the policy and functional gates pass. This is our evidence standard, not a Google certification process.

## Ruled out

- R1 False UA/client hints, hidden automation properties, fabricated Chrome APIs, private cookie-minting endpoints or credential/token/cookie transplant: forbidden by Erik; identity/policy requirements also reject deception. [Google browser guidance][G1] [OAuth policy][G2], checked 2026-11-15.
- R2 “CEF Chrome runtime/WebView2 automatically means approved Google sign-in,” or “add extension/password hooks and it is fixed”: no such assurance found; Microsoft's OAuth-specific counterexample rules out assuming equal acceptance from an equal engine, while Google's broader embedded-sign-in guidance covers the website concern. [C1] [C2] [C3] [M1] [G1].
- R3 OAuth/API verification or a Workspace allowlist as a web-session handoff: these address app grants, not transferring Google's website session to our browser. [G4] [G8] [G9].
- R4 Restoring Chrome-over-the-page as the answer to this request: Erik rejected that architecture in T43. Neither launch/reparenting nor any account access is part of this research.

## Sources (publication/update dates above; all checked 2026-11-15)

[G0]: https://security.googleblog.com/2019/04/better-protection-against-man-in-middle.html?hl=sk
[G1]: https://developers.googleblog.com/guidance-to-developers-affected-by-our-effort-to-block-less-secure-browsers-and-applications/
[G2]: https://developers.google.com/identity/protocols/oauth2/policies#use-secure-browsers
[G3]: https://support.google.com/accounts/answer/7675428?co=GENIE.Platform%3DDesktop&hl=en
[G4]: https://developers.google.com/identity/protocols/oauth2/native-app
[G5]: https://developers.googleblog.com/upcoming-security-changes-to-googles-oauth-20-authorization-endpoint-in-embedded-webviews/
[G6]: https://developers.google.com/identity/siwg/supported-browsers?hl=en
[G7]: https://developers.google.com/identity/gsi/web/guides/fedcm-migration
[G8]: https://developers.google.com/identity/gsi/web/guides/verify-google-id-token
[G9]: https://developers.google.com/identity/verification/authentication-verification
[G10]: https://developers.google.com/workspace/support
[M1]: https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/browser-features#google-authentication
[C1]: https://raw.githubusercontent.com/chromiumembedded/cef/master/include/internal/cef_types_runtime.h
[C2]: https://www.magpcss.org/ceforum/viewtopic.php?f=6&t=18165
[C3]: https://magpcss.org/ceforum/viewtopic.php?f=6&t=19581
[C4]: https://groups.google.com/a/chromium.org/g/embedder-dev/c/STyM5ZNTHMM/m/I6oSJr4iAgAJ
[E1]: https://github.com/minbrowser/min/issues/868
[E2]: https://www.electronjs.org/docs/latest/tutorial/security
[E3]: https://www.electronjs.org/docs/latest/api/session
[B1]: https://support.brave.app/hc/en-us/articles/39200741499277-Allow-Google-login-Third-Parties-and-Extensions
[B2]: https://github.com/brave/brave-browser/wiki/Detecting-Brave-%28for-Websites%29
[V1]: https://help.vivaldi.com/developers/web/vivaldi-user-agent-and-client-hints-user-agent/
[A1]: https://resources.arc.net/hc/en-us/articles/19434846038935-Privacy-Security
[A2]: https://resources.arc.net/hc/en-us/articles/44412972248471-Arc-Sunset-Key-Dates-and-What-to-Expect

[G11]: https://blog.chromium.org/2021/01/limiting-private-api-availability-in.html
