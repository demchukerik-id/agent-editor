/** Serves the FedEx dispute bot guide (Jev) as a web app for @mymagichealer.com accounts. */
function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('FedEx Dispute Bot')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
