#!/usr/bin/env python3
"""Pinned security checks shared by CI and the independent daily audit."""
import argparse
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATICCHECK = "honnef.co/go/tools/cmd/staticcheck@v0.8.2"
GOVULNCHECK = "golang.org/x/vuln/cmd/govulncheck@v1.8.0"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vuln-only", action="store_true")
    args = parser.parse_args()
    subprocess.run(["go", "mod", "verify"], cwd=ROOT, check=True)
    if not args.vuln_only:
        subprocess.run(["go", "run", STATICCHECK, "./..."], cwd=ROOT, check=True)
    subprocess.run(["go", "run", GOVULNCHECK, "./..."], cwd=ROOT, check=True)

if __name__ == "__main__":
    main()
