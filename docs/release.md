# Release candidate review

The proposed first candidate is v0.1.0-rc.1, followed by v0.1.0 as the
first public release if approved. The checkout remains a development snapshot.
Publication and operational migration require separate owner decisions.
The project uses the [Apache License 2.0](../LICENSE) (SPDX `Apache-2.0`).

Copyright 2026 Brian McGowan

## Draft release notes

Qwen Handoff gives Codex a way to delegate scoped implementation to Qwen
Code and review the result independently. The portable supervisor supports
external checkout profiles, passive assessment, a preflight doctor, fixed
Make QA tools and explicitly approved validation commands for other builds.
Quick checks provide feedback. Final review requires fresh full evidence
where the developer QA tool applies, followed by independent validation.

- Assignments can include private local progress, fixed item numbers and
  optional totals. Budget and checkpoint guidance covers overnight work,
  cancellation and explicit resumption.
- **Breaking change.** [Migrate old profiles](configuration.md#legacy-go-compatibility-migration)
  before running the new supervisor. Retired language flags, fields and
  write checks fail closed. Projects supply guidance and commands. Use
  explicit file approvals and opt in separately for developer formatting.
  Assessment consumers should read `indicators.manifests` in place of
  `go`, `python` and `generic`.
- The [installer](installation.md) writes manifest v4 and recognizes exact
  v1, v2 and v3 trees for upgrade and rollback. The earlier `0.2.0-dev` label
  was never released. Use the normal verified upgrade procedure even
  though the corrected number is lower. Preserve the original profiles.
- GitLab uses digest-pinned QA with separate protected maintenance.
  GitHub Actions provisions independently. See the [CI runbook](ci.md).
- Use Python 3.10+ on a compatible macOS or Linux host with POSIX locks,
  Git, ripgrep, system zone data and a verified Qwen client and backend.
  Other platforms and client versions require independent validation.
  Review [execution limits](safeguards.md) and [recovery](diagnostics.md).
  Trusted commands can execute checkout code. A passing suite alone cannot
  establish client compatibility or safely authorize a tool.

## Proposed owner checklist

1. Review the full diff, project identity, [changelog](../CHANGELOG.md),
   attributions and version proposal. Keep private profiles, TLS
   files, settings, archives and operator records outside the repository.
2. If the candidate is approved, prepare a separate version change. Set
   `skill/VERSION` to `0.1.0-rc.1`. Update the version sentences in
   [README](../README.md) and [CLI](cli.md), the independent
   `EXPECTED_VERSION` in the [installer tests](../tests/test_install.py)
   and the changelog. Leave historical synthetic versions intact.
3. Use a clean clone of the reviewed commit. Record its full object ID,
   Git and Python versions and tool lock. Follow [development setup](development.md).
   Run `make`, `make test-gates`, `make qa-fast` and `make qa`. Run
   `make build` and `make test` separately with Python 3.10. Require
   clean status, the full regression count and CLI branch coverage.
4. Verify the authoritative pipeline and public mirror for that exact
   commit. Inspect the digest, check bound inputs and confirm a single
   compatible QA job. Verify protected maintenance and recovery before
   relying on the new publication path.
5. Rehearse [installation](installation.md), profile migration, rollback
   and removal in a private disposable directory. Use a separate authorized
   client trial on disposable projects with and without Make. Check the
   [inventory](diagnostics.md), scoped edits, fresh evidence, cancellation,
   retained edits and process cleanup. Stop on unexpected authority.
6. Generate and compare the source archive as described below only after
   owner approval. Review its inventory, restore it into a fresh directory,
   run `make build` and check `python3 -I -B install.py --version`. Preserve
   the digest, checks and exact commit for the owner's publication review.
   An archive lacks Git history. Run Git-dependent checks in the clean clone.

## License and attribution checks

Check that `LICENSE` at the archive root and in a fresh installation matches
the [official text](https://www.apache.org/licenses/LICENSE-2.0.txt) byte for
byte. Compare the installed file using `cmp LICENSE "$DEST/LICENSE"`.
Verify the README and installed skill attribution and SPDX identifier.

The current source and skill payload do not bundle the external client,
models, development wheels or container images. No upstream NOTICE file
was identified for inclusion. Review any newly bundled material before
release. Preserve applicable attribution and notices under
[section 4 of the license](https://www.apache.org/licenses/LICENSE-2.0).
If a dependency is redistributed, check its own terms.

## Reproducible source archive proposal

Use the same Git version, full reviewed commit and prefix in two clean
clones without local attributes in `.git/info/attributes`. Use an empty
external directory for each output. The uncompressed tar stream uses the
commit timestamp and tracked modes. It includes the installer and the
entire source tree. The installer copies only the runtime allowlist.

```sh
set -eu
test -z "$(git status --porcelain)"
test "$(cat skill/VERSION)" = 0.1.0-rc.1
commit=$(git rev-parse --verify HEAD)
test "$commit" = "$REVIEWED_COMMIT"
out=$(mktemp -d)
name=qwen-handoff-0.1.0-rc.1
GIT_ATTR_NOSYSTEM=1 git -c core.attributesFile=/dev/null -c tar.umask=0022 archive \
  --format=tar --prefix="$name/" "$commit" > "$out/$name.tar"
(cd "$out" && shasum -a 256 "$name.tar" > "$name.tar.sha256")
tar -tf "$out/$name.tar"
tar -xOf "$out/$name.tar" "$name/LICENSE" | cmp LICENSE -
printf '%s\n' "$out"
```

Set `REVIEWED_COMMIT` to the independently approved full ID first. Compare
the two files with `cmp` and verify the checksum from each output directory
with `shasum -a 256 -c qwen-handoff-0.1.0-rc.1.tar.sha256`. Stop on any
difference. No registry, tag or release service is needed for this check.
