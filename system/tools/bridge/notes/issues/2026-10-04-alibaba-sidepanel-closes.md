# Side panel closes after task starts on alibaba.com

## Symptom
```
[browser-bridge /br77 → %24] closed
[browser-bridge /br79 → %24] closed
```
Then /tmp/cdp.log: "iter#N: side panel target gone, retrying" repeating.

## Where seen
Pane %24, 2026-10-04 ~00:10. 2 of 2 tries on alibaba.com. Same flow on aliexpress.com (tab 1635170849, /br78) kept working.

## Evidence
- Repro: `browser-bridge open-panel --url https://www.alibaba.com` then `browser-bridge message <tab> "<sourcing task>"`.
- Tabs: 1635170846 (/br77, first send got HTTP 400 unknown panel after close), 1635170854 (/br79, task id 511864c2b7214cafb5baa2cf8a0cf08a).
```
SHORT  NAME                     TAB_ID       PAGE_TITLE
/br79  Claude                   1635170854   
/br78  ⌛Claude                  1635170849   
/br76  ✅Claude                  1635170806   

6494:[cdp-daemon] START id=511864c2b7214cafb5baa2cf8a0cf08a tab=1635170854 from=%24 text="I'm pricing parts for an electronics prototype and want real"
6495:[cdp-daemon] dispatch: using chat iframe https://claude.ai/cic/new?surface=cic_sidepanel inside panel tab 1635170854
6500:[cdp-daemon] screenshots: dir=/tmp/bridge-screenshots/1635170854, baseline tabs=10 (port=9334)
[cdp-daemon] screenshots: dir=/tmp/bridge-screenshots/1635170854, baseline tabs=10 (port=9334)
[cdp-daemon]   owned tabs += 1 (now 1)
[cdp-daemon] iter#33: len=156 differs=True final=False stable_for=1.0s
[cdp-daemon] iter#1: len=0 differs=False final=False stable_for=0.0s
[cdp-daemon] iter#34: len=154 differs=True final=False stable_for=0.0s
[cdp-daemon] iter#2: len=0 differs=False final=False stable_for=1.0s
[cdp-daemon] iter#35: len=154 differs=True final=False stable_for=1.0s
[cdp-daemon]   step-trace read failed: CDP client not connected
[cdp-daemon] iter#3: len=0 differs=False final=False stable_for=2.0s
[cdp-daemon] iter#4: side panel target gone, retrying
[cdp-daemon] iter#36: len=159 differs=True final=False stable_for=0.0s
[cdp-daemon] iter#37: len=159 differs=True final=False stable_for=1.0s
[cdp-daemon] iter#5: side panel target gone, retrying
[cdp-daemon] iter#38: len=209 differs=True final=False stable_for=0.0s

[cdp-daemon] iter#86: side panel target gone, retrying
[cdp-daemon] iter#136: len=291 differs=True final=False stable_for=1.0s
[cdp-daemon] iter#87: side panel target gone, retrying
[cdp-daemon]   snapshot #11 (001200-11.png) url=https://www.aliexpress.com/item/1005009367219178.html
[cdp-daemon] iter#88: side panel target gone, retrying
[cdp-daemon] iter#137: len=291 differs=True final=False stable_for=3.0s
[cdp-daemon] iter#89: side panel target gone, retrying
[cdp-daemon] iter#138: len=291 differs=True final=False stable_for=4.0s
[cdp-daemon]   snapshot #12 (001203-12.png) url=https://www.aliexpress.com/item/32870258500.html
[cdp-daemon] iter#90: side panel target gone, retrying
[cdp-daemon] iter#139: len=291 differs=True final=False stable_for=5.8s
[cdp-daemon] iter#91: side panel target gone, retrying
[cdp-daemon] iter#140 timings: target=0.00s connect=0.00s runen=0.00s eval=0.00s close=0.00s
[cdp-daemon] iter#140: len=281 differs=True final=False stable_for=0.0s
[cdp-daemon] iter#92: side panel target gone, retrying
[cdp-daemon] iter#141: len=281 differs=True final=False stable_for=1.0s
[cdp-daemon] iter#142: len=281 differs=True final=False stable_for=1.3s
[cdp-daemon] iter#93: side panel target gone, retrying
[cdp-daemon] iter#143: len=281 differs=True final=False stable_for=2.4s
[cdp-daemon] iter#94: side panel target gone, retrying
[cdp-daemon] iter#144: len=281 differs=True final=False stable_for=3.4s
[cdp-daemon] iter#95: side panel target gone, retrying
[cdp-daemon] iter#145 timings: target=0.02s connect=0.03s runen=0.00s eval=0.00s close=0.65s
[cdp-daemon] iter#145: len=281 differs=True final=False stable_for=4.4s
[cdp-daemon] iter#96: side panel target gone, retrying
[cdp-daemon] iter#146: len=281 differs=True final=False stable_for=5.4s
[cdp-daemon] iter#97: side panel target gone, retrying
[cdp-daemon] iter#147: len=281 differs=True final=False stable_for=6.5s
[cdp-daemon] iter#148: len=281 differs=True final=False stable_for=6.8s
[cdp-daemon] iter#98: side panel target gone, retrying

sidepanel.html?tabId=1635170849
```

## Expected behavior
Panel stays open while the agent navigates Alibaba and the reply comes back to %24.

## Related patch-notes items
Unknown, check patch-notes for side-panel-target-gone / navigation handling.

Status: open

## Update 2026-10-04
Task on tab 1635170854 (/br79) ended with:
```
[browser-bridge tab:1635170854 → %24] error: timeout after 1800s (last_len=0, baseline_len=0)
```
No reply text ever arrived, which fits the side panel closing a few seconds after the task started. Fixer pane %7 did not exist at filing time, so this ticket has not been handed off.
