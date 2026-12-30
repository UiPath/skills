# First Run of a Solution App: Settings to Check

<!--skill-flavor:first-run-intro:start-->
A Solution app's resources reach the tenant through the developer's own token and the
project's `uipath.json`, and a few of them need settings the converter cannot know. Check these
before reading a backend failure as a bug:
<!--skill-flavor:first-run-intro:end-->

<!--skill-flavor:folder-setting:start-->
- **Folder.** A Solution's assets, queues and buckets carry no folder, so the runtime uses the
  app's install folder, and locally there is none. Add
  `<meta name="uipath:folder-key" content="<folder key>">` to `index.html`, naming the
  Orchestrator folder the resources live in. A re-convert keeps `uipath.json` but rewrites
  `index.html`, so this tag has to be added again after every conversion.
<!--skill-flavor:folder-setting:end-->
- **Scopes.** `uipath.json` is pre-filled with the scopes the app calls. An app that reads
  `CurrentUser.Groups` also lists `PM.User.Read PM.Group.Read`: the token does not carry group
  names, so the app reads them from Identity at sign-in. The external application must be
  granted the same scopes, and a token minted before they were granted stays in the browser
  until site data is cleared — the console then says
  `the signed-in user's groups could not be read`, and every group check answers "not a member".
- **Reproduce from the root URL.** The start page's load rules fill the app variables every
  other page reads. A converted app sends a cold load on an inner page to the start page
  for exactly that reason (`DEEP_LINKS` in `src/routes.tsx`); an app converted before that
  change runs the inner page with empty state — a blank runtime variable once chose the PROD
  entity. If a symptom appears only after a reload, that is it.
<!--skill-flavor:station-documents:start-->
- **Station documents locally.** The Validation Station downloads its document through
  Orchestrator read URIs, which carry no CORS headers, so from `localhost` the download fails
  while everything else works. For a local test only, run Chrome with web security off
  (`--disable-web-security --user-data-dir=/tmp/chrome-cors-off`); deployed, the app and the
  URIs share an origin and nothing is needed.
<!--skill-flavor:station-documents:end-->
<!--skill-flavor:first-run-extra:start-->
<!--skill-flavor:first-run-extra:end-->
