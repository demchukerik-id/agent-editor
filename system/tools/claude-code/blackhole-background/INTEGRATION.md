# Integrating blackhole-bg.js into the Agent Canvas

File: `blackhole-bg.js` (85 KB, no dependencies). Defines `window.BlackholeBg.mount(el, opts)`; returns a handle or `null` when WebGL2 is missing (then nothing is added and the normal wallpaper stays).

1. Load it like `agent-canvas.js`: copy beside it and add a `<script src>` in workbench.html.
2. In `agentCanvas.ts` `show()`, after `part.append(wall, host)`:
   ```ts
   const bhEl = document.createElement('div');   // live black hole under the cards for the canvas lifetime
   bhEl.style.cssText = 'position:absolute;inset:0;z-index:38;pointer-events:none;opacity:0;transition:opacity .45s ease';
   const bh = setting('agentEditor.canvas.blackhole', true) ? window.BlackholeBg?.mount(bhEl, { dim: 0.4 }) : null;
   if (bh) { part.insertBefore(bhEl, wall); host.classList.add('ac-bh'); }
   ```
   - fade in with the wallpaper: set `bhEl.style.opacity = '1'` where `wall.style.opacity = '1'` is set.
   - CSS: `.agent-canvas.ac-bh { background-image: none !important; background-color: transparent !important; }` so the host does not cover it once `ac-nowall` is removed. With `ac-bh` the `wall` layer is not needed (copyWall can skip).
3. In `close()`: fade `bhEl.style.opacity = '0'` with the wallpaper, and after `host.remove()`: `bh?.dispose(); bhEl.remove();`
4. Setting `agentEditor.canvas.blackhole` (boolean, default true) plus a command "Agent Canvas: Toggle Black Hole Background" that flips it; when changed while open, mount or dispose live.

Costs (headless Windows Chrome, RTX 2060, 1920x1080, 30 fps): JS 0.14-0.3 ms/frame; whole-Chrome CPU equal to a bare 30 fps canvas; GPU 3D 6-9%. It stops drawing when the page is hidden or the element is off screen, and draws nothing until mounted.
Opts: `dim` (0.4), `fps` (30), `scale` (1), `fontScale` (1).
