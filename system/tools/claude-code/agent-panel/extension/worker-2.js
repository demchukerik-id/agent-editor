// The extension's service worker. The browser keeps a worker's scripts by this file's name and goes on running the old
// ones after they change on disk, also with a new "version" (seen 2026-12-21). After a change to background.js or a file
// it imports: rename this file (worker-3.js, ...) and set the new name in manifest.json.
import './background.js';
