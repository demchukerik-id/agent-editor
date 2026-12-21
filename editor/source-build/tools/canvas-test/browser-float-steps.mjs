// Finch: the Browser icon opens the floating browser window (grow-in); the side bar keeps its view.
export default async p => {
  await p.wait(600);
  await p.mark('open'); await p.click('.activitybar .action-item a[aria-label="Browser"]'); await p.wait(1500);
};
