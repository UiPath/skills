# JavaScript and TypeScript function nodes

## Prepare the project

For an existing project keep its source and lockfile. For a new TypeScript node, check `npm config get @uipath:registry` first. GitHub Packages can produce a lockfile that the Functions runtime and index cannot read. If that setting points to a private registry, use the public registry for this new public scaffold only where permitted. On macOS or Linux prefix the creation command with `npm_config_userconfig=/dev/null npm_config_registry=https://registry.npmjs.org/`. Preserve the user's global settings. For an existing project identify the offending lock entries and agree on a scoped repair before regenerating a lockfile.

```bash
uip function new '<PROJECT_NAME>' --language ts --empty
cd '<PROJECT_NAME>'
```

Write one job function with a default export under `functions/`. Use `@uipath/coded-functions-js-sdk`. Prefix helper modules there with an underscore to keep them out of entry point discovery. The package needs `targetRuntime` set to `javascript`, exactly one entry point and no `HttpTrigger` binding.

Put descriptions in the `defineFunction` input and output JSON Schema literals or validator `.describe()` calls. Interface comments do not count. Set `additionalProperties: false` on the output object. Optional strings should accept the empty string. Check formats, enums and minimum lengths.

For a Function input meant for a list or other multiline text, declare a string property with `"x-uipath-multiline": true`. Hosts that support it show a field that preserves line breaks. For a required input whose handler needs at least one non-blank line, declare that constraint separately with `"pattern": "\\S"` and keep the runtime guard for dynamic input. Check the generated entry-point schema and test both whitespace-only and valid multiline input.

## Adopt and test

Follow the main adoption workflow. Adoption renames `package.json`. After adopting, update dependencies if the plan added any, including `@types/node` for the connection helper. Run the function locally with a safe representative input. For example, a word counter should return `{"words":2}` for this call.

```bash
uip function run word-count --input '{"text":"one two"}'
```

The function name is positional. Some JS/TS runners print `JobResult` among the logs and may warn if you pass `--output json`. Check its status and output arguments. When the installed runner supports a JSON envelope, check the envelope and the job result separately. The first run can populate an empty `uipath.json` functions map after `--empty`. Never hand-edit generated discovery files.

- Replace the placeholder in `fixtures/example.json`. Match `operation` to the template's operation name, which can differ from the entry point. Include `input` and expected `output` for success cases.
- Use `<case>.fault.json` with `operation`, schema-invalid `input` and an `error` note only for schema rejection. The fixtures gate checks schemas and ignores the note. A blank string accepted by the schema belongs in a handler test if the handler rejects it.
- Put handler tests in `tests/*.ts`. Check that `package.json` has a `scripts.test` that discovers those files. Index CI skips a node without this script. Preserve an existing runner. For Node with native TypeScript support, one option is `"test": "node --test tests/*.ts"` with matching Node types in devDependencies. Run `npm test --ignore-scripts` and verify the intended cases actually ran and passed. A zero-test result is incomplete.
- After adding `tests/`, preview adoption again if required to exclude it from the runtime package. Finish with extension validation. A skipped fixtures gate means those cases still need verification.

## Files and connections

Declare a file input or output as a `JobAttachment` with `x-uipath-resource-kind: "JobAttachment"`. Preview adoption again after adding the first attachment to obtain `maestro/connection.ts`. A connection input does not need the helper. Call the connection with `executeHttp()` or `executeActivity()` from `@uipath/uipath-typescript/connections`. Adoption does not add that package. Add `@uipath/uipath-typescript` to `dependencies` if it is missing, and resolve it from the same registry as the other lockfile entries. When the job handler's `JobContext` is narrower than the generated helper's `FunctionContext`, use the helper's declared context type.

```ts
import type { FunctionContext } from "@uipath/coded-functions-js-sdk";
import { createAttachment, readAttachment } from "../maestro/connection.ts";

const { name, bytes } = await readAttachment(ctx as FunctionContext, input.file);
const { ID, FullName } = await createAttachment(ctx as FunctionContext, name, bytes);
```

Inject fakes for local tests. The helpers require a deployed job with a robot token. A token without attachment access can give HTTP 401 even after validation. Explain that risk before relying on attachments. For small files consider base64 text, allowing for encoding and JSON overhead within the job input limit (10,000 characters for an API-started job).
