#!/usr/bin/env python3
import subprocess
import sys


def run(cmd):
    return subprocess.check_output(cmd, text=True).strip()


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    try:
        out = run(["git", "diff", "--name-status", "--find-renames", "--diff-filter=R,C", f"{base}...HEAD"])
    except subprocess.CalledProcessError:
        print("No renames/copies detected vs", base)
        return 0

    lines = [l for l in out.splitlines() if l]
    if not lines:
        print("No renames/copies detected vs", base)
        return 0

    print("# Before → After (renames/copies)")
    for line in lines:
        # Example format: R100\told\tnew
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R") or status.startswith("C"):
            old, new = parts[-2], parts[-1]
            print(f"- {old}  →  {new}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


