# Building Chromium for Windows x64 on free GitHub Actions

Research date 2026-11-18. Worked example: ungoogled-chromium-windows (UCW), https://github.com/ungoogled-software/ungoogled-chromium-windows
All numbers below were read from the repo files and from run `43476895250` (build-x64, tag `157.0.8103.78-1.1`) through `gh api`, unless a web source is given.

## F1 Job chain and carried state
- `.github/workflows/build-x64.yml` calls `reusable-build.yml`: 16 identical jobs `build-1`..`build-16` on `windows-2022`, chained with `needs:`, plus `complete` (ubuntu) that fails if `build-16` did not report `finished=true`. `publish-release.yml` (workflow_run) downloads the `chromium` artifact and creates the release.
- Each job runs `.github/actions/stage/index.js` -> `python build.py --ci -j 2`. build.py runs ninja with `timeout=3.5*60*60` (3.5 h). On timeout it sends Ctrl+C, exits 124, and the stage zips `build\src` (`7z a -tzip -mx=3`) and uploads it as artifact `build-artifact` (retention 4 days, compressionLevel 0). The next job downloads it, extracts it to `C:\ungoogled-chromium-windows\build`, and build.py skips every step whose output already exists (`--ci` checks for BUILD.gn, out/Default, gn.exe, bindgen, crubit).
- Carried state in the measured run: 1,278,890 files, 37 GiB uncompressed, 14.4 GB zip (artifact listed at 16.1 GB). Per stage overhead: download 2.7 min, extract 38 min, zip 12 min, upload a few min, about 55 min of each ~4.5 h job.
- Ninja graph: 41,201 steps left at stage 2. Stage 2 built 5,353 of them with `-j 2` on the 4 vCPU / 16 GB runner.
- Run `43476895250`: 9 compile stages (build-1..8 hit the timeout at ~4.5 h each, build-9 finished in 2 h 40 m), build-10..16 were no-ops of ~3 min. Wall time **39 h 40 m** for x64 (x86 31 h 52 m, arm64 54 h 6 m). Final package artifact 334 MB.
- build-1 timeline: clone source 17:56-18:27 (31 min, incl. `gclient sync` 7 min and PGO profile download), toolchain downloads 1 min, patches, gn, then ninja.

## F2 Runner disk
- Docs guarantee only 14 GB SSD for the standard Windows runner (public repo: 4 CPU, 16 GB RAM): https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- Measured on windows-2022 (image 20260927): C: 255 GiB NTFS with 80-83 GiB free; D: 150 or 220 GiB, about 147 GiB free, holds the workspace and runner temp. windows-2025 has no D: and only 29-32 GiB free on C:: https://github.com/marcpems/windows-runner-filesystems , https://github.com/actions/runner-images/issues/12609
- UCW frees nothing. It copies the repo to `C:\ungoogled-chromium-windows` and builds there. Peak on C: is about 37 GiB tree + 14 GB zip + output, which fits the ~80 GiB. Pin `windows-2022`, not `windows-latest`. Putting the tree on D: gives more headroom.

## F3 Source and toolchain
- CI does NOT use the tarball. build.py has `--tarball` but the stage action does not pass it, so it uses `ungoogled-chromium/utils/clone.py`: `git clone -b <version> --depth=2` of chromium/src, pinned depot_tools (`--depth=1`), then `gclient sync -f -D -R --no-history --nohooks`, then generates LASTCHANGE etc. and prunes binaries.
- Official tarballs exist: `https://commondatastorage.googleapis.com/chromium-browser-official/chromium-<ver>.tar.xz` (4.51 GB for 157.0.8103.78) and `chromium-<ver>-lite.tar.xz` (2.08 GB). With the tarball path build.py adds `chrome_pgo_phase=0` (no PGO profiles in it).
- Toolchain (`downloads.ini`): LLVM 23.1.0 from GitHub releases (not Google's clang), Rust nightly 2026-09-09 + rustc-dev (to build Crubit), Ninja 1.12.1, Node 24.12.0, Go 1.25.0, PortableGit, gperf/bison, esbuild, tsgo 7.0.2, DirectX/WebAuthn headers. Visual Studio is the preinstalled VS 2022 on the image (`vswhere`, `DEPOT_TOOLS_WIN_TOOLCHAIN=0`). Windows SDK 10.0.28000.0 is installed by `.github/actions/prepare` from `winsdksetup.exe`.

## F4 Build flags
`flags.windows.gn`: `is_official_build=true is_debug=false is_component_build=false symbol_level=0 blink_symbol_level=0 v8_symbol_level=0 dcheck_always_on=false chrome_pgo_phase=2 enable_swiftshader=false proprietary_codecs=true ffmpeg_branding="Chrome" enable_rust=true target_cpu="x64"`.
Shared `ungoogled-chromium/flags.gn` adds `enable_remoting=false enable_reporting=false enable_mdns=false enable_service_discovery=false exclude_unwind_tables=true treat_warnings_as_errors=false clang_use_chrome_plugins=false`. NaCl no longer exists in current Chromium. is_official_build turns on ThinLTO/PGO, which makes it slower to build, not faster. Targets: `chrome chromedriver mini_installer`.

## F5 Version tracking
- UCW pins the version in the submodule file `ungoogled-chromium/chromium_version.txt` (157.0.8103.78) plus `revision.txt` (1). A release is a git tag `<version>-<revision>.<n>` that triggers the build.
- Current stable: `https://chromiumdash.appspot.com/fetch_releases?channel=Stable&platform=Windows&num=1` -> `version` (158.0.8127.37 today, so UCW is one milestone behind).

## F6 GitHub limits
Source: https://docs.github.com/en/actions/reference/limits
- 6 h per job (UCW stops ninja at 3.5 h to leave time for zip/upload). 35 days per workflow run. 256 jobs per matrix.
- 20 concurrent jobs on Free. A chain uses 1 runner at a time, so x64/x86/arm can run side by side.
- Cache 10 GB per repo: too small for the 14 GB state, which is why artifacts are used.
- Artifact storage is free for public repos; retention 1-90 days (UCW uses 4). No per-artifact size cap hit at 16 GB.
- Release assets max 2 GiB per file (UCW package 334 MB).

## F7 Other projects
- Helium (imputnet/helium-windows): forked the same 16-stage design (`build-stage.yml`), but runs on paid Depot runners `depot-windows-2025-64`; run `44121186506` finished x64 in 1 h 33 m in one stage.
- Cromite (uazo/cromite): `build_cromite.yaml` uses `runs-on: ${{ inputs.type }}`, self-hosted runners in Docker; its Windows build is not on free hosted runners.
- Thorium (Alex313031/thorium) and Supermium (win32ss/supermium): Actions only for packaging/tests; binaries are built on the maintainers' own machines.
- UCW is the only active project found that builds full Windows Chromium on free hosted runners.

## Summary
- Free Actions works only with the staged-artifact trick: ~9 chained 4.5 h jobs, 37 GiB state carried as a 14 GB artifact, ~40 h wall time per x64 build.
- Copy UCW's `reusable-build.yml` + `stage` action + `build.py --ci` resume logic, pin `windows-2022`, and drop UCW's patches for our branding patches.
