# Releasing

C, Python, R, SwiftPM and npm share one version and Git tag. Test and
documentation changes can stay under `Unreleased`; publishing packages requires
a new version. SwiftPM uses the tag directly and builds the C sources.

The Julia binding [LWBGT.jl](https://github.com/zyf0717/LWBGT.jl) and its
`lwbgt_jll` dependency have separate versions and release procedures.

| Workflow | Trigger | Purpose |
|---|---|---|
| [CI](../.github/workflows/ci.yml) | PR updates and merges into `main`; manual dispatch | Native/Swift, Python, R and WebAssembly/npm checks |
| [Release](../.github/workflows/release.yml) | Annotated `v*` tag push | Build/test packages, verify TestPyPI installation, and publish |
| [npm release](../.github/workflows/npm-release.yml) | Manual dispatch on an approved annotated tag | Validate the npm tarball and publish it in a separate approved run |

Direct pushes to `main` do not trigger validation. See
[Contributing](../CONTRIBUTING.md#ci) for PR events and manual branch selection.

## Prepare

1. Update shared version metadata, `CHANGELOG.md`, `r/NEWS.md`, and
   `tests/RELEASE.md`. Update `js/package.json` and its lockfile together.
   Run `python3 tests/check_versions.py --npm` in the repository checkout.
   For numerical changes, refresh the
   [baseline](../tests/BASELINE.md) and [benchmarks](../benchmarks/README.md).
2. Open a PR with the version bump and release notes. Review the automatic
   **CI** results, then merge into `main` and wait for post-merge validation
   to pass before tagging.

## Publish

Check out the merged release commit, confirm its version, then create and push
an annotated or signed tag:

```sh
release_version=$(awk -F '"' '/^version = / {print $2; exit}' pyproject.toml)
git tag -a "v${release_version}" -m "lwbgt v${release_version}"
git push origin "v${release_version}"
```

The release workflow validates native C/C++ and SwiftPM consumers, builds/tests
Python and R packages, and publishes Python to TestPyPI only after all checks
pass. After the TestPyPI hash and installation checks pass, use **Review
deployments** in the GitHub Actions run to approve the `pypi` environment.
The workflow then publishes the same Python files to PyPI and attaches the
Python and R distributions to the GitHub release.

Wait for the entire run to succeed. Check Python/R installation using the
[README](../README.md), and require a successful R-universe build of the tagged
commit before announcing its R release. CRAN submission is separate.

Correct defective releases with a new version; never replace published artifacts.

## Service setup

- Configure PyPI and TestPyPI Trusted Publishing for `release.yml` and its environments.
- Configure required reviewers on the GitHub `pypi` environment.
- Point R-universe to this repository with `subdir: "r"` and `branch: "*release"`.
- Keep the default token read-only; publication requests write access only for
  the jobs that need it. Merge decisions remain manual.

## npm release

npm validation and publishing use separate dispatches of
`npm-release.yml` on the same annotated tag. Both release workflows
publish artifacts that CI has already tested and use OIDC Trusted Publishing.
Python verifies the artifacts on TestPyPI before publishing to PyPI. npm
verifies the packed archive in clean consumers before publishing it to npm.

1. Dispatch `npm-release.yml` on the approved tag with the validation run ID
   empty. After all jobs pass, download the `npm-tarball` artifact and verify
   `SHA256SUMS`. The browser and Node jobs install that archive.
2. For a first release, authenticate interactively to
   `https://registry.npmjs.org` with a maintainer account with 2FA.
   Verify the account with `npm whoami` and the name with `npm view lwbgt`.
   If a package exists, verify its owners and repository and stop on a
   conflict. Registry `E404` leaves name eligibility unconfirmed.
   After separate authorization to register the name, use
   `npm stage publish ./lwbgt-VERSION.tgz --access public` with the checked
   archive. npm documents that first-time staging creates a public
   `0.0.0-stage` placeholder. Use npm CLI 11.15.0+ and Node 22.14.0+.
   [npm staged publishing](https://docs.npmjs.com/staged-publishing/)
3. Configure the protected GitHub environment `npm` with required maintainers
   and release-tag restrictions. Set its `NPM_EXPECTED_OWNER` variable to
   the verified npm maintainer name. Configure the npm trusted publisher
   for `zyf0717/lwbgt`, workflow file `npm-release.yml`, environment `npm`,
   and allow `npm publish`. Where npm supports configuring trust on the
   placeholder, reject the bootstrap stage through the authenticated
   maintainer account before publishing the same version through OIDC.
   If npm requires the initial stage to be approved with 2FA before setup,
   pause for maintainer review of first-release provenance. npm currently
   requires the first successful trusted publish within two days of setup.
   [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/)
4. Dispatch the workflow again on the same tag with the successful
   validation run ID and approve the protected environment. It verifies the
   source SHA, owner, repository URL, new version and SHA-256, then publishes
   the earlier tarball with OIDC and provenance. It downloads and compares
   the registry tarball, verifies npm signatures and provenance, and runs
   both Node smoke tests from `npm install lwbgt`.
   [npm provenance](https://docs.npmjs.com/generating-provenance-statements/)
5. The workflow publishes synchronized stable releases to `latest`. For
   a separately approved prerelease, use `next` and promote only after
   acceptance. To roll back, move `latest` to the previous stable version
   when available, deprecate the affected version as needed, and publish a
   corrective release. Published version numbers are immutable.
