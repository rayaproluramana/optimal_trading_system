#!/usr/bin/env python3
import os
import sys
import glob
import shutil
from datetime import datetime


def main():
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    os.chdir(repo)

    # find latest report.json
    paths = sorted(
        glob.glob(os.path.join("outputs", "**", "report.json"), recursive=True),
        key=os.path.getmtime,
    )
    if not paths:
        print("No report.json found under outputs")
        sys.exit(1)
    latest_report = paths[-1]
    run_dir = os.path.dirname(latest_report)

    # prepare release dir
    releases_root = os.path.join("models", "releases")
    os.makedirs(releases_root, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    release_dir = os.path.join(releases_root, f"release-{ts}")
    os.makedirs(release_dir, exist_ok=True)

    # copy run_dir -> release_dir
    for name in os.listdir(run_dir):
        src = os.path.join(run_dir, name)
        dst = os.path.join(release_dir, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)

    # set models/current to release contents (copy on Windows)
    current_dir = os.path.join("models", "current")
    if os.path.exists(current_dir):
        shutil.rmtree(current_dir, ignore_errors=True)
    shutil.copytree(release_dir, current_dir)

    print(f"FORCE_PUBLISHED: {os.path.abspath(release_dir)}")


if __name__ == "__main__":
    main()
