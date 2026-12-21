# Tern optimization audit (research helper, 2026-12-15, read-only, names checked against 159.0.8154.59 source)

Baseline (user's running browser, no web tabs): 10 processes, 306 MB working set / 631 MB private (GPU 303 MB
private). PC i7-10750H (AVX2), 15.8 GB RAM, 3.0 GB free. Local State tab_stats: discards_urgent=5 (OS memory
pressure already discards tabs, uncontrolled). Profile folder 1.2 GB: Profile 3 509 MB (Cache 198, Code Cache 163,
Service Worker 72), component_crx_cache 273 MB, SODALanguagePacks 194 MB + SODA 33 MB, WasmTtsEngine 24 MB.
Memory Saver off. Gemini-in-Chrome (Glic) component registered. Stale 159.0.8154.34 tern-ui entries in Secure Preferences.

Ranked:
1. Field-trial testing config ON today (non-Chrome-branded builds apply testing/variations/fieldtrial_testing_config.json,
   variations_field_trial_creator.cc:144). Fix: launch arg --disable-field-trial-config now; GN
   disable_fieldtrial_testing_config=true at next build. Low risk (ungoogled-chromium does it). No rebuild for the flag.
2. Memory Saver: Local State performance_tuning.high_efficiency_mode.state=2, .aggressiveness 0-2, 
   .time_before_discard_in_minutes (default 120). Exceptions: profile pref performance_tuning.tab_discarding.exceptions
   or performance_tuning.force_foreground_priority_for_urls (keep agent tabs). No rebuild. Write while closed.
3. --disable-features=Glic (kGlic default on Windows, chrome_features.cc:541). No rebuild.
4. --disable-features=OptimizationHints,OptimizationTargetPrediction (optimization_guide_features.cc:50,53); delete
   component_crx_cache + SODA folders once while closed (~0.5 GB). NOT --disable-component-update (freezes CRLSet etc).
5. --disable-features=MediaRouter (Cast/mDNS discovery). No rebuild.
6. Energy Saver on battery: performance_tuning.battery_saver_mode.state=2. Agents slower on battery.
7. -march=x86-64-v3 (build/config/win/BUILD.gn:123 "-msse3") + Rust -Ctarget-cpu: 0-3%, drops pre-Haswell CPUs,
   full rebuild. Low priority.
8. PGO (chrome_pgo_phase=2 via checkout_pgo_profiles in tern/build.py:67) and ThinLTO already on. Optional: confirm the
   PGO profile download in a CI log.

Not recommended: --disable-site-isolation-trials (security), --renderer-process-limit, disabling the spare renderer
(slower new tabs for agents), enable_background_mode=false (no gain), --disable-background-networking (stops
extension updates incl. 1Password).

Caution: hidden windows at -32000,-32000 may be treated as occluded and throttled; if agents stall in hidden tabs:
--disable-backgrounding-occluded-windows / --disable-renderer-backgrounding / --disable-background-timer-throttling (CPU cost).
Disk: three chrome.dll.old-* + locales.old-20261214-210225 in the install folder; Profile 4 7.9 MB.
Launch args live in ChromeHost.cs LaunchArgs (~line 232).
