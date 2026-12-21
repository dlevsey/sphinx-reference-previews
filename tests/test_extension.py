"""The extension's settings and the files it adds to each page."""

from helpers import page_config, read

import sphinx_reference_previews
from sphinx_reference_previews import CONTENT_SELECTORS

CONF = "extensions = ['sphinx_reference_previews']\n"
PAGES = {
    "index.rst": "Home\n====\n\nSee :doc:`nested/target`.\n\n.. toctree::\n\n   nested/target\n",
    "nested/target.rst": "Target\n======\n\nDetails\n-------\n\nA reference destination.\n",
}
SCRIPTS = (
    "_static/reference-previews/vendor/popper.min.js",
    "_static/reference-previews/vendor/tippy-bundle.umd.min.js",
    "_static/reference-previews/reference-previews.js",
)


def test_content_selectors_are_the_designed_order():
    assert CONTENT_SELECTORS == (
        "article.bd-article", '[itemprop="articleBody"]', 'article[role="main"]',
        'div.body[role="main"]', "article", ".rst-content", '[role="main"]', "main", ".document",
    )


def test_assets_load_in_order_on_root_and_nested_pages(build):
    output = build({"conf.py": CONF, **PAGES})
    for page, prefix in [("index.html", ""), ("nested/target.html", "../")]:
        html = read(output / page)
        assets = ["window.REFERENCE_PREVIEW_CONFIG", *(prefix + script for script in SCRIPTS)]
        offsets = [html.index(asset) for asset in assets]
        assert offsets == sorted(offsets), page
        for asset in assets:
            assert html.count(asset) == 1, (page, asset)
        assert prefix + "_static/reference-previews/reference-previews.css" in html


def test_settings_reach_the_browser(build):
    output = build({
        "conf.py": CONF + "reference_preview_max_width = 620\nreference_preview_delay = 300\n",
        **PAGES,
    })
    config = page_config(read(output / "index.html"))
    assert config == {
        "parentSelector": "",
        "contentSelectors": list(CONTENT_SELECTORS),
        "skipClasses": ["headerlink", "no-preview"],
        "maxWidth": 620,
        "maxHeight": 450,
        "delay": 300,
        "pinDelay": 1000,
        "maxDepth": 3,
        "externalPages": {},
        "runtimeManifest": "",
    }


def test_static_files_are_copied(build):
    output = build({"conf.py": CONF, **PAGES})
    for relative in (*SCRIPTS, "_static/reference-previews/reference-previews.css",
                     "_static/reference-previews/vendor/LICENSE-popper.txt",
                     "_static/reference-previews/vendor/LICENSE-tippy.txt"):
        assert (output / relative).is_file(), relative


def test_disabled_mode_adds_nothing(build):
    output = build({"conf.py": CONF, **PAGES}, "-D", "reference_previews_enabled=0")
    html = read(output / "index.html")
    assert "REFERENCE_PREVIEW_CONFIG" not in html
    assert "reference-previews/" not in html
    assert 'href="nested/target.html"' in html


def test_refuses_to_load_with_sphinx_tippy(build):
    text = build({
        "conf.py": "import os, sys\nsys.path.insert(0, os.path.abspath('.'))\n"
                   "extensions = ['sphinx_tippy', 'sphinx_reference_previews']\n",
        "sphinx_tippy.py": "def setup(app):\n    return {'parallel_read_safe': True}\n",
        **PAGES,
    }, fails=True)
    assert "remove sphinx_tippy" in text


def test_no_tippy_setting_names():
    class App:
        def __init__(self):
            self.names = []

        def add_config_value(self, name, *args, **kwargs):
            self.names.append(name)

        def connect(self, *args, **kwargs):
            pass

    app = App()
    metadata = sphinx_reference_previews.setup(app)
    assert app.names and not [name for name in app.names if "tippy" in name]
    assert metadata["parallel_read_safe"] and metadata["parallel_write_safe"]
    assert metadata["version"] == sphinx_reference_previews.__version__


def test_config_cannot_close_its_script_tag(build):
    output = build({
        "conf.py": CONF + "reference_preview_parent_selector = 'a</script><script>alert(1)//'\n",
        **PAGES,
    })
    html = read(output / "index.html")
    assert "a</script>" not in html
    assert "a\\u003c/script>\\u003cscript>alert(1)//" in html
    assert page_config(html)["parentSelector"] == "a</script><script>alert(1)//"


def test_other_copies_of_the_libraries_can_be_used(build):
    libraries = ["https://unpkg.com/@popperjs/core@2", "https://unpkg.com/tippy.js@6"]
    output = build({"conf.py": CONF + f"reference_preview_js = {libraries!r}\n", **PAGES})
    html = read(output / "index.html")
    for library in libraries:
        assert f'src="{library}"' in html
    assert "reference-previews/vendor/" not in html
    assert html.index(libraries[1]) < html.index("_static/reference-previews/reference-previews.js")


def test_parallel_build(build):
    pages = {f"page{number}.rst": f"Page {number}\n=======\n\nSee :doc:`index`.\n" for number in range(8)}
    toctree = "\n".join(f"   page{number}" for number in range(8))
    build({"conf.py": CONF, "index.rst": f"Home\n====\n\n.. toctree::\n\n{toctree}\n", **pages}, "-j", "2")


def test_non_html_builder_is_untouched(build):
    text_output = build({"conf.py": CONF, **PAGES}, builder="text")
    assert not list(text_output.rglob("reference-previews*"))
    build({"conf.py": CONF + "version = '1'\nepub_copyright = 'test'\n", **PAGES}, builder="epub")
