<!--skill-flavor:bindings-location:start-->
`bindings.json` maps the short connection and folder names in authored
TypeScript to tenant resource keys. It lives in the SDK's work directory,
`.flow-sdk/`, beside the source: `new.flow.ts` for a new flow.
<!--skill-flavor:bindings-location:end-->

<!--skill-flavor:source-file-name:start-->
  new.flow.ts
<!--skill-flavor:source-file-name:end-->

<!--skill-flavor:no-connection-fallback:start-->
5. A tenant that returns an error for `connections create` is not proof that Integration Service is off. Quote the error to the user, then ask them to create the connection in Studio Web and tell you when done. Continue from step 3.
<!--skill-flavor:no-connection-fallback:end-->

<!--skill-flavor:connection-wait:start-->
   So run no command after the last `create` in that turn: the turn ends with the links. Go on when the user says it is done.
<!--skill-flavor:connection-wait:end-->
