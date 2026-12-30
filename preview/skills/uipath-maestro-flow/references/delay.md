# Delay

*Exact signatures, fields, and defaults: `delay()`.*

Delay pauses the current path for a duration.

Signature: `delay({ duration: string })` or `delay({ until: string })` —
exactly one of the two arms.

```ts
.step('cooldown', delay({ duration: 'PT30S' }))
.step('embargo', delay({ until: '<RESUME_AT_ISO_8601>' }))   // a literal date-time, written as the scenario states it
.step('resumedAt', script({ code: 'return new Date().toISOString();' }))
```

When the scenario needs a resume timestamp, compute it after the wait as shown.
`until` is an ISO-8601 date-time and emits the node's absolute-date arm
(`timerType: 'timeDate'`); an `until` in the past resumes immediately at run
time, so compute future dates from the scenario, not from authoring day.

Normal replay may skip real elapsed time. When timing is itself part of the
requirement, use the real-time wait rung with a deliberately short fixture
duration and measure before/after timestamps; product scheduling behavior still
requires platform evidence.

The duration is ISO-8601: `PT30S`, `PT15M`, `PT2H`, `P1D`, `P1W`.
`check` judges the value against the node's definition: a duration that is not ISO-8601 is an error,

```text
error [NODE_INPUT_INVALID] cooldown: Node cooldown: inputs.timerValue breaks the input schema of its definition: it wants Custom duration is required (ISO 8601 format, e.g., PT15M, PT1H, P1D), and has "soon".
```

`duration` and `until` take a written value, not an `input()` reference ("holds a typed value … no position that takes one"); a placeholder text passes `check` but is not a date-time, so write the real one.

## At a glance

Pause this path for a duration — or until an absolute date-time — then continue.

Use a real-time rung when elapsed time itself is the requirement.
