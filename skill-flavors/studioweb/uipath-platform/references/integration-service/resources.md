<!--skill-flavor:is-file-upload-route:start-->
The direct API call that sends a multipart body is not available in Studio Web, so a refused file upload, or a `run create` that exited `0` but sent no file, cannot be sent from here. Do not retry `run create`. Run the upload in Studio Web, which is where the CLI's own refusal hint points, or tell the user the file was not uploaded and why. Run the sibling operations (`GetAttachments`, `DownloadAttachment`, `DeleteAttachment`) with `run list`, `run get` and `run delete --yes` as usual.
<!--skill-flavor:is-file-upload-route:end-->
