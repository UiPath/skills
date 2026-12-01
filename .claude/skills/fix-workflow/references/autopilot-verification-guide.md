# Autopilot Verification Guide

Local Studio Web Autopilot is the strongest signal for skill-text fixes: it runs the composed `studioweb` flavor, the bundled CLI and SDK, and the canvas the user sees. It is also the easiest place to produce invalid evidence. A whole night of "after" runs once ran the stock build because the iframe had baked the old plugin release.

Placeholders: `<STACK>` = the Autopilot checkout that actually serves the Studio Web dev server. It may be a secondary worktree, not the main Autopilot checkout — find it from the process listening on the dev port (`lsof -iTCP:<PORT> -sTCP:LISTEN`, then its cwd). `<PLUGIN>` = `<STACK>/src/packages/autopilot-plugin-studioweb`. The stack's start script (`up.sh`) restarts watchers without relaunching Chrome via `--no-chrome`.

## Protocol

1. **Lock.** The stack, its signed-in browser and the tenant are shared. Take the lock file (owner + start time + expiry); if held and fresh, wait. Never swap during another session's run.
2. **Record stock.** Note the currently bundled release before swapping; you restore it at the end.
3. **Build and swap.**
   ```bash
   npm run skills:build
   rm -rf <PLUGIN>/node_modules/@uipath/skills-studioweb/skills
   cp -R build/skills/studioweb <PLUGIN>/node_modules/@uipath/skills-studioweb/skills
   (cd <PLUGIN> && npm run build)
   ```
   For a CLI or SDK fix, swap that package's built output into the plugin the same way and record its version.
4. **Restart the watchers.** The iframe dev server bakes the plugin release at start; without a restart every run uses the old release.
5. **Prove inside the iframe** — before every run, not once:
   - In the Autopilot iframe target, the bundled plugin release (`getBundledPluginReleases()`) equals `sha256(<PLUGIN>/dist/index.json)`.
   - A hash of a served skill file on the dev server is supporting evidence only; it has matched while the iframe ran stock.
   - Put both values in the PR.
6. **Run.** New chat. Verbatim prompt. Answer every clarifying question as a real user would, identically in before and after runs; never dismiss a question card (that changes the path). Select the model explicitly. Save the full chat transcript.
7. **Judge.** Read the commands the agent ran (path), then open the solution on the canvas ([Product](validation-guide.md#product)), validate with the frontend package, and debug if runnable.
8. **Restore.** Swap stock back, restart, prove the stock release, release the lock, tell the next in queue.

## Before/after table (per PR)

| Arm | Build | Release (proven) | Model | Prompt | k/n | Path | Answers given |
|---|---|---|---|---|---|---|---|
| before | stock / base | `<RELEASE>` | | verbatim | | | |
| after | `<SHA>` | `<RELEASE>` | | verbatim | | | |
| after | `<SHA>` | `<RELEASE>` | | new natural prompt | | | |
| control | `<SHA>` | `<RELEASE>` | | must-not-change prompt | | | |

Equal repeat counts before and after. State plainly what the table does not show (e.g. "Sonnet already passed on stock").

## Pitfalls seen

- Swapping into a checkout that is not the one serving the browser.
- Clicking by coordinates after the viewport changed; typing while a menu was open.
- Idle sessions holding the lock; a session's swap contaminating another's run.
- The surface's agent ending its turn early on a progress message — a harness behavior, not a skill result.
