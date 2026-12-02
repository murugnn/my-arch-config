"""Restore the source workstation's per-user npm and Python packages."""
import os
import subprocess
import sys
from pathlib import Path

from backend.common import ROOT, data_home, read_json, write_json


def python_environment():
    return data_home() / "cerelac-rice-tools/python"


def python_receipt(requirements, version=None):
    return {"python": version or ".".join(map(str, sys.version_info[:2])), "packages": requirements}


def plan():
    prefix = Path.home() / ".npm-global"
    npm = []
    for item in (ROOT / "packages/npm-user.txt").read_text().split():
        name, version = item.rsplit("@", 1)
        metadata = read_json(prefix / "lib/node_modules" / name / "package.json", {})
        if metadata.get("version") != version:
            npm.append(item)
    requirements = (ROOT / "packages/pypi-user.txt").read_text().split()
    venv = python_environment()
    if (venv / "bin/python").is_file() and read_json(venv / ".cerelac.json") == python_receipt(requirements):
        requirements = []
    return {"npm": npm, "python": requirements}


def apply(plan, *, run_process, emit, log):
    npm = plan.get("npm", [])
    python = plan.get("python", [])
    if not (npm or python):
        return
    if os.geteuid() == 0:
        raise RuntimeError("User packages must be installed by the regular desktop account.")
    if npm:
        emit("Installing the captured npm tools for this user…")
        run_process(["npm", "install", "--global", "--prefix", str(Path.home() / ".npm-global"),
                     "--no-audit", "--no-fund", *npm], log=log)
    if python:
        venv = python_environment()
        emit("Restoring the captured Python packages in an isolated virtual environment…")
        run_process(["python", "-m", "venv", str(venv)], log=log)
        interpreter = str(venv / "bin/python")
        run_process([interpreter, "-m", "pip", "install", "--disable-pip-version-check", *python], log=log)
        run_process([interpreter, "-m", "pip", "check"], log=log)
        version = subprocess.check_output(
            [interpreter, "-c", 'import sys; print(".".join(map(str, sys.version_info[:2])))'],
            text=True, timeout=10,
        ).strip()
        write_json(venv / ".cerelac.json", python_receipt(python, version))
