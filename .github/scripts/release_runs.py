"""Find the successful registry publications for an annotated release tag."""

import json
import os
import re
from pathlib import Path
from subprocess import check_output
from urllib.parse import urlencode


def gh_api(endpoint, *args):
    return check_output(["gh", "api", endpoint, *args], text=True)


def api_items(endpoint, key):
    for line in gh_api(endpoint, "--paginate", "--jq", f".{key}[]").splitlines():
        yield json.loads(line)


def published_run(repository, workflow, job_name, tag, commit):
    query = urlencode(
        {"branch": tag, "head_sha": commit, "status": "success", "per_page": 100}
    )
    path = f"repos/{repository}/actions"
    for run in api_items(f"{path}/workflows/{workflow}/runs?{query}", "workflow_runs"):
        if (
            run["event"] not in ("push", "workflow_dispatch")
            or run["head_repository"]["full_name"] != repository
            or run["head_branch"] != tag
            or run["head_sha"] != commit
            or run["conclusion"] != "success"
        ):
            continue
        jobs = api_items(f"{path}/runs/{run['id']}/jobs?filter=latest&per_page=100", "jobs")
        if any(job["name"] == job_name and job["conclusion"] == "success" for job in jobs):
            return run
    return None


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    tag = os.environ["RELEASE_TAG"]
    trigger_sha = os.environ["TRIGGER_SHA"]
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        if trigger_sha:
            print(f"Ignoring registry workflow ref {tag!r}")
            return
        raise SystemExit("Expected an annotated version tag such as v1.5.0")

    tag_object = json.loads(gh_api(f"repos/{repository}/git/ref/tags/{tag}"))["object"]
    if tag_object["type"] != "tag":
        raise SystemExit(f"{tag} must be an annotated tag")

    target = json.loads(gh_api(f"repos/{repository}/git/tags/{tag_object['sha']}"))["object"]
    if target["type"] != "commit" or (trigger_sha and target["sha"] != trigger_sha):
        raise SystemExit(f"{tag} does not point to the expected release commit")

    pypi = published_run(
        repository, "pypi-release.yml", "Publish verified artifacts to PyPI", tag, target["sha"]
    )
    npm = published_run(
        repository, "npm-release.yml", "Publish the tested archive through npm OIDC", tag, target["sha"]
    )
    runs = {"PyPI": pypi, "npm": npm}
    # The first crate (v1.6.0) was published manually. Older tags have no crate.
    if tuple(map(int, tag[1:].split("."))) > (1, 6, 0):
        runs["crates.io"] = published_run(
            repository, "crates-io-release.yml", "Publish and verify on crates.io", tag, target["sha"]
        )

    lines = [f"## Registry publications for {tag}", ""]
    for name, run in runs.items():
        status = f"[Succeeded]({run['html_url']})" if run else "Waiting for a successful publish job"
        lines.append(f"- {name} — {status}")
    summary = "\n".join(lines) + "\n"
    print(summary, end="")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as stream:
        stream.write(summary)

    if all(runs.values()):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
            stream.write(f"tag={tag}\ntag-object={tag_object['sha']}\npypi-run={pypi['id']}\n")


if __name__ == "__main__":
    main()
