// Example actions for record.mjs: toggle a view, drag something, toggle back.
// p.click(selector | [x, y]) · p.drag(selector | [x, y], [dx, dy], { ms, mods }) · p.key(key, { code, vk, mods })
// p.type(text) · p.move([x, y]) · p.wait(ms) · p.eval(js) · p.mark(name)  (mods: Alt 1, Ctrl 2, Meta 4, Shift 8)
export default async p => {
  await p.wait(400);                                        // let the page settle before recording the first action
  await p.mark('to canvas'); await p.click('#toggle'); await p.wait(1800);
  await p.mark('drag card'); await p.drag([700, 400], [180, 60], { ms: 500 }); await p.wait(800);
  await p.mark('to columns'); await p.click('#toggle'); await p.wait(1800);
};
