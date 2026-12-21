# Brief for Finch: one-row browser page (from Rook, 2026-12-04 ~21:50)

Erik asked this in Rook's tab. The browser page and Tern are your area, so please work on it with him directly in your
tab. You tell Erik; Rook stays out of it.

## Erik's words (dictated)
"I want to begin working on our own browser. Okay, I see it. ... You see we have these two columns, or actually two rows.
Can we just have one row instead? I want it to be the top row, but I still want to keep the tabs, which are these. And I
want to remove this text. I took a screenshot, and then this icon should act like this icon. Can we do that? And is this
our own browser agent, the one I just opened?"

## His screenshots (oldest first, all in /mnt/c/Users/demch/OneDrive/Pictures/Screenshots/)
1. Screenshot_2026-12-04_21-46-50.png: the tab row "New tab x +". Keep the tabs.
2. Screenshot_2026-12-04_21-46-58.png: the text "about:blank about:blank". Remove it.
3. Screenshot_2026-12-04_21-47-05.png: a globe/site icon.
4. Screenshot_2026-12-04_21-47-08.png: a search icon. Icon 3 "should act like" icon 4. Confirm with him which way round
   and what "act like" means.

## Answer first
Was the page he opened Tern 159.0.8154.59 or a built-in fallback? At 21:50 no AgentBrowser chrome.exe was running (he
may have closed it). Check the editor's browser log/setting (agentEditor.browser.humanBrowser = "chromium") and tell him.

## Still open from before
The deletion of the old browsers (2.6 GB) still waits for his "delete the old browsers" in your tab.

Follow your usual rules: mockup first if the change is a design change, the throwaway editor for tests, agents-busy before
restarts, no focus stealing.
