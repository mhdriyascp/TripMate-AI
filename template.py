#!/usr/bin/env python3
"""Create an installable Python project with uv, a notebook folder, and a smoke test.

With uv on PATH, run `python3 template.py --name trip-demo --python 3.12`
to create a project in ./trip-demo. Omit --name to use the current directory.
Setup stops if the destination already contains pyproject.toml or .venv.

The example creates src/trip_demo/app.py, tests/test_main.py, and notebooks/.
From the generated directory, run `uv run python -m trip_demo.app` to start
the app or `uv run pytest` to run its test. For interactive notebooks,
select the generated .venv as the kernel.

Edit RUNTIME_PACKAGES below to change the pinned requirements for future
projects. uv records their resolved dependencies in uv.lock and installs
pytest and Ruff in the development dependency group.
"""

import argparse
import keyword
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

# Add one "package-name==version" entry per direct runtime dependency.
RUNTIME_PACKAGES = [
    "ipykernel==7.4.0",
    "python-dotenv==1.2.4",
]


def main():
    """Parse arguments and create a new uv-managed Python project."""

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--name", help="Create a new project folder (default: current directory)"
    )
    parser.add_argument(
        "--python", default="3.12", help="Python version (default: 3.12)"
    )
    args = parser.parse_args()
    if not shutil.which("uv"):
        parser.exit(1, "uv is required. Install it first (macOS: brew install uv).\n")
    root = Path(args.name or ".").resolve()
    package = re.sub(r"[^a-z0-9]+", "_", root.name.lower()).strip("_")
    if not package.isidentifier() or keyword.iskeyword(package):
        parser.error(
            "Choose a project folder name that produces a valid Python package name."
        )
    root.mkdir(parents=True, exist_ok=True)
    if (root / "pyproject.toml").exists() or (root / ".venv").exists():
        parser.exit(1, "Existing project detected; refusing to modify it.\n")

    def uv(*command):
        """Run a checked uv command inside the new project directory."""

        print("+ uv", *command, flush=True)
        subprocess.run(["uv", *command], cwd=root, check=True)

    def write(relative, content="", private=False):
        """Write a UTF-8 file relative to root, skipping existing files.

        Set private=True for .env to request owner-only read/write permissions.
        """

        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if private:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    file.write(content)
            else:
                with path.open("x", encoding="utf-8") as file:
                    file.write(content)
            print(f"Created {relative}")
        except FileExistsError:
            print(f"Skipped existing {relative}")

    # Read the installed interpreter's exact version for the .python-version pin.
    uv("venv", "--python", args.python)
    venv_python = (
        root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    version = subprocess.check_output(
        [str(venv_python), "-c", "import platform; print(platform.python_version())"],
        cwd=root,
        text=True,
    ).strip()
    print(f"Virtual environment Python: {version}", flush=True)
    uv(
        "init",
        "--bare",
        "--lib",
        "--build-backend",
        "hatch",
        "--name",
        package.replace("_", "-"),
        "--author-from",
        "none",
        "--python",
        str(venv_python),
        "--no-workspace",
    )
    uv("python", "pin", version)
    ignore = """# Secrets\n.env\n.env.*\n!sample.env\n!.env.example\n\n# Python\n.venv/\n__pycache__/\n*.py[cod]\n.pytest_cache/\n.ruff_cache/\n.mypy_cache/\n.coverage\nhtmlcov/\n.ipynb_checkpoints/\nbuild/\ndist/\n*.egg-info/\n*.log\n.DS_Store\n"""
    if (root / ".gitignore").exists():
        with (root / ".gitignore").open("a", encoding="utf-8") as file:
            file.write("\n" + ignore)
    else:
        write(".gitignore", ignore)
    env = "APP_ENV=development\nDEBUG=true\nLOG_LEVEL=INFO\nOLLAMA_MODEL=qwen3:1.7b\n"
    write("sample.env", env)
    write(".env", env, private=True)
    write("notebooks/.gitkeep")
    write("tests/__init__.py")
    write(f"src/{package}/__init__.py")
    write(
        f"src/{package}/app.py",
        """import os

from dotenv import load_dotenv


def main():
    load_dotenv()
    print(f"Environment: {os.getenv('APP_ENV', 'development')}")


if __name__ == "__main__":
    main()
""",
    )
    write(
        "tests/test_main.py",
        f"""from {package}.app import main


def test_main(capsys, monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    main()
    assert capsys.readouterr().out.strip() == "Environment: testing"
""",
    )
    run_command = f"uv run python -m {package}.app"
    write(
        "README.md",
        f"""# {root.name}

## Setup

```bash
uv sync
source .venv/bin/activate
{run_command}
uv run pytest
uv run ruff check .
```

On a fresh clone, copy `sample.env` to `.env` to customize local settings.
Keep reusable code in `src/{package}/` and experiments in `notebooks/`.
Select the project's `.venv` as your notebook kernel to import `{package}`.

## Dependencies

Keep direct runtime dependencies in `requirements.txt`. Run
`uv add -r requirements.txt` to add them to the project. The full dependency
tree is recorded in `uv.lock`.
""",
    )
    write("requirements.txt", "\n".join(RUNTIME_PACKAGES) + "\n")
    uv("add", *RUNTIME_PACKAGES)
    uv("add", "--dev", "pytest", "ruff")
    uv("sync")
    subprocess.run([str(venv_python), "--version"], cwd=root, check=True)
    print(f"\nProject ready: {root}")
    if root != Path.cwd():
        print(f"cd {shlex.quote(str(root))}")
    print("source .venv/bin/activate")
    print(run_command)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(
            f"Setup stopped: command failed ({exc.returncode}). Partial files may remain.",
            file=sys.stderr,
        )
        sys.exit(exc.returncode)
