#!/usr/bin/env python3
"""Publish only validated maintenance files; never run artifact contents."""
import base64
import json
import os
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
BRANCH = "automation/go-dependencies"
FILES = ("go.mod", "go.sum", "THIRD_PARTY_NOTICES.md")
BOT = "github-actions[bot]"
MESSAGE = "chore(deps): update Go, modules and third-party notices"

def output(*args, env=None):
    return subprocess.check_output(args, cwd=ROOT, env=env, text=True, encoding="utf-8").strip()

def gh_json(*args):
    return json.loads(output("gh", *args))

def validate_artifact(directory):
    if {entry.name for entry in directory.iterdir()} != set(FILES):
        raise ValueError("Unexpected maintenance artifact contents")
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 5_000_000:
            raise ValueError(f"Invalid maintenance file: {name}")
        path.read_text(encoding="utf-8")

def push_environment(token):
    # Scope credentials to this single Git subprocess; do not persist them in
    # .git/config, command-line arguments, remotes, or the working tree.
    authorization = base64.b64encode(("x-access-token:" + token).encode()).decode()
    return os.environ | {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + authorization,
        "GIT_TERMINAL_PROMPT": "0",
    }

def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    base = os.environ["BASE_SHA"]
    if not re.fullmatch(r"[a-f0-9]{40}", base):
        raise ValueError("Exact base SHA required")
    if output("git", "rev-parse", "HEAD") != base:
        raise ValueError("Publisher must check out the validated base")
    directory = pathlib.Path(os.environ["UPDATE_DIR"])
    validate_artifact(directory)
    pages = gh_json("api", "--paginate", "--slurp", "--method", "GET", f"repos/{repository}/pulls",
                   "-f", "state=all", "-f", f"head={repository.split('/')[0]}:{BRANCH}",
                   "-f", "base=main", "-f", "per_page=100")
    pulls = [pr for page in pages for pr in page]
    if any(pr["user"]["login"] != BOT or pr["head"]["repo"]["full_name"] != repository for pr in pulls):
        raise ValueError("Refusing to modify a branch/PR not owned by the maintenance bot")
    opened = [pr for pr in pulls if pr["state"] == "open"]
    if len(opened) > 1:
        raise ValueError("Multiple maintenance PRs require manual review")
    # Read the exact remote branch before preparing a replacement. The lease
    # below prevents overwriting any concurrent/manual changes.
    branches = gh_json("api", f"repos/{repository}/git/matching-refs/heads/{BRANCH}")
    matching = [ref for ref in branches if ref["ref"] == "refs/heads/" + BRANCH]
    expected = matching[0]["object"]["sha"] if matching else ""
    if expected:
        commit = gh_json("api", f"repos/{repository}/commits/{expected}")
        if not commit.get("author") or commit["author"]["login"] != BOT:
            raise ValueError("Maintenance branch was modified by another author")
        changed = {entry["filename"] for entry in commit["files"]}
        if commit["commit"]["message"] != MESSAGE or not changed or not changed <= set(FILES):
            raise ValueError("Reserved branch does not contain a maintenance commit")
    for name in FILES:
        shutil.copyfile(directory / name, ROOT / name)
    subprocess.run(["git", "add", "--", *FILES], cwd=ROOT, check=True)
    subprocess.run(["git", "-c", f"user.name={BOT}", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "-m", MESSAGE], cwd=ROOT, check=True)
    head = output("git", "rev-parse", "HEAD")
    tree = output("git", "rev-parse", "HEAD^{tree}")
    if gh_json("api", f"repos/{repository}/git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("main advanced during validation; rerun Dependency maintenance")
    if expected and commit["commit"]["tree"]["sha"] == tree:
        head = expected
    else:
        subprocess.run(["git", "push", f"--force-with-lease=refs/heads/{BRANCH}:{expected}",
                        "origin", f"HEAD:refs/heads/{BRANCH}"], cwd=ROOT,
                       env=push_environment(os.environ["GH_TOKEN"]), check=True)
    if not opened:
        # A body file preserves newlines without shell interpolation.
        body = pathlib.Path(os.environ["RUNNER_TEMP"]) / "dependency-pr.md"
        body.write_text("Update the pinned Go toolchain and modules together with regenerated "
                        "THIRD_PARTY_NOTICES.md for all supported targets.\n\n"
                        "Preparation passed verification, race tests, Staticcheck and govulncheck. "
                        "The full native CI matrix and bounded fuzzing must pass before automatic merge.\n\n"
                        "Managed by `.github/workflows/dependency-maintenance.yml`; "
                        "this branch is reserved for the maintenance bot. Automatic merge is restricted to validated dependency-only changes.\n", encoding="utf-8")
        output("gh", "pr", "create", "--repo", repository, "--base", "main", "--head", BRANCH,
               "--title", MESSAGE, "--body-file", str(body))
    # GITHUB_TOKEN pushes/PRs do not trigger push/pull_request workflows.
    # Dispatch explicitly on the actual PR head, including retries after a
    # previous publication succeeded but dispatch failed.
    runs = gh_json("run", "list", "--repo", repository, "--workflow", "ci.yml", "--branch", BRANCH,
                   "--commit", head, "--event", "workflow_dispatch",
                   "--json", "status,conclusion", "--limit", "100")
    if not runs or (runs[0]["status"] == "completed" and runs[0]["conclusion"] != "success"):
        output("gh", "workflow", "run", "ci.yml", "--repo", repository, "--ref", BRANCH)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as outputs:
        outputs.write(f"head={head}\n")
    print(f"Maintenance PR prepared for {head}; full CI requested or already running/passed.")

if __name__ == "__main__":
    main()
