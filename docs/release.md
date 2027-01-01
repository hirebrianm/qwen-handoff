# Release review for v0.1.2

Review the exact source commit, tree and archive digest. Publication
and operational upgrades require separate owner decisions.
See the [Apache License 2.0](../LICENSE) (SPDX `Apache-2.0`).

Copyright 2026 Brian McGowan

## Acceptance criteria

Apply the [design decisions](architecture.md#design-decisions) to the exact
revision. Classify findings by evidence and impact, including findings
outside the automated suite. For changed restrictions verify the
[justification](architecture.md#evaluate-a-proposed-change), exercise
legitimate workloads and check recovery.

| Classification | Evidence and disposition |
| --- | --- |
| Material release blocker | Reproduce a material failure in supported use or demonstrate a violation of a documented contract. Hold for correction and retain the evidence. |
| Nonblocking defect | A confirmed, bounded defect leaves release commitments and safeguards intact. Record the impact and any workaround. |
| Optional improvement | A design refinement or convenience addresses no demonstrated defect. Consider separately. |
| Upstream limitation | The native protocol or platform omits a capability or leaves outcomes indistinguishable. Document the limit and the safe response. |
| Unsupported hypothesis | Neither a supported reproduction nor a contract violation is established. State what evidence would change the assessment and move on. |

For a blocker, identify the revision, affected platform or client, expected
behavior, observation and impact. Retain a minimal reproduction with a
control or cite the violated contract and show the conflict. Keep private
evidence outside Git.

Reject predictive retry supervision unless a future owner-approved
architectural decision demonstrates a compelling need and reliable
observable evidence. Verify that native retries after compression,
interrupted streams and configurable backoff allow further work and
structured completion. Verify that continuous activity cannot extend
the batch deadline. Exercise STOP, cancellation, group cleanup, refusal
reporting, partial edits and assignment corrections independently.

Use **HOLD FOR CORRECTIONS** for unresolved blockers. Retest the failure
and its control after correction. Use **READY FOR HOSTED CI** when the
applicable local checks below pass on the accepted tree and no blocker
remains. Identify any unverified checks and their limits. A missing
required result leaves that stage incomplete. Optional improvements,
documented irreducible ambiguity and unsupported hypotheses do not
restart acceptance. Hosted verification and publication remain separate.

## Release checklist

1. Review the full diff, [changelog](../CHANGELOG.md), attribution and
   [release notes](release-notes.md). Update the notes before publishing on either host.
   Keep profiles, TLS files, settings, archives and operator
   records outside the source tree.
2. Verify `0.1.2` in `skill/VERSION`, the [README](../README.md),
   [CLI](cli.md), `install.py --version` and the independent
   `EXPECTED_VERSION` in the [installer tests](../tests/test_install.py).
   Preserve historical upgrade fixtures.
3. Use a clean clone of the reviewed commit. Record its full object ID,
   Git and Python versions and tool lock. Follow [development setup](development.md).
   Run `make test-gates`, then `make qa` and `make build`. Full QA includes
   the fast checks and one covered test run. Run `make build` and
   `make test` separately on Linux with `PYTHON=python3.10` and macOS
   with `PYTHON=python3.13`. Record the interpreter builds used. Require
   clean status, the full regression count and CLI branch coverage.
4. Rehearse [installation](installation.md), [profile compatibility](configuration.md#native-permissions-and-migration),
   rollback and removal in a private disposable directory. Verify that
   upgrading a version 7 manifest removes the retired module and rollback
   restores it. Upgrade from the published v0.1.0 (layout 8) and v0.1.1
   (layout 10) tags separately. Also exercise layout 9 and development
   builds with layouts 10 and 11. Verify all 17 files
   in layout 11 against the reviewed source, including `scripts/updates.py`.
   Use the v0.1.2 installer to roll each upgrade back byte for byte. Confirm
   private settings and notice history survive removal. Verify weekly
   scheduling, opt-out, manual checks, malformed responses and a single
   notice for a simulated newer release using isolated state. Record live
   lookup evidence separately and only when network access is authorized.
   Exercise a first installation without a profile and verify discovery.
   Check optional effort selection, continuity and reassessment against
   authorized levels. Distinguish requested effort from provider behavior.
   Exercise interrupted measurements, resumed counts and surviving writers.
   Compare the installer, runtime, prompts and client assumptions with
   the last live acceptance. Record which evidence carries over and why.
   If behavior or the client environment changed, obtain separate authorization for
   affected live trials. Check [client compatibility](diagnostics.md), native
   edits, Make and non-Make QA, cancellation and cleanup. Verify profile
   edits on relaunch, separate completion turns and accurate attribution
   even when a scripted worker reports success without executing checks.
   For reporting changes, verify actual host delivery of the briefing,
   individual metrics through final acceptance and separate sign-off.
   Offline arithmetic and payload checks alone cannot demonstrate delivery.
5. Generate and compare the archives below. Check the tracked inventory,
   extract to an empty directory and run `make build` and
   `python3 -I -B install.py --version`. Install from the extracted copy.
   Run Git-dependent checks in the clean clone. Record the commit, checks
   and digest for owner review.
6. Run the [tutorial](tutorial.md) from the extracted archive with a
   disposable home. Include the [full Make walkthrough](tutorial.md#comprehensive-engineering-walkthrough).
   Check the expected failure, correction and review.
   Exercise native permission refusal and distinguish it from a failed
   test. Compare real recipe counts with dry-run and ignored-error
   controls, including project environment overrides. Confirm an inaccurate
   ready report stays attributed to Qwen. Test combined action and report
   interruption and separate turns. Check for duplicate full Make QA.
   Use scripted workers and disposable examples for offline checks.
   Review external provider links and avoid claims of untested hosted compatibility.
7. Follow the [branch management policy](development.md#branch-management)
   for integration and branch retention. Before the owner tags the release,
   verify the GitLab pipeline and GitHub mirror checks for the exact release commit.
   Push only to GitLab and let the configured mirror update GitHub.
   Check the reviewed image digest
   and one compatible QA job against the [CI runbook](ci.md). If the
   commit changes, repeat acceptance and regenerate both archives.
8. At publication, identify the stable tag and full reviewed commit in
   the public release. Verify that the public tag resolves to that commit.
   If attaching the project tar, publish its matching checksum. Recheck
   the [public install path](installation.md#verify-the-source) against
   the published source. A local rehearsal cannot verify the mirror,
   release metadata or downloadable assets.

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

## Reproducible source archive

Use the same Git version, full reviewed commit and prefix in two clean
clones without local attributes in `.git/info/attributes`. Use an empty
external directory for each output. The uncompressed tar stream uses the
commit timestamp and tracked modes. It includes the installer and the
entire source tree. The installer copies only the runtime allowlist.

```sh
set -eu
umask 077
test -z "$(git status --porcelain)"
test ! -e "$(git rev-parse --git-path info/attributes)"
test "$(cat skill/VERSION)" = 0.1.2
commit=$(git rev-parse --verify HEAD)
test "$commit" = "$REVIEWED_COMMIT"
out=$(mktemp -d)
name=qwen-handoff-0.1.2
GIT_ATTR_NOSYSTEM=1 git -c core.attributesFile=/dev/null -c tar.umask=0022 archive \
  --format=tar --prefix="$name/" "$commit" > "$out/$name.tar"
(cd "$out" && shasum -a 256 "$name.tar" > "$name.tar.sha256")
(cd "$out" && shasum -a 256 -c "$name.tar.sha256")
tar -tf "$out/$name.tar"
tar -xOf "$out/$name.tar" "$name/LICENSE" | cmp LICENSE -
printf '%s\n' "$out"
```

Set `REVIEWED_COMMIT` to the independently approved full ID first. Compare
the two files with `cmp` and verify the checksum from each output directory
with `shasum -a 256 -c qwen-handoff-0.1.2.tar.sha256`. Stop on any
difference. No registry, tag or release service is needed for this check.
