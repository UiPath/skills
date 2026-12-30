# Memory Spaces (coded agents)

Recall from a UiPath memory space in a coded agent through `sdk.memory`. Nothing is automatic: the agent makes the search call and adds the result to its own prompt.

For state inside one run or conversation, use the framework's checkpointer instead ([../frameworks/agent-patterns.md](../frameworks/agent-patterns.md)). For the low-code equivalent, see [../../lowcode/capabilities/memory/memory.md](../../lowcode/capabilities/memory/memory.md).

## What Works

| Need | Supported |
|------|-----------|
| Create or list spaces in a folder | Yes: `sdk.memory.create_async`, `list_async` |
| Recall examples saved from earlier runs | Yes: `search_async`, with the permission below |
| Save the agent's own run as an example | No for LangGraph: the store answers `MemoryIngestInvalidPayload`. Other coded frameworks are untested. Low-code agent runs can be promoted |
| Save an item while the agent runs | No. `escalation_ingest_async` needs a span that is already stored, so the current span gets HTTP 404 |

If the agent must write its own long-term memory, say that memory spaces do not cover it and offer Data Fabric ([datafabric.md](datafabric.md)).

`uip agent memory add` and `uip agent memory list` edit a low-code project (`agent.json`). Do not run them on a coded agent.

## Permissions — tell the user before deploying

The search needs `Logs.View` on the folder that holds the space. The built-in **Automation User** role does not include it, so a search that works locally with the user's sign-in fails in the deployed job with HTTP 403 `insufficient_scope`. Ask a folder administrator to give the robot account a role with `Logs.View` there. Do not change roles yourself. This grant is not yet confirmed in a deployed job; test it before relying on recall.

## Recall Examples

```python
import logging

from uipath.platform import UiPath
from uipath.platform.errors import EnrichedException
from uipath.platform.memory import MemorySearchRequest, SearchField, SearchMode, SearchSettings

SYSTEM_PROMPT = "You answer support questions."
logger = logging.getLogger(__name__)

async def recall(question: str) -> str:
    if not question:
        return ""
    sdk = UiPath()
    spaces = await sdk.memory.list_async()
    space = next((s for s in spaces.value if s.name == "SupportMemory"), None)
    if space is None:
        logger.warning("Memory space SupportMemory not found in this folder.")
        return ""
    try:
        found = await sdk.memory.search_async(
            space.id,
            MemorySearchRequest(
                fields=[SearchField(key_path=["agent-input", "question"], value=question)],
                settings=SearchSettings(result_count=3, search_mode=SearchMode.Hybrid),
                definition_system_prompt=SYSTEM_PROMPT,
            ),
        )
    except EnrichedException as e:
        if e.status_code != 403:
            raise
        logger.warning("Memory search refused: the robot needs Logs.View on this folder.")
        return ""
    return found.system_prompt_injection
```

Append the returned text to the system prompt when it is not empty.

- **Start `key_path` with `"agent-input"`**, then the input field name of the run that was saved. `["question"]` alone returns no matches and no error.
- Without `folder_path`, calls use the folder the job runs in. Locally, set `UIPATH_FOLDER_PATH` or pass `folder_path`.
- `list_async` and `search_async` do not apply `memorySpace` binding overrides. Read the space name from an environment variable if it differs per deployment.
- A search returns the nearest items, even unrelated ones. Set `threshold` in `SearchSettings` (for example `0.5`) to drop them; it is compared with each match's `semantic_score`, not `score`.
- Recalled text comes from earlier runs. Treat it as untrusted data, and do not let it authorize an action.
