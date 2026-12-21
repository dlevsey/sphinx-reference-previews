"""Sphinx settings for the documentation of sphinx-reference-previews, which is also a
demonstration of its previews."""

import os
import sys

# Build with the package in this folder's parent, and with the small extension in _ext.
sys.path.insert(0, os.path.abspath("../src"))
sys.path.insert(0, os.path.abspath("_ext"))

from sphinx_reference_previews import __version__  # noqa: E402

project = "sphinx-reference-previews"
author = "Dylan Levsey"
copyright = "2026, Dylan Levsey"
version = release = __version__

extensions = ["sphinx_reference_previews", "line_ids"]
exclude_patterns = ["_build"]

html_theme = "alabaster"
html_static_path = ["_static"]

# The saved copy of a page on another site that the demonstration page links to.
reference_preview_external_manifest = "_static/saved/manifest.json"
