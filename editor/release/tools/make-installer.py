#!/usr/bin/env python3
"""Build the Inno Setup user installer from a staged Agent Editor folder.

  make-installer.py [--stage DIR] [--flavor beta|test] [--version X.Y.Z]

Copies the stage to %LOCALAPPDATA%\\AgentEditorRelease\\<flavor>\\app (never the installed app),
applies the flavor's product.json overrides, adds tools\\inno_updater.exe, runs ISCC.exe.
The "test" flavor has its own name, mutex, data folder and AppId, so it installs and runs
next to the real Agent Editor without touching it.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
VS = Path.home() / "agent-editor/build/work/vscodium/vscode"
ISCC = VS / "node_modules/innosetup/bin/ISCC.exe"

def win(p): return subprocess.check_output(["wslpath", "-w", str(p)], text=True).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=str(Path.home() / "agent-editor/build/stage-source"))
    ap.add_argument("--flavor", default="beta", choices=["beta", "test"])
    ap.add_argument("--version")
    ap.add_argument("--overlay-out", help="compiled bundle folder (out-vscode-min*) that replaces the stage's out/, keeping its workbench.html")
    ap.add_argument("--extensions", help="folder from make-extensions.py; replaces the stage's local.* extensions")
    ap.add_argument("--payload", help="payload tgz from make-payload.py, shipped as resources/app/agent-payload/payload.tgz")
    ap.add_argument("--with-token", action="store_true", help="embed the read-only update token from ~/.config/api-keys/agent-editor-beta.env")
    ap.add_argument("--set", action="append", default=[], help="product.json key=value")
    a = ap.parse_args()
    cfg = json.loads((HERE / "config.json").read_text())
    local = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", "[Environment]::GetFolderPath('LocalApplicationData')"], text=True, cwd="/mnt/c").strip()
    root = Path(subprocess.check_output(["wslpath", local], text=True).strip()) / "AgentEditorRelease" / a.flavor
    app, out = root / "app", root / "out"
    reuse = bool(os.environ.get("AE_REUSE")) and app.exists()   # debugging: skip the 40 s copy
    for d in ((out,) if reuse else (app, out)):
        if d.exists(): shutil.rmtree(d)
    out.mkdir(parents=True)
    print("stage copy:", app, "(reused)" if reuse else "", flush=True)
    if not reuse: subprocess.check_call(["cp", "-r", a.stage, str(app)])

    if a.overlay_out:   # workbench.html stays: package.py baked the renderer scripts into it
        subprocess.check_call(["rsync", "-a", "--exclude=*.map", "--exclude=workbench.html", a.overlay_out.rstrip("/") + "/", str(app / "resources/app/out") + "/"])
    pj = app / "resources/app/product.json"
    product = json.loads(pj.read_text())
    product.update(cfg["flavors"][a.flavor]["product"])
    # The read-only update token never goes on a command line: it is read from Erik's key file.
    keyfile = Path.home() / ".config/api-keys/agent-editor-beta.env"
    if a.with_token:
        token = dict(l.strip().split("=", 1) for l in keyfile.read_text().splitlines() if "=" in l).get("AGENT_EDITOR_UPDATE_TOKEN", "")
        if not token.startswith("github_pat_"): sys.exit(f"{keyfile}: AGENT_EDITOR_UPDATE_TOKEN must be a fine-grained token (github_pat_...)")
        product["updateToken"] = token
    for kv in a.set:
        k, v = kv.split("=", 1); product[k] = int(v) if v.isdigit() else v
    for ext in cfg["flavors"][a.flavor].get("remove_extensions", []):   # test builds must not touch live agent state
        shutil.rmtree(app / "resources/app/extensions" / ext, ignore_errors=True)
    if a.extensions:   # prepared by make-extensions.py; replaces every local.* extension of the stage
        for old in (app / "resources/app/extensions").glob("local.*"): shutil.rmtree(old)
        for ext in Path(a.extensions).iterdir(): shutil.copytree(ext, app / "resources/app/extensions" / ext.name)
    if a.payload:   # the tgz plus the files the setup screen runs or shows before anything is unpacked
        pd = app / "resources/app/agent-payload"; pd.mkdir(exist_ok=True)
        tgz = Path(a.payload); ver = tgz.stem.replace("payload-", "")
        shutil.copy2(tgz, pd / "payload.tgz")
        for f in ("install.sh", "provision-root.sh", "VERSION"): shutil.copy2(tgz.parent / "payload" / ver / f, pd / f)
        shutil.copy2(HERE / "PATCH_NOTES.md", pd / "PATCH_NOTES.md")
    pkgp = app / "resources/app/package.json"
    pkg = json.loads(pkgp.read_text())
    if a.version:
        pkg["version"] = a.version; pkgp.write_text(json.dumps(pkg, indent="\t"))
        product["version"] = a.version
    # The editor checks these files at startup and shows "installation appears to be corrupt" on a
    # mismatch (seen 2026-11-09 after the overlay). Recompute them for whatever out/ now holds.
    import base64
    for name in product.get("checksums", {}):
        digest = hashlib.sha256((app / "resources/app/out" / name).read_bytes()).digest()
        product["checksums"][name] = base64.b64encode(digest).decode().rstrip("=")
    pj.write_text(json.dumps(product, indent="\t"))
    setup_product = out / "product.json"
    setup_product.write_text(json.dumps({**product, "target": "user"}, indent="\t"))

    cache = HERE / ".cache"; cache.mkdir(exist_ok=True)
    upd = cache / "inno_updater.exe"
    if not upd.exists():
        urllib.request.urlretrieve(cfg["inno_updater_url"], upd)
    (app / "tools").mkdir(exist_ok=True)
    shutil.copy(upd, app / "tools/inno_updater.exe")
    shutil.copy(VS / "build/win32/vcruntime140.dll", app / "tools/vcruntime140.dll")

    # ISCC only loads its preprocessor (ISPP.dll, the /D option) from a local Windows folder, not from \\wsl.localhost
    inno = root.parent / "innosetup"
    if not (inno / "ISPP.dll").exists():
        shutil.copytree(ISCC.parent, inno, dirs_exist_ok=True)
    exe = cfg["exe"]
    defs = dict(
        NameLong=product["nameLong"], NameShort=product["nameShort"], DirName=product["win32DirName"],
        Version=pkg["version"], RawVersion=pkg["version"].split("-")[0], Commit=product["commit"],
        NameVersion=product["win32NameVersion"] + " (User)", ExeBasename=exe,
        RegValueName=product["win32RegValueName"], ShellNameShort=product["win32ShellNameShort"],
        AppMutex=product["win32MutexName"], TunnelMutex=product["win32TunnelMutex"],
        TunnelServiceMutex=product["win32TunnelServiceMutex"],
        TunnelApplicationName=product["tunnelApplicationName"], ApplicationName=product["applicationName"],
        Arch="x64", AppId=product["win32x64UserAppId"], IncompatibleTargetAppId=product.get("win32x64AppId", ""),
        AppUserId=product["win32AppUserModelId"], ArchitecturesAllowed="x64", ArchitecturesInstallIn64BitMode="x64",
        SourceDir=win(app), RepoDir=win(VS), OutputDir=win(out), InstallTarget="user",
        ProductJsonRelativePath=r"resources\app\product.json", ProductJsonPath=win(setup_product),
        VersionedResourcesFolder="", Quality=product.get("quality", "stable"),
    )
    name = f"AgentEditorSetup-{a.flavor}-{pkg['version']}"
    cmd = [str(inno / "ISCC.exe"), "/Qp", f"/F{name}"] + [f"/D{k}={v}" for k, v in defs.items()] + [win(VS / "build/win32/code.iss")]
    print("ISCC ...", flush=True)
    proc = subprocess.Popen(cmd, cwd="/mnt/c")
    # Below-normal priority: a full-speed compile starved a low-level keyboard hook on Erik's PC (BUG1).
    subprocess.call(["powershell.exe", "-NoProfile", "-Command",
                     "Start-Sleep 2; Get-Process ISCC -ErrorAction SilentlyContinue | ForEach-Object { $_.PriorityClass = 'BelowNormal' }"], cwd="/mnt/c")
    if proc.wait(): sys.exit(f"ISCC failed: {proc.returncode}")
    setup = out / f"{name}.exe"
    h = hashlib.sha256(setup.read_bytes()).hexdigest()
    (out / "build.json").write_text(json.dumps({"file": setup.name, "sha256": h, "size": setup.stat().st_size,
        "version": pkg["version"], "commit": product["commit"], "flavor": a.flavor}, indent=2))
    print(setup, setup.stat().st_size, h)

if __name__ == "__main__":
    main()
