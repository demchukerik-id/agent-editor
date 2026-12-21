# RQ8: Load measurement, tab hygiene and concurrency limit

Owner: Codex, actual pane %17. Researched 2026-10-25 America/Vancouver.
Research only. No load test, browser launch, discard, cleanup or bridge code
change was performed. G8 and G9 have not passed.

## Current evidence and confidence

A read-only PowerShell snapshot during this research returned:

```json
{
  "PhysicalRAMGiB": 15.79,
  "AvailableGiB": 0.93,
  "LogicalProcessors": 12,
  "ChromeProcessCount": 24,
  "BridgeBrowser": []
}
```

Source: `Get-CimInstance Win32_OperatingSystem` (`FreePhysicalMemory`),
`Win32_ComputerSystem` (`TotalPhysicalMemory`, `NumberOfLogicalProcessors`),
and `Win32_Process -Filter "Name = 'chrome.exe'"`. BridgeBrowser selects
command lines containing `chrome-debug` without `--type=` and only outputs
PID and flag-presence booleans. No passwords or page contents were read.
The query ran around 19:44 PDT on 2026-10-25 (02:44 UTC on 2026-10-26).

Confidence high for this snapshot, low for predicting a later workload.
`FreePhysicalMemory` is an available-memory reading, not a sum of process
allocations. The absence of a matching bridge root is corroborated by the
CDP probe finding no endpoint using `scripts/_panel_cdp.py:30`. Its subsequent
target-list attempt failed because the resolved host was empty. This is not
a live per-panel benchmark. Chrome's stated ~2.8 GB in CONTEXT is user
context, not a measurement collected here.

**Recommendation: admit no additional benchmark panels at this snapshot.
A supported positive concurrency maximum is unknown until fresh headroom
and staged live measurements exist. Ten is a target, not an established
safe setting.**

## Findings and sources

