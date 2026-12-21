<script>
  // Theme toggle (light default), in-page TOC scrolling, copy buttons, hover tips, Alt explain mode.
  const root = document.documentElement, btn = document.getElementById("theme");
  const apply = (t) => { if (t === "light") root.setAttribute("data-theme", "light"); else root.removeAttribute("data-theme");
                         btn.textContent = t === "light" ? "dark" : "light"; };
  let theme = "light"; apply(theme);
  btn.onclick = () => { theme = theme === "light" ? "dark" : "light"; apply(theme); };
  document.querySelectorAll('a[href^="#"]').forEach((a) => a.addEventListener("click", (e) => {
    const t = document.querySelector(a.getAttribute("href")); if (!t) return;
    e.preventDefault(); t.scrollIntoView({ behavior: "smooth", block: "start" });
  }));
  document.querySelectorAll(".copy .cp").forEach((b) => b.addEventListener("click", () => {
    navigator.clipboard.writeText(b.parentElement.querySelector("pre").innerText).then(() => { b.textContent = "copied"; setTimeout(() => b.textContent = "copy", 1200); });
  }));
  const tip = document.getElementById("tip");
  const place = (e) => { const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight; let x = e.clientX + pad, y = e.clientY + pad;
    if (x + w > innerWidth - 8) x = e.clientX - w - pad; if (y + h > innerHeight - 8) y = e.clientY - h - pad;
    tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px"; };
  document.addEventListener("pointerover", (e) => { if (root.classList.contains("alt-explain")) return; const el = e.target.closest("[data-tip]"); if (!el) return;
    tip.replaceChildren(); const tt = document.createElement("span"); tt.className = "tt"; tt.textContent = el.dataset.tipTitle || "evidence";
    tip.append(tt, document.createTextNode(el.dataset.tip)); tip.classList.add("on"); place(e); });
  document.addEventListener("pointermove", (e) => { if (tip.classList.contains("on")) place(e); });
  document.addEventListener("pointerout", (e) => { const el = e.target.closest("[data-tip]"); if (el && !el.contains(e.relatedTarget)) tip.classList.remove("on"); });
  // Explain mode: hold Alt and point at a part of the page; its data-explain note shows (data-tip when it has none).
  // Releasing Alt, or leaving the window, ends it. preventDefault keeps Alt from opening the browser menu.
  let px = 0, py = 0, shown = null;
  const explainAt = () => {
    const el = document.elementFromPoint(px, py)?.closest("[data-explain], [data-tip]") || null;
    if (el === shown) return;
    shown?.classList.remove("alt-explained"); shown = el;
    if (!el) { tip.classList.remove("on"); return; }
    el.classList.add("alt-explained");
    tip.replaceChildren(); const tt = document.createElement("span"); tt.className = "tt";
    tt.textContent = el.dataset.explainTitle || el.dataset.tipTitle || "explain";
    tip.append(tt, document.createTextNode(el.dataset.explain || el.dataset.tip)); tip.classList.add("on");
    place({ clientX: px, clientY: py });
  };
  const endExplain = () => { root.classList.remove("alt-explain"); shown?.classList.remove("alt-explained"); shown = null; tip.classList.remove("on"); };
  document.addEventListener("pointermove", (e) => { px = e.clientX; py = e.clientY; if (root.classList.contains("alt-explain")) explainAt(); });
  addEventListener("keydown", (e) => { if (e.key !== "Alt") return; e.preventDefault(); if (!root.classList.contains("alt-explain")) { root.classList.add("alt-explain"); explainAt(); } });
  addEventListener("keyup", (e) => { if (e.key === "Alt") { e.preventDefault(); endExplain(); } });
  addEventListener("blur", endExplain);

  // Status: every detail is an <li class="ok|bt|op|no"> inside a .req card. Marks, overview bars,
  // card pills and the tally are all computed from those, so the counts can never disagree with the cards.
  const MARK = { ok: "✓", bt: "◐", op: "○", no: "✕" }, ORDER = ["ok", "bt", "op", "no"];
  const NAME = { ok: "done · verified", bt: "built · not tested live", op: "open", no: "decided against" };
  document.querySelectorAll(".nu li").forEach((li) => { const s = ORDER.find((k) => li.classList.contains(k)); if (!s) return;
    const m = document.createElement("i"); m.className = "sm " + s; m.textContent = MARK[s]; m.title = NAME[s]; li.prepend(m); });
  const total = { ok: 0, bt: 0, op: 0, no: 0 };
  document.querySelectorAll(".req").forEach((card) => {
    const st = [...card.querySelectorAll(".nu li")].map((li) => ORDER.find((k) => li.classList.contains(k))).filter(Boolean);
    st.forEach((s) => total[s]++);
    const n = (k) => st.filter((s) => s === k).length;
    // card status: all decided against -> no; any open -> op; any built-untested -> bt; else ok
    const overall = st.every((s) => s === "no") ? "no" : n("op") ? "op" : n("bt") ? "bt" : "ok";
    const label = overall === "ok" ? "done · verified" : overall === "no" ? "decided against"
      : `${n("ok")} of ${st.length - n("no")} verified`;
    const pill = card.querySelector(":scope > summary .pill, :scope > header .pill"); if (pill) { pill.className = "pill s-" + overall; pill.textContent = label; }
    const row = document.querySelector(`.rq a.r[href="#${card.id}"]`); if (!row) return;
    row.querySelector(".seg").innerHTML = ORDER.flatMap((k) => Array(n(k)).fill(`<i class="${k}" title="${NAME[k]}"></i>`)).join("");
    const rp = row.querySelector(".pill"); rp.className = "pill s-" + overall; rp.textContent = label;
  });
  ORDER.forEach((k) => { const el = document.querySelector(`.tally .${k} .num`); if (el) el.textContent = total[k]; });
  // Reader: "read the full skill" opens the card's hidden text in a centered window (Esc, the x or a click outside closes it).
  const reader = document.createElement("dialog"); reader.className = "reader";
  reader.innerHTML = '<div class="rh"><b></b><span class="tags"></span><button class="btn" data-close>close ✕</button></div><div class="full"></div>';
  document.body.append(reader);
  reader.querySelector("[data-close]").onclick = () => reader.close();
  reader.addEventListener("click", (e) => { if (e.target === reader) reader.close(); });
  document.querySelectorAll(".skc details > summary").forEach((sm) => sm.addEventListener("click", (e) => {
    e.preventDefault(); const card = sm.closest(".skc");
    reader.querySelector(".rh b").textContent = card.querySelector(".top b").textContent;
    reader.querySelector(".rh .tags").replaceChildren(...[...card.querySelectorAll(".top .ty, .top .tag")].map((t) => t.cloneNode(true)));
    reader.querySelector(".full").innerHTML = sm.parentElement.querySelector(".full").innerHTML;
    reader.showModal(); reader.scrollTop = 0; }));
  // Collapsible cards: a click on an overview row opens its card; buttons open or close all.
  document.querySelectorAll('.rq a.r[href^="#"]').forEach((a) => a.addEventListener("click", () => {
    const d = document.querySelector(a.getAttribute("href")); if (d && d.tagName === "DETAILS") d.open = true; }));
  document.querySelectorAll("[data-all]").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(b.dataset.all).forEach((d) => d.open = b.dataset.open === "1"); }));
</script>
