"""The build fixture: write a small Sphinx project and build it in a separate process."""

import pytest

from helpers import BuildFailed, run_sphinx, write_project


@pytest.fixture
def build(tmp_path):
    """build(files, *options, builder="html", fails=False) -> the output folder.

    `files` maps paths in the project to their text; conf.py must be among them.
    With fails=True the build must fail, and its output text is returned instead.
    """
    counter = iter(range(1000))

    def run(files, *options, builder="html", fails=False, source=None, output=None):
        number = next(counter)
        source = source or tmp_path / f"src{number}"
        write_project(source, files)
        output = output or tmp_path / f"out{number}"
        result = run_sphinx(source, output, *options, builder=builder)
        text = result.stdout + result.stderr
        if fails:
            if result.returncode == 0:
                raise BuildFailed(f"the build passed but should have failed:\n{text}")
            return text
        if result.returncode:
            raise BuildFailed(text)
        return output

    return run