| Code | Finding | Source and confidence |
| --- | --- | --- |
| F8.1 | Chrome Task Manager separates OS memory footprint from live JavaScript heap. Heap alone misses DOM and other native allocations. Use task labels and process IDs to understand panel/subframe attribution. | [Chrome memory guide](https://developer.chrome.com/docs/devtools/memory-problems). High. |
| F8.2 | A process working set includes shared pages. Summing working sets over Chrome processes can count shared pages repeatedly. Record private resident memory and private committed bytes separately, plus system available memory. | [Microsoft working sets](https://learn.microsoft.com/en-us/windows/win32/procthread/process-working-set), [process performance counters](https://learn.microsoft.com/en-us/previous-versions/aa394323(v=vs.85)). High. |
| F8.3 | A panel, its cic iframe and task website tabs are not guaranteed to have one dedicated process per agent. Total bridge-process growth across batches is the primary capacity measurement. Per-task rows are diagnostic, with process IDs deduplicated. | Local iframe targeting: `daemon/cdp_daemon.py:558`. Task Manager guide above. High that mapping must be measured, unverified mapping on this installation. |
| F8.4 | `chrome.tabs.discard(tabId)` unloads an inactive tab and reloads it on activation. It can fail, and cannot discard an active or already discarded target. `autoDiscardable` controls automatic eligibility. Frozen state is distinct and version-dependent. | [Tabs API](https://developer.chrome.com/docs/extensions/reference/api/tabs), Tab, discard and update. High. |
| F8.5 | Memory Saver deactivates inactive tabs and has a site exclusion list. That can help idle website tabs but can also disturb agent state or trigger reloads. Do not disable Memory Saver globally as a default. | [Chrome performance settings](https://support.google.com/chrome/answer/12929150?hl=en). High for behavior, impact on cic panels unverified. |
| F8.6 | Frozen pages suspend eligible tasks, and discarded pages lose their live document. Neither is compatible with assuming continuous browser-side execution. A collapsed tab group is not evidence of reclaimed RAM. | [Page lifecycle](https://developer.chrome.com/docs/web-platform/page-lifecycle-api). High for lifecycle, group savings unverified. |
| F8.7 | The bridge daemon defaults to three concurrent dispatches. Open panels, in-flight bridge workers and actual browser tasks are separate counts. | `daemon/cdp_daemon.py:40`, `:1203`, `:1242`. High for defaults. |

## Proposed measurement method

- A8.1: Sample Windows every two seconds from one resident PowerShell
  process during a bounded test, rather than spawning PowerShell once per
  panel per sample. Record timestamp, system available RAM, commit usage and
  limit, total CPU, and paging indicators. Record PID, creation time, private
  working set, private bytes and cumulative CPU for Chrome. Collect the
  bridge browser root and recursive descendants, including GPU and utility
  processes. Child command lines may lack the user-data-dir, so filtering
  every child by `chrome-debug` would undercount. Track process churn and
  keep unrelated Chrome separate. Do not save full command lines.
- A8.2: For process counters use `Win32_PerfFormattedData_PerfProc_Process`
  (`IDProcess`, `WorkingSetPrivate`, `PrivateBytes`) or equivalent Windows
  APIs. Normalize CPU from cumulative CPU-time deltas:
  `100 * sum(delta CPU seconds) / (elapsed seconds * 12)` on this snapshot.
  Use the current logical CPU count at test time. CPU-time deltas avoid
  treating a lifetime total or a per-core counter as whole-PC utilization.
  Match PID plus creation time to handle reuse. Microsoft documents that
  rate counters need more than one sample: [WMI performance monitoring](https://learn.microsoft.com/en-us/windows/win32/wmisdk/wmi-tasks--performance-monitoring).
- A8.3: Establish a five-minute baseline with the user's normal applications
  running, then record 1, 2, 3, 5, 8 and 10 active agents only while earlier
  stages pass. Each stage gets two minutes to settle, ten minutes of
  representative read-only activity, and five minutes idle. Measure panel
  shells separately from their website tabs, then measure their combined
  cost. Include lightweight pages and the actual heavier target services.
  Keep login state, site workload, tab count, visibility and launcher flags
  comparable. Repeat the baseline after teardown to expose unrelated drift.
- A8.4: Use Chrome Task Manager once per stage to attribute host panel,
  claude.ai subframe, site renderer, extension worker and GPU rows to PIDs.
  Do not sum duplicate PID rows. Record aggregate bridge-private-memory
  growth and system available-memory drop rather than claiming an exact
  independent cost for every panel. Avoid heap snapshots, continuous
  screenshots or tracing during ordinary samples because they change load.
- A8.5: Record submit, acceptance, first progress, completion and terminal
  delivery times, peak and p95 RAM/CPU, tab reloads/discards, errors and focus
  changes. For more than three in-flight bridge dispatches, record the
  actual configured daemon worker limit. Otherwise queued submissions could
  falsely appear to demonstrate ten concurrent tasks. Changing the worker
  limit or restarting the daemon belongs to the approved test phase.

## Proposed resource gate, not a validated limit

D8.1: Use a provisional reserve of 3 GiB available system RAM and at least
20% commit-limit headroom. Stop escalation if either is breached, if sustained
total CPU exceeds 70% for 30 seconds, or if sustained paging coincides with
visible stalls. A single process page fault counter is not proof of disk
paging. These are conservative engineering test thresholds, not Chrome or
Anthropic requirements. The user's interactive use can require more reserve.

D8.2: Estimate only an upper candidate count from the measured worst
increment per agent at the relevant workload. If `A0` is baseline available
GiB and `m` is the largest observed per-agent memory increment, the candidate
is at most `floor((A0 - 3) / m)`, bounded to 0–10. Use both observed available
memory loss and private-memory growth to assess uncertainty. This formula
does not approve that count because GPU sharing, process reuse and heavy
websites can make scaling nonlinear. CPU, latency and visibility can impose
a smaller limit. With `A0 = 0.93`, the provisional admission result is zero,
regardless of the unknown `m`.

D8.3: The supported maximum is the highest actual tested count satisfying
resource gates and all task/delivery checks in three consecutive runs, then
independently rerun by the Claude partner. Publish the tested workload and
visibility arrangement with the number. Do not extrapolate a one-panel
measurement directly to ten or claim ten active tasks from ten open panels.

## Tab hygiene recommendation and rejected options

- D8.4: Start with a proposed soft limit of three website tabs per agent,
  plus its host tab, and a limit of five before pausing further tab creation
  to reuse or finish existing pages. These are trial policy values, not
  Chrome limits or measured optima. Legitimate tasks needing more tabs must
  be tested. At ten agents even this is up to forty tabs, so the global
  resource gate takes precedence over individual caps.
- D8.5: The agent closes task-owned completed pages once their information
  is no longer needed. At a confirmed idle boundary it may discard an
  inactive, reload-safe owned website tab after a proposed five-minute idle
  interval. Never discard a panel host, current task page, unsaved form,
  download/upload, permission/login flow or another agent's page. An inactive
  browser tab is not necessarily idle work. Explicit discard must not be
  assumed safe merely because automatic discard would skip a form.
- D8.6: Protect known active host/task tabs from automatic discard only
  while needed, and restore their prior `autoDiscardable` values at task
  boundaries. This does not guarantee the cic iframe cannot be frozen or
  discarded and requires a live test. Prefer precise active ownership over
  adding every worked-on domain permanently to Memory Saver exclusions.
- R8.1: Reject sweeping all ungrouped or stray-looking tabs. Group membership
  alone does not establish ownership, especially after a user moves tabs.
  Close only explicit task-owned IDs with current ownership checks. Lost
  identity, browser restart or uncertain ownership means leave the tab.
- R8.2: Reject regular discarding while the agent is answering. It can destroy
  tool state, reload a page, and invalidate the comparison. Restoring state
  and readmission are part of the test, not assumptions.
- R8.3: Reject global background-throttling removal, global Memory Saver
  disablement and periodic high-frequency DOM probes as default load fixes.
  Each can increase PC load or invalidate measurements. Follow RQ7's
  isolated failure investigation before changing flags.

## Exact proof tests, after plan approval

T8.1: Repeat the read-only snapshot and establish the A8.3 baseline. If
available memory is still below 3 GiB, stop and report the resource gate
without killing applications. The user decides which applications to close.

T8.2: Run the staged count matrix under the successful RQ7 visibility
configuration. Use identical task families and fixed tab budgets. Every
panel must accept its task, show genuine overlapping progress, produce the
correct result in its own terminal pane and finish without manual activation,
reload or unrelated focus changes. Use the single-agent control as latency
reference. Treat greater than 2x control median execution time at a stage
as a reason to investigate, not an automatic claim that RAM caused it.

T8.3: At a passing count, compare hygiene off versus on with the same
sequence and page inventory. Measure aggregate memory and available RAM
for 60 seconds before and after discard/close, with a two-minute settling
period. Confirm the exact intended IDs became `discarded: true` or were
closed, excluded IDs remained intact, and a discarded page reactivates and
can be read correctly. Report measured savings even if zero. Include
reactivation CPU/latency, not only the idle benefit.

T8.4: Exercise a task-owned completed tab, unsaved form, active download,
permission wall, another agent's tab, a user-moved tab and a browser restart.
Verify only confirmed eligible owned pages are reclaimed and caps pause or
reuse pages instead of deleting necessary work. Use staged public fixtures
or test accounts, with no real irreversible action. Repeat after idle time
longer than five minutes to include background/lifecycle effects.

T8.5: Record every stage's numerical outcome in LOG.md, three consecutive
passing runs and the partner's rerun. Record site navigation observations
in OBSERVATIONS.md during actual site tests. This research had no browser
site test and therefore produces no invented navigation observations.

**Result: reproducible measurement and hygiene tests are specified. Per-panel
RAM, hygiene savings and a positive safe concurrency maximum remain
unverified.**
