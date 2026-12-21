// Columns -> canvas -> columns in a throwaway Agent Editor, through the title-bar button.
export default async p => {
  await p.wait(500);
  await p.mark('to canvas'); await p.click('.codicon-agent-canvas'); await p.wait(2200);
  await p.mark('to columns'); await p.click('.codicon-agent-canvas'); await p.wait(2200);
};
