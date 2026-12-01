#!/usr/bin/env python3
"""Prepare pinned Go/module updates and notices without GitHub write access."""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERSION = re.compile(r"(?:go)?(\d+)\.(\d+)\.(\d+)")

def version_key(value):
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError(f"Expected a stable, exact Go version: {value}")
    return tuple(map(int, match.groups()))

def current_go():
    match = re.search(r"^go (\S+)$", (ROOT / "go.mod").read_text(encoding="utf-8"), re.M)
    if not match:
        raise ValueError("go.mod must pin an exact Go release")
    version_key(match[1])
    return match[1]

def select_go(releases, current):
    # Only official stable releases; never downgrade or select an RC/beta.
    candidates = [release["version"].removeprefix("go") for release in releases
                  if release.get("stable") is True and VERSION.fullmatch(release.get("version", ""))]
    if not candidates:
        raise ValueError("No stable Go release returned by go.dev")
    return max([current, *candidates], key=version_key)

def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)

def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--select-go", action="store_true")
    mode.add_argument("--go-version")
    args = parser.parse_args()
    current = current_go()
    if args.select_go:
        with urllib.request.urlopen("https://go.dev/dl/?mode=json", timeout=60) as response:
            print(select_go(json.load(response), current))
        return
    selected = args.go_version
    if version_key(selected) < version_key(current):
        parser.error("Go downgrades are not allowed")
    actual = subprocess.check_output(["go", "env", "GOVERSION"], cwd=ROOT, text=True).strip()
    if actual != "go" + selected:
        parser.error(f"Install Go {selected} first; running {actual}")
    run("go", "mod", "edit", "-go=" + selected)
    # Go resolves released versions within each module path, never a new
    # /vN import path. go.mod and go.sum record the exact resulting versions.
    run("go", "get", "-u", "./...")
    run("go", "mod", "tidy")
    run("go", "mod", "verify")
    run(sys.executable, "scripts/licenses.py")
    run(sys.executable, "scripts/licenses.py", "--check")

if __name__ == "__main__":
    main()
