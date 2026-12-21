"""The documentation in docs/, which is also a working demonstration of the previews."""

from pathlib import Path

from helpers import page_config, read, run_sphinx

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGES = ("index", "demo", "line-ids", "settings", "saved-pages", "dotnet")


def test_the_docs_build_without_warnings(tmp_path):
    output = tmp_path / "html"
    result = run_sphinx(DOCS, output)
    assert result.returncode == 0, result.stdout + result.stderr
    for name in PAGES:
        assert (output / f"{name}.html").is_file(), name
    # The demonstration's saved page is listed, and copied into the built site.
    pages = page_config(read(output / "demo.html"))["externalPages"]
    assert pages == {"https://docs.example.test/guide.html": "saved/example-guide.json"}
    assert (output / "_static" / "saved" / "example-guide.json").is_file()
