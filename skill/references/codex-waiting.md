# Waiting in Codex Code Mode

In Codex Code Mode, keep the wait loop within one tool call. Adapt the command and required permission
fields to the actual batch. Use a long yield for both exec and wait. A host time cap can still return
early.

```js
// @exec: {"yield_time_ms": 9000000}
let r = await tools.exec_command({
  cmd: "python3 -I -B /path/to/skill/scripts/run.py /path/to/task --model MODEL_ID --final-check 'make qa'",
  yield_time_ms: 30000, max_output_tokens: 500
})
while (r.session_id) {
  if (r.output.trim()) { text(r.output); await yield_control() }
  r = await tools.write_stdin({session_id:r.session_id, chars:"", yield_time_ms:60000, max_output_tokens:500})
}
text([r.exit_code, r.output])
```

Continue a yielded cell with `functions.wait` and a long yield. Do not relaunch, request transcripts,
or make periodic model calls for normal progress. This relies on a live Codex turn. No hook,
background service or chat notification can be assumed to reopen a closed turn.
