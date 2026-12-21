// motion-check steps for the wheel on tests/harness.html: open, colour picker sliding, rename with a roll, a voice pick (the landing).
export default async p => {
  await p.wait(600);
  const m = [93, 223];   // the harness mascot's centre
  await p.mark('wheel to colour'); await p.drag(m, [90, 0], { ms: 500 }); await p.wait(700);
  for (let i = 0; i < 3; i++) { await p.mark('slide ' + i); await p.key('ArrowRight'); await p.wait(450); }
  await p.mark('esc'); await p.key('Escape'); await p.wait(600);
  await p.mark('wheel to name'); await p.drag(m, [-90, 0], { ms: 500 }); await p.wait(900);
  await p.mark('roll'); await p.click('.mw-tag .roll'); await p.wait(1200);
  await p.mark('close'); await p.key('Escape'); await p.wait(800);
  await p.mark('wheel to voice'); await p.drag(m, [0, -90], { ms: 500 }); await p.wait(900);
  await p.mark('voice lands'); await p.key('Enter'); await p.wait(2800);
};
