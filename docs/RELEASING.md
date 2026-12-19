# Releasing

C, Python, R, Rust, SwiftPM and npm share one version and Git tag. Test and
documentation changes can stay under `Unreleased`; publishing packages requires
a new version. SwiftPM uses the tag directly and builds the C sources.

The Julia binding [LWBGT.jl](https://github.com/zyf0717/LWBGT.jl) and its
`lwbgt_jll` dependency have separate versions and release procedures.

| Workflow | Trigger | Purpose |
|---|---|---|
| [CI](../.github/workflows/ci.yml) | PR updates and merges into `main`; manual dispatch | Native, Rust, Swift, Python, R and WebAssembly/npm checks |
| [PyPI release](../.github/workflows/pypi-release.yml) | Annotated `v*` tag push | Validate and publish Python packages |
| [npm release](../.github/workflows/npm-release.yml) | Same annotated `v*` tag push | Validate and publish the npm tarball after approval |
| [GitHub Release](../.github/workflows/release.yml) | Registry workflows complete; manual dispatch on `main` | Publish the GitHub Release once both registries succeed for the same tag and commit |

Direct pushes to `main` do not trigger validation. See
[Contributing](../CONTRIBUTING.md#ci) for PR events and manual branch selection.

## Prepare

1. Update shared version metadata, `CHANGELOG.md`, `r/NEWS.md`, and
   `tests/RELEASE.md`. Update `Cargo.toml` and run `cargo check` to refresh
   `Cargo.lock`. Update `js/package.json` and its lockfile together.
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

The tag starts **PyPI release** and **npm release** in parallel. **PyPI release**
validates native C/C++ and SwiftPM consumers, builds and tests Python and R
packages, then publishes the Python files to TestPyPI. After its hash and
installation checks pass, use **Review deployments** to approve the `pypi`
environment. The workflow then publishes the same files to PyPI. Approve
the `npm` environment in the separate npm run after its validation passes.

Once both publishers succeed, **GitHub Release** attaches the Python wheels,
Python source distribution, and R source archive from the successful PyPI
run. Its release notes link to the corresponding versions on both registries.
If a publisher fails, rerun its failed jobs so the GitHub Release can proceed.
To retry GitHub Release creation itself, run **Actions → GitHub Release →
Run workflow** from `main` with the release tag while its artifacts are
available. If a prior attempt left a draft, inspect it before retrying.

Check Python/R installation using the [README](../README.md), and require a
successful R-universe build of the tagged commit before announcing its R
release. CRAN submission is separate.

Publish the Rust crate manually from a clean checkout of the same tag.
Run `cargo publish --dry-run --locked` and inspect the files listed by
`cargo package --list --locked`. For the first release, sign in with
`cargo login` using a crates.io token that permits publishing a new crate.
Run `cargo publish --locked` to publish, then verify the release in a fresh
Cargo project with `cargo add lwbgt@=VERSION` and the [Rust example](../rust/README.md).

Correct defective releases with a new version; never replace published artifacts.

## Service setup

The `lwbgt` project on each Python index uses the following GitHub Actions
Trusted Publisher settings under **Manage → Publishing**.

| Index | Owner | Repository | Workflow filename | Environment |
|---|---|---|---|---|
| [TestPyPI](https://test.pypi.org/manage/project/lwbgt/settings/publishing/) | `zyf0717` | `lwbgt` | `pypi-release.yml` | `testpypi` |
| [PyPI](https://pypi.org/manage/project/lwbgt/settings/publishing/) | `zyf0717` | `lwbgt` | `pypi-release.yml` | `pypi` |

Keep the required reviewers on the GitHub `pypi` environment. After the first
successful publish through `pypi-release.yml` on each index, remove the old
`release.yml` registration from that index.
[PyPI Trusted Publishing guide](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)

- Point R-universe to this repository with `subdir: "r"` and `branch: "*release"`.
- Keep the default token read-only; publication requests write access only for
  the jobs that need it. Merge decisions remain manual.

## npm release

Pushing the annotated release tag starts `npm-release.yml` alongside the
Python release workflow. npm validation tests the packed archive in clean
consumers. Once validation passes, the publish job waits for approval in the
`npm` environment and then publishes the same run's tarball through OIDC.
Manual runs on a tag validate by default. Select `publish` to queue
publication for approval after that run's validation.

1. After validation passes, download the `npm-tarball` artifact from the
   release run and verify `SHA256SUMS`. The browser and Node jobs install
   that archive.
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
4. Approve the `npm` deployment in the release run. The publish job verifies
   the owner, repository URL, version and SHA-256, then publishes the
   validated tarball with OIDC and provenance if the version is absent. A retry
   for an existing version goes directly to registry verification. In both
   cases, the job downloads the exact published version, compares its tarball
   byte-for-byte with the tested archive, and installs the download for both
   Node smoke tests.
   [npm provenance](https://docs.npmjs.com/generating-provenance-statements/)
5. The workflow publishes synchronized stable releases to `latest`. For
   a separately approved prerelease, use `next` and promote only after
   acceptance. To roll back, move `latest` to the previous stable version
   when available, deprecate the affected version as needed, and publish a
   corrective release. Published version numbers are immutable.
