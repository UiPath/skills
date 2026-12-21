<!--skill-flavor:first-run-intro:start-->
A Solution app's resources reach the tenant through the signed-in user's token and the
project's `uipath.json`. In Studio Web the app runs in the project's Preview, and a few
failures there are settings, not bugs. Check these before reading a backend failure as a bug:
<!--skill-flavor:first-run-intro:end-->

<!--skill-flavor:folder-setting:start-->
- **Folder.** A Solution's assets, queues and buckets carry no folder, so the runtime uses the
  app's install folder. A published app gets that from the Solution it is deployed with. Never
  add a `uipath:folder-key` tag to `index.html` here. In the Preview a call to an asset, a queue
  or a bucket can fail for the folder alone: tell the user instead of changing the code.
<!--skill-flavor:folder-setting:end-->

<!--skill-flavor:station-documents:start-->
- **Station documents in the Preview.** The Validation Station downloads its document through
  Orchestrator read URIs, which carry no CORS headers, so in the Preview the download can fail
  while everything else works. Do not change code for it: published, the app and the URIs share
  an origin and nothing is needed.
<!--skill-flavor:station-documents:end-->

<!--skill-flavor:first-run-extra:start-->
- **Client ID.** When the app says sign-in is not set up, `uipath.json` has no `clientId`: the
  app was converted without one, so the pages show but no data loads. The user adds the client
  ID of a non-confidential external application to `uipath.json`, and sets the same application
  on the app in the Solution. Never write a client secret anywhere in the app.
<!--skill-flavor:first-run-extra:end-->
