// Run with Windows node.exe. Drives a headless Windows Chrome (real GPU) over CDP, no dependencies.
//   node cdp.mjs stills <WxH> <outdir> <t...>        fixed-time stills at dim=1
//   node cdp.mjs perf <WxH> <seconds> [query]        live run: JS ms/frame, GPU ms/frame, fps, Chrome CPU
//   node cdp.mjs eval <WxH> <query> <js>             evaluate an expression after load
import { spawn } from "child_process";
import fs from "fs"; import os from "os"; import path from "path"; import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
const [mode, size, a1, ...rest] = process.argv.slice(2);
const [W, H] = size.split("x").map(Number);
const chrome = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const prof = path.join(os.tmpdir(), "photon-bh-chrome");
const cp = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${prof}`, "--ignore-gpu-blocklist", "--enable-gpu",
  "--use-angle=d3d11", "--no-first-run", `--window-size=${W},${H}`, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const portFile = path.join(prof, "DevToolsActivePort");
try { fs.rmSync(portFile); } catch {}
cp.stderr.on("data", () => {});
let wsUrl = null;
for (let i = 0; i < 150 && !wsUrl; i++) { await new Promise((r) => setTimeout(r, 100)); try { const [port, p2] = fs.readFileSync(portFile, "utf8").trim().split("\n"); if (p2) wsUrl = `ws://127.0.0.1:${port}${p2}`; } catch {} }
if (!wsUrl) throw new Error("no devtools url");
const ws = new WebSocket(wsUrl); await new Promise((r) => (ws.onopen = r));
let id = 0; const pend = new Map(); const handlers = [];
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else handlers.forEach((h) => h(m)); };
const send = (method, params = {}, sessionId) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); }).then((m) => { if (m.error) throw new Error(method + ": " + m.error.message); return m.result; });
const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId: s } = await send("Target.attachToTarget", { targetId, flatten: true });
handlers.push((m) => { if (m.method === "Runtime.consoleAPICalled") console.log("console:", m.params.args.map((a) => a.value ?? a.description).join(" ")); if (m.method === "Runtime.exceptionThrown") console.log("exception:", m.params.exceptionDetails.exception?.description); });
await send("Runtime.enable", {}, s); await send("Page.enable", {}, s);
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false }, s);
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }, s); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const url = (q) => "file:///" + path.join(here, "index.html").replace(/\\/g, "/") + "?" + q;
const load = async (q) => { await send("Page.navigate", { url: url(q) }, s); for (let i = 0; i < 100 && !(await ev("window.__ok !== undefined ? 1 : 0")); i++) await new Promise((r) => setTimeout(r, 100)); await ev("window.__bh && __bh.ready ? __bh.ready.then(() => 1) : 1"); };
try {
  if (mode === "stills") {
    await load(`dim=1&time=${rest[0]}`);
    console.log("mounted", await ev("window.__ok"), "NP", await ev("window.__bh && __bh.stats().NP"), "gl", await ev("(()=>{const g=document.querySelector('canvas').getContext('webgl2');const e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'?'})()"));
    fs.mkdirSync(a1, { recursive: true });
    for (const t of rest) {
      const ms = await ev(`(()=>{__bh.pause();const a=performance.now();__bh.renderAt(${t});document.querySelector('canvas').getContext('webgl2').finish();return performance.now()-a})()`);
      const { data } = await send("Page.captureScreenshot", { format: "png" }, s);
      fs.writeFileSync(path.join(a1, `t${Number(t).toFixed(2).padStart(5, "0")}.png`), Buffer.from(data, "base64"));
      console.log("t", t, "first render", ms.toFixed(1), "ms");
    }
  } else if (mode === "perf") {
    const secs = Number(a1); await load(rest[0] || "");
    await ev(`__bh.stats(${!process.env.NOTIMER}), 1`);
    const m0 = await send("Performance.enable", {}, s).then(() => send("Performance.getMetrics", {}, s));
    const t0 = Date.now(); await new Promise((r) => setTimeout(r, secs * 1000));
    const m1 = await send("Performance.getMetrics", {}, s);
    const st = await ev("__bh.stats()");
    const g = (m, k) => m.metrics.find((x) => x.name === k)?.value ?? 0;
    const g2 = st.gpuMs.slice().sort((a, b) => a - b);
    const wall = (Date.now() - t0) / 1000;
    console.log(JSON.stringify({ W: st.W, H: st.H, NP: st.NP, fps: +(st.frames / wall).toFixed(1), jsMsPerFrame: +(st.cpuMs / st.frames).toFixed(3),
      gpuMsMedian: +(g2[g2.length >> 1] || 0).toFixed(3), gpuMsP90: +(g2[Math.floor(g2.length * 0.9)] || 0).toFixed(3), gpuSamples: g2.length,
      rendererTaskPct: +(100 * (g(m1, "TaskDuration") - g(m0, "TaskDuration")) / wall).toFixed(2), scriptPct: +(100 * (g(m1, "ScriptDuration") - g(m0, "ScriptDuration")) / wall).toFixed(2) }));
  } else if (mode === "checks") {
    const res = {}, frames = async () => { const a = await ev("__bh.stats().frames"); await new Promise((r) => setTimeout(r, 1000)); return (await ev("__bh.stats().frames")) - a; };
    await load("dim=1");
    // B5 seam: mean pixel change across the loop seam vs between two ordinary neighbouring frames
    res.seam = await ev(`(()=>{const c=document.querySelector('canvas'),g=c.getContext('webgl2');__bh.pause();
      const px=(t)=>{__bh.renderAt(t);const a=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,a);return a;};
      const d=(a,b)=>{let s=0;for(let i=0;i<a.length;i+=4)s+=Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2]);return +(s/(a.length/4)/3).toFixed(3);};
      const f=[29.9,29.9333,29.9667,0,0.0333,0.0667].map(px);return {before:d(f[0],f[1]),beforeSeam:d(f[1],f[2]),seam:d(f[2],f[3]),after:d(f[3],f[4]),after2:d(f[4],f[5])};})()`);
    // B4 zero cost when hidden: no frames while the tab is hidden or the canvas is off screen
    await ev("__bh.resume(), 1"); res.framesVisible = await frames();
    await ev("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true}); document.dispatchEvent(new Event('visibilitychange')); 1");
    await new Promise((r) => setTimeout(r, 300)); res.framesHidden = await frames();
    await ev("delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); 1");
    await new Promise((r) => setTimeout(r, 300)); res.framesBack = await frames();
    await ev("document.getElementById('bg').style.display='none', 1"); await new Promise((r) => setTimeout(r, 300)); res.framesOffscreen = await frames();
    await ev("document.getElementById('bg').style.display='', 1"); await new Promise((r) => setTimeout(r, 300)); res.framesOnscreenAgain = await frames();
    // B6 resize: 10 sizes, one canvas, matches last size, heap stable
    const heap0 = await ev("performance.memory.usedJSHeapSize");
    for (const [w, h] of [[1600, 900], [1280, 720], [2560, 1400], [800, 600], [1920, 1080], [1000, 1000], [3000, 1200], [1366, 768], [1700, 1000], [1920, 1080]]) {
      await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: false }, s); await new Promise((r) => setTimeout(r, 450));
    }
    await new Promise((r) => setTimeout(r, 600));
    res.resize = await ev("({canvases:document.querySelectorAll('canvas').length, W:__bh.stats().W, H:__bh.stats().H, NP:__bh.stats().NP, lost:document.querySelector('canvas').getContext('webgl2').isContextLost()})");
    res.resize.heapDeltaMB = +(((await ev("performance.memory.usedJSHeapSize")) - heap0) / 1e6).toFixed(2);
    // B11 remount: mount/dispose 5x, every disposed context is released
    res.remount = await ev(`(()=>{__bh.dispose();const el=document.getElementById('bg');const out=[];for(let i=0;i<5;i++){const h=BlackholeBg.mount(el,{dim:1});const g=h.canvas.getContext('webgl2');h.dispose();out.push(g.isContextLost()&&!h.canvas.isConnected);}return {allReleased:out.every(Boolean),canvasesLeft:document.querySelectorAll('canvas').length};})()`);
    // B10 no WebGL2: mount returns null, adds nothing, throws nothing
    res.noWebgl = await ev(`(()=>{const o=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){return t==='webgl2'?null:o.call(this,t,...a)};
      let r;try{const h=BlackholeBg.mount(document.getElementById('bg'));r={handle:h,canvases:document.querySelectorAll('canvas').length,threw:false};}catch(e){r={threw:String(e)}}HTMLCanvasElement.prototype.getContext=o;return r;})()`);
    console.log(JSON.stringify(res, null, 1));
  } else if (mode === "zoom") { // zoomshots <outdir> <t> <x> <y> <factor...>: zoom step by step toward (x,y) at fixed t
    const [t, x, y, ...fs_] = rest; await load(`dim=1&time=${t}`); fs.mkdirSync(a1, { recursive: true });
    for (const [i, f] of fs_.entries()) {
      const z = await ev(`(()=>{__bh.pause();__bh.zoomAt(${f},${x},${y});__bh.renderAt(${t});return __bh.zoom()})()`);
      const { data } = await send("Page.captureScreenshot", { format: "png" }, s);
      fs.writeFileSync(path.join(a1, `z${i}.png`), Buffer.from(data, "base64")); console.log("zoom", z);
    }
  } else if (mode === "wheel") { // real input: Alt + wheel events at (x,y) in a live run, then capture
    const [x, y, n] = rest.map(Number); await load("dim=1"); await new Promise((r) => setTimeout(r, 500));
    for (let i = 0; i < n; i++) { await send("Input.dispatchMouseEvent", { type: "mouseWheel", x, y, deltaX: 0, deltaY: -120, modifiers: 1 }, s); await new Promise((r) => setTimeout(r, 60)); }
    await new Promise((r) => setTimeout(r, 800));
    const { data } = await send("Page.captureScreenshot", { format: "png" }, s);
    fs.writeFileSync(a1, Buffer.from(data, "base64")); console.log("zoom after wheel", await ev("__bh.zoom()"));
  } else if (mode === "shot") { // live run (no fixed time): capture <ms> after ready
    await load("dim=1"); await new Promise((r) => setTimeout(r, Number(rest[0] || 300)));
    const { data } = await send("Page.captureScreenshot", { format: "png" }, s);
    fs.writeFileSync(a1, Buffer.from(data, "base64")); console.log("shot", a1, "frames", await ev("__bh.stats().frames"));
  } else if (mode === "eval") {
    await load(a1); console.log(JSON.stringify(await ev(rest.join(" "))));
  }
} finally { ws.close(); cp.kill(); }
process.exit(0);
