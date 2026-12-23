# Native QA development preview

This build changes how Qwen uses the shell. Test in a trusted example
before upgrading an operational installation.

- The runner stays in the selected checkout. It no longer scans ancestors
  for environment files, controls the client tool list or launches a QA
  server. User and project settings may affect routing and access.
- Qwen uses its native shell for formatting and `make qa`. Handoff
  observes paired command results. Only Qwen runs routine Make QA.
  Codex may run a final QA and build after the last item.
  This replaces signed developer receipts. It assumes a trusted client.
- Numbered assignments emit local 12-hour progress lines. Codex reports
  each item in chat. The runner does not post messages or play sounds.

Review [migration](configuration.md#native-permissions-and-migration)
and [validation](validation.md). Rehearse [rollback](installation.md).
Preserve any RC3 journals and RC4 evidence with their matching tools.
Do not change a consumer checkout or shared client settings during installation.

Before release, confirm native permissions, actual model routing, failed
QA followed by a successful correction, status visibility, cancellation and
clean shutdown in the intended host. Check final newlines in new files.
Missing structured completion remains an incomplete handoff.

Licensed under [Apache License 2.0](../LICENSE).
