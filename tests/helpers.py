"""Helpers for the tests: write a small Sphinx project and build it in a separate process."""

import json
import os
import subprocess
import sys
from pathlib import Path

import sphinx_reference_previews

# The folder that holds the package, so the build process imports this same copy of it.
PACKAGE_ROOT = str(Path(sphinx_reference_previews.__file__).resolve().parent.parent)


class BuildFailed(AssertionError):
    pass


def write_project(folder, files):
    for relative, text in files.items():
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")


def run_sphinx(source, output, *options, builder="html"):
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, [PACKAGE_ROOT, environment.get("PYTHONPATH")]))
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "sphinx", "-W", "--keep-going", "-q", "-b", builder,
         "-d", str(Path(output).parent / (Path(output).name + "-doctrees")),
         *options, str(source), str(output)],
        capture_output=True, text=True, env=environment,
    )


def page_config(html):
    """The settings object the extension wrote into a built page."""
    payload = html.split("window.REFERENCE_PREVIEW_CONFIG = ", 1)[1].split(";</script>", 1)[0]
    return json.loads(payload)


def read(path):
    return Path(path).read_text(encoding="utf-8")
