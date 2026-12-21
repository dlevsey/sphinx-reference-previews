"""Saved copies of pages on other sites, listed in a manifest the build reads."""

import json

import pytest
from helpers import page_config, read

CONF = "extensions = ['sphinx_reference_previews']\n"
PAGES = {
    "index.rst": "Home\n====\n\nSee the `guide <https://docs.example.test/guide.html>`_.\n\n"
                 ".. toctree::\n\n   nested/target\n",
    "nested/target.rst": "Target\n======\n\nA page in a folder.\n",
}
SNAPSHOT = json.dumps({"url": "https://docs.example.test/guide.html",
                       "fetchedAt": "2026-12-01T00:00:00Z", "html": "<p>Saved.</p>"})


def manifest_conf(path):
    return CONF + "html_static_path = ['_static']\n" + f"reference_preview_external_manifest = {path!r}\n"


def test_manifest_entries_reach_the_browser(build):
    output = build({
        "conf.py": manifest_conf("_static/saved/manifest.json"),
        "_static/saved/manifest.json": json.dumps({
            "https://docs.example.test/guide.html": "guide.json",
            "https://unavailable.example.test/": None,
        }),
        "_static/saved/guide.json": SNAPSHOT,
        **PAGES,
    })
    config = page_config(read(output / "index.html"))
    assert config["externalPages"] == {
        "https://docs.example.test/guide.html": "saved/guide.json",
        "https://unavailable.example.test/": None,
    }
    assert (output / "_static/saved/guide.json").is_file()


def test_manifest_in_a_static_folder_with_another_name(build):
    output = build({
        "conf.py": "extensions = ['sphinx_reference_previews']\nhtml_static_path = ['static']\n"
                   "reference_preview_external_manifest = 'static/saved/manifest.json'\n",
        "static/saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "guide.json"}),
        "static/saved/guide.json": SNAPSHOT,
        **PAGES,
    })
    for page in ("index.html", "nested/target.html"):
        config = page_config(read(output / page))
        assert config["externalPages"] == {"https://docs.example.test/guide.html": "saved/guide.json"}
    assert (output / "_static/saved/guide.json").is_file()
    assert (output / "_static/reference-previews/reference-previews.js").is_file()


def test_manifest_outside_static_is_refused(build):
    text = build({
        "conf.py": manifest_conf("saved/manifest.json"),
        "saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "guide.json"}),
        "saved/guide.json": SNAPSHOT,
        "_static/keep.txt": "",
        **PAGES,
    }, fails=True)
    assert "saved/manifest.json" in text
    assert "html_static_path" in text


def test_manifest_with_missing_file_is_refused(build):
    text = build({
        "conf.py": manifest_conf("_static/saved/manifest.json"),
        "_static/saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "missing.json"}),
        **PAGES,
    }, fails=True)
    assert "_static/saved/manifest.json" in text
    assert "missing.json" in text


@pytest.mark.parametrize("url", ["http://docs.example.test/guide.html",
                                 "https://docs.example.test/guide.html#part"])
def test_manifest_with_http_or_fragment_url_is_refused(build, url):
    text = build({
        "conf.py": manifest_conf("_static/saved/manifest.json"),
        "_static/saved/manifest.json": json.dumps({url: "guide.json"}),
        "_static/saved/guide.json": SNAPSHOT,
        **PAGES,
    }, fails=True)
    assert "_static/saved/manifest.json" in text
    assert url in text


def test_incremental_build_picks_up_a_changed_manifest(build, tmp_path):
    source, output = tmp_path / "site", tmp_path / "html"
    build({
        "conf.py": manifest_conf("_static/saved/manifest.json"),
        "_static/saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "guide.json"}),
        "_static/saved/guide.json": SNAPSHOT,
        **PAGES,
    }, source=source, output=output)
    assert "saved/guide.json" in read(output / "nested/target.html")

    # Only the saved pages change, as when the save command runs again.
    build({
        "_static/saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "refreshed.json"}),
        "_static/saved/refreshed.json": SNAPSHOT,
    }, source=source, output=output)
    for page in ("index.html", "nested/target.html"):
        config = page_config(read(output / page))
        assert config["externalPages"] == {"https://docs.example.test/guide.html": "saved/refreshed.json"}


def test_runtime_manifest_reaches_the_browser(build):
    output = build({"conf.py": CONF + "reference_preview_runtime_manifest = 'dotnet-previews/manifest.json'\n",
                    **PAGES})
    assert page_config(read(output / "index.html"))["runtimeManifest"] == "dotnet-previews/manifest.json"


@pytest.mark.parametrize("value", ["../x.json", "/x.json", "x.txt", "..\\x.json", "https://elsewhere.test/x.json"])
def test_runtime_manifest_outside_static_is_refused(build, value):
    text = build({"conf.py": CONF + f"reference_preview_runtime_manifest = {value!r}\n", **PAGES}, fails=True)
    assert "reference_preview_runtime_manifest" in text
    assert value in text
