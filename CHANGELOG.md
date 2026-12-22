# Changelog

## Unreleased

- Load Runner and optional registry CA bundles for GitLab image resolution,
  publication and reuse. Report TLS failures by service and cause.

- Isolate legacy Go support in a compatibility helper. The v1 `go`
  boolean and `--go` remain guidance-only with no removal date while
  projects move to private guidance and file-scoped formatter plans. The
  installer now writes a strict version 2 manifest, and upgrade and
  rollback still accept previous version 1 manifests.

- Automate protected GitLab QA image publication, verify registry digests
  before child QA and retain a no-publication bootstrap for other refs.

- Split standalone and covered regressions across isolated processes, reuse copies of
  pristine Git fixtures and combine branch coverage from isolated CLIs.

- Check advertised startup tools and require a complete inventory for the
  new fast plan. Document consumer Make and non-Make validation workflows.

- Added a digest-selectable GitLab image with bootstrap fallback, updated
  GitHub checkout to v7 and combined repeated Git identity queries.

- Added optional progress metadata, a host deadline helper and checks before
  retries and review using the original monotonic budget.

- Bound optional fast Make feedback and full receipts to separate signed
  events. Restricted write formatting to explicitly assigned files and
  expanded validation input checks.

- Made build the default, added isolated static checks, profiling and coverage,
  and moved real gofmt integration to an optional target.

- Explicitly excluded eight additional built-in tools advertised by Qwen
  Code 0.30.6 during compatibility testing.
- Checked directory identity for aliases of restricted paths and protected
  validation inputs across case and canonical Unicode spelling variants.

- Added the portable 0.2.0-dev supervisor with strict private v1 profiles,
  canonical checkout identity and directory locking, direct client launch,
  optional wrappers and isolated per-checkout work areas.
- Added preview-first installation with staged replacement, backup, rollback,
  status and removal, plus profile directory initialization that never
  overwrites existing settings.
- Added passive read-only project assessment and a read-only preflight doctor
  for identity, model, launcher and validation executables.
- Added `--protect` and `--allow-edit` workspace boundaries, frozen
  validation inputs and receipt-authenticated `make qa` developer evidence.
- Rejected ambiguous handoffs, duplicate object keys, repeated completions
  and post-result edits. Added `--verified-output-limit` as per-model
  detection metadata only.
- Filtered tracked private names from search results and kept the search
  subprocess outside supervisor state.
- Configured GitLab CI and GitHub Actions to run the same offline suite.
  Both jobs print individual test names for failure diagnosis.
- Bounded validation time and output, tightened descendant cleanup and
  rejected checkout-local PATH entries. Prevented the scoped server from
  adding bytecode to managed installations.
- Documented installation, onboarding, trusted profiles, diagnostics,
  validation and the CLI reference.
- Kept legacy launcher routing behind an explicit switch. Isolated offline
  fixtures from protected temporary paths supplied by external clients.
- Established the independent skill tree and preserved 48 offline regressions
  using sanitized fixtures and a disposable test environment.
- Made model selection explicit with `--model` or a selected profile. Moved Go instructions
  behind `--go` and separated host waiting guidance from the generic workflow.
- Removed consumer-specific assignment instructions and unsupported assumptions
  about the checks performed by a project's Makefile.
- Added offline Make targets and synthetic CLI, monitoring, validation,
  cancellation and edit-preservation tests.
- Documented launcher dependencies, compatibility assumptions, operational
  safeguards and validation limits.
