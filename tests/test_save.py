"""The save command: trimmed copies of pages on other sites, for the previews of links to them.

The site rules below are test data. Each made-up host is named after the kind of site whose
markup its tests copy; none of the credits describe a real site.
"""

import json
from email.message import Message
from pathlib import Path
from urllib.error import URLError

import pytest

pytest.importorskip("bs4")

from sphinx_reference_previews import __version__, cli, save  # noqa: E402


def credit(name, holder="Example Org.", license="CC BY 4.0"):
    return {"name": name, "holder": holder, "license": license,
            "licenseUrl": "https://licenses.example.test/" + license.replace(" ", "-")}


SITE_RULES = {
    # Docusaurus, as on playwright.dev.
    "docusaurus.example.test": {
        "content": ".theme-doc-markdown",
        # Heading anchors, tab names, tabs that are not showing, the video, and the mock
        # browser around each HTML sample (the sample's markup stays).
        "drop": ".hash-link, [role='tablist'], [role='tabpanel'][hidden], "
                "[class*='videoContainer'], .html-card-page, div:has(> [class*='addressBar_'])",
        "credit": credit("Docusaurus Example documentation"),
    },
    # Hugo with the Docsy theme, as on selenium.dev.
    "docsy.example.test": {
        "content": ".td-content",
        "drop": "header.article-meta, .td-page-meta__lastmod",
        "credit": credit("Docsy Example documentation", license="Apache License 2.0"),
    },
    # Many documentation sets on one site, each under a licence of its own, served under a
    # language part such as /en-us/ (as on Microsoft Learn).
    "learn.example.test": {
        "paths": ["/edge/", "/visualstudio/", "/azure/static-web-apps/"],
        "content": "main div.content",
        "drop": "[role='tablist'], [role='tabpanel'][hidden]",
        "credit": credit("Learn Example documentation"),
    },
    # READMEs on a code host: every repository has its own owner and licence (as on GitHub).
    "code.example.test": {
        "paths": ["/team/first-tool", "/team/second-tool"],
        "content": "article.markdown-body",
        "drop": "a.anchor",
        "credits": {
            "/team/first-tool": credit("First tool documentation", "First Team", "MIT License"),
            "/team/second-tool": credit("Second tool documentation", "Second Team", "MIT License"),
        },
    },
    # Sphinx sites in four themes.
    "pydata.example.test": {
        "content": "article.bd-article",
        "drop": ".toctree-wrapper",
        "credit": credit("PyData Example documentation", license="MIT License"),
    },
    "book.example.test": {
        # Its home page has no title; the sections below its text only list other pages,
        # and the first of their headings would become the title of the preview.
        "content": "article.bd-article",
        "drop": "a.headerlink, .ablog__blog_comments, #topic-areas, #example-pages, #inspiration",
        "credit": credit("Book Example documentation", license="BSD 3-Clause License"),
    },
    "alabaster.example.test": {
        "content": 'div.body[role="main"]',
        "drop": "a.headerlink",
        "credit": credit("Alabaster Example documentation", license="BSD 2-Clause License"),
    },
    "rtd.example.test": {
        # Its link to its Mastodon account is hidden by a style that the saved copy loses.
        "content": 'div[itemprop="articleBody"]',
        "drop": 'a.headerlink, .toctree-wrapper, a[rel~="me"]',
        "credit": credit("RTD Example documentation", license="MIT License"),
    },
    "furo.example.test": {
        "content": 'article[role="main"]',
        "drop": "a.headerlink",
        "credit": credit("Furo Example documentation", license="BSD License"),
    },
    # Pages built with generated class names, found by the part of a class that stays
    # the same (as on docs.github.com and docs.npmjs.com).
    "primer.example.test": {
        "content": "main#main-content",
        "drop": "[class*='HomePageHero_searchRow']",
        "credit": credit("Primer Example documentation"),
    },
    "gatsby.example.test": {
        "content": "div[class*='layout-module--Box--']",
        "drop": "#skip-to-content, [class*='variant-select-module'], "
                "[class*='table-of-contents-module'], [class*='page-footer-module']",
        "credit": credit("Gatsby Example documentation"),
    },
    # A handbook whose next-page link and contributors list sit under the article (as on
    # typescriptlang.org).
    "handbook.example.test": {
        "content": "#handbook-content",
        "drop": "aside.handbook-toc, div.whitespace-tight",
        "credit": credit("Handbook Example documentation"),
    },
}

DOCUSAURUS = "https://docusaurus.example.test/docs/pom"
DOCSY = "https://docsy.example.test/documentation/test_practices/encouraged/page_object_models/"
LEARN = "https://learn.example.test/en-us/edge/devtools/ie-mode/"
FIRST_TOOL = "https://code.example.test/team/first-tool"
SECOND_TOOL = "https://code.example.test/team/second-tool"
PYDATA = "https://pydata.example.test/en/latest/"
BOOK = "https://book.example.test/en/stable/"
ALABASTER = "https://alabaster.example.test/en/master/"
RTD = "https://rtd.example.test/platform/stable/"
FURO = "https://furo.example.test/en/latest/readthedocs.html"
PRIMER = "https://primer.example.test/en/actions"
GATSBY = "https://gatsby.example.test/cli/v12/using-npm/scripts/"
HANDBOOK = "https://handbook.example.test/docs/handbook/intro.html"


@pytest.fixture(scope="module")
def sites(tmp_path_factory):
    path = tmp_path_factory.mktemp("rules") / "sites.json"
    path.write_text(json.dumps(SITE_RULES), encoding="utf-8")
    return save.load_sites(path)


@pytest.fixture
def saved(sites):
    def snapshot(url, html):
        return save.page_snapshot(url, html, "2026-12-03T00:00:00+00:00", sites)
    return snapshot


def rule_credit(url):
    host = url.split("/")[2]
    return SITE_RULES[host]["credit"]


class FakeResponse:
    def __init__(self, url, body, content_type="text/html; charset=utf-8"):
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.body = body.encode("utf-8") if isinstance(body, str) else body

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *details):
        return False


class FakeWeb:
    """The pages a test's network serves: pages[url] is HTML, a FakeResponse or an error."""

    def __init__(self):
        self.pages = {}
        self.requests = []

    def urlopen(self, request, timeout=None):
        self.requests.append(request)
        page = self.pages.get(request.full_url)
        if page is None:
            raise URLError("not found")
        if isinstance(page, Exception):
            raise page
        if isinstance(page, FakeResponse):
            return page
        return FakeResponse(request.full_url, page)


@pytest.fixture
def web(monkeypatch):
    fake = FakeWeb()
    monkeypatch.setattr(save, "urlopen", fake.urlopen)
    return fake


# Any page --------------------------------------------------------------------------------

def test_article_extraction_preserves_sections_and_rebases_links():
    html = save.extract_article(
        '<main><nav>Sidebar</nav><article class="bd-article">'
        '<section id="details"><h1>Details</h1>'
        '<a href="../other.html#section">Related</a>'
        '</section></article></main>',
        "https://docs.example.test/manual/page.html",
    )
    assert 'id="details"' in html
    assert 'href="https://docs.example.test/other.html#section"' in html
    assert "Sidebar" not in html
    assert "bd-article" not in html


def test_saved_copies_have_no_pictures_but_their_descriptions():
    # A copy loads nothing from the other site: a picture becomes the text that describes it.
    html = save.extract_article(
        '<article><h1>Guide</h1>'
        '<p>Before <img src="a.png" alt="the recorder window"> after.</p>'
        '<p><a href="big.png"><img src="small.png" alt="A diagram"></a><img src="line.png" alt="">'
        '<img src="dot.png"></p>'
        '<picture><source srcset="wide.webp" media="(min-width: 800px)"><img src="b.png" alt="a chart"></picture>'
        '<p><image src="old.png" alt="an old picture"> stays.</p>'
        '<noscript><img src="c.png" alt="a fallback"></noscript>'
        '<table background="bg.png"><tr><td background="cell.png">Cell</td></tr></table>'
        '<video src="v.mp4" poster="p.png"><track src="t.vtt"></video><source src="stray.mp4">'
        '</article>',
        "https://docs.example.test/",
    )
    for loads in ["<img", "<image", "<picture", "<source", "<video", "<track",
                  "background=", "src=", "srcset=", "poster="]:
        assert loads not in html, loads
    assert "<p>Before the recorder window after.</p>" in html
    assert '<p><a href="https://docs.example.test/big.png">A diagram</a></p>' in html
    assert "a chart" in html
    assert "<p>an old picture stays.</p>" in html
    assert "<noscript>a fallback</noscript>" in html
    assert "<td>Cell</td>" in html


def test_saved_markup_is_passive():
    html = save.extract_article(
        '<article><h1>Guide</h1><script>alert(1)</script>'
        '<form><button>Send</button></form><iframe src="https://example.test"></iframe>'
        '<img src="image.png" onerror="alert(1)" style="position:fixed" srcset="bad.png 2x">'
        '<a href="javascript:alert(1)" ping="https://example.test">Link</a>'
        '<svg><a xlink:href="javascript:alert(1)">SVG</a></svg></article>',
        "https://docs.example.test/",
    )
    for forbidden in ["script", "form", "button", "iframe", "onerror", "style=", "srcset",
                      "javascript:", "ping=", "svg"]:
        assert forbidden not in html


def test_page_of_a_sphinx_theme_keeps_only_its_article():
    # Pages of sites with no rule are read like the previews read this site's pages.
    html = save.extract_article(
        '<div class="rst-content"><nav class="breadcrumbs">Home</nav>'
        '<div itemprop="articleBody"><section id="intro"><h1>Intro</h1><p>Text.</p></section></div>'
        '<footer>Built with Sphinx</footer></div>',
        "https://docs.example.test/intro.html",
    )
    assert "Text." in html
    assert "Home" not in html
    assert "Built with Sphinx" not in html


def test_saved_copy_of_an_unlisted_site_keeps_its_markup_and_has_no_credit(saved):
    snapshot = saved(
        "https://docs.example.test/guide.html",
        '<article><h1>Guide</h1><div class="highlight"><pre><span class="k">def</span> run(): ...</pre>'
        '</div></article>',
    )
    assert "credit" not in snapshot
    assert '<span class="k">def</span>' in snapshot["html"]


def test_page_without_an_article_is_refused():
    with pytest.raises(ValueError):
        save.extract_article("<div><p>No article here.</p></div>", "https://docs.example.test/")


# Sites with a rule -----------------------------------------------------------------------

def test_tabbed_example_saves_only_the_tab_that_is_showing(saved):
    html = saved(
        DOCUSAURUS,
        '<article><div class="theme-doc-markdown markdown"><header><h1>Page object models</h1></header>'
        '<div class="tabs-container"><ul class="tabs" role="tablist">'
        '<li role="tab">Test</li><li role="tab">Library</li></ul>'
        '<div><div role="tabpanel"><p>Shown variant</p></div>'
        '<div role="tabpanel" hidden=""><p>Hidden variant</p></div></div></div>'
        '</div></article>',
    )["html"]
    assert "Shown variant" in html
    assert "Hidden variant" not in html
    assert "Library" not in html


@pytest.mark.parametrize("source, want", [
    pytest.param(  # One element per line, ending in a line break element.
        '<pre class="prism-code" tabindex="0"><code><div class="token-line">'
        '<span class="token keyword">await</span><span class="token plain"> page</span><br></div>'
        '<div class="token-line"><span class="token plain">  .click();</span><br></div></code></pre>',
        "<pre><code>await page\n  .click();\n</code></pre>",
        id="docusaurus"),
    pytest.param(  # The line ends are already in the text.
        '<pre tabindex="0"><code class="language-java"><span><span>public class Login {\n</span></span>'
        '<span><span>}\n</span></span></code></pre>',
        "<pre><code>public class Login {\n}\n</code></pre>",
        id="hugo"),
    pytest.param(  # One element per line, with nothing between two lines.
        '<pre class="prism-code" tabindex="0"><div class="token-line"><span class="token plain">{</span></div>'
        '<div class="token-line"><span class="token plain">  "scripts": {}</span></div>'
        '<div class="token-line"><span class="token plain">}</span></div></pre>',
        '<pre><code>{\n  "scripts": {}\n}\n</code></pre>',
        id="gatsby"),
])
def test_highlighted_code_is_saved_as_plain_lines(saved, source, want):
    html = saved(
        DOCUSAURUS,
        f'<article><div class="theme-doc-markdown"><h1>Locators</h1>{source}</div></article>',
    )["html"]
    assert want in html


def test_docusaurus_page_drops_anchor_stubs_video_and_demo_browser(saved):
    html = saved(
        DOCUSAURUS,
        '<article><div class="theme-doc-markdown"><h1>Locators</h1>'
        '<h2 id="quick-guide">Quick Guide<a class="hash-link" href="#quick-guide">#</a></h2>'
        '<div class="videoContainer_NvH5"><article class="yt-lite" data-title="Video title"></article></div>'
        '<div class="card_GRg2"><div class="header_XfNy">'
        '<div class="addressBar_X0Gc">http://localhost:3000</div></div>'
        '<div class="body_ikuQ"><div class="html-card-page"><div>Rendered sample</div></div>'
        '<div class="html-card-code"><pre><code>&lt;button&gt;Sign in&lt;/button&gt;</code></pre></div>'
        '</div></div></div></article>',
    )["html"]
    assert '<h2 id="quick-guide">Quick Guide</h2>' in html
    assert "&lt;button&gt;Sign in&lt;/button&gt;" in html
    for unwanted in ["hash-link", "localhost:3000", "Rendered sample", "yt-lite"]:
        assert unwanted not in html


def test_link_to_a_heading_previews_that_heading_and_the_text_under_it(saved):
    # A preview of a link to #part shows the section around the heading, as on a Sphinx page.
    html = saved(
        DOCUSAURUS,
        '<article><div class="theme-doc-markdown"><header><h1>Test use options</h1></header>'
        '<p>Introduction.</p>'
        '<h2 id="basic-options">Basic Options</h2><p>Basic text.</p>'
        '<h3 id="more">More</h3><p>More text.</p>'
        '<h2 id="recording-options">Recording Options</h2><p>Keep a trace.</p>'
        '</div></article>',
    )["html"]
    assert ('<section><h2 id="basic-options">Basic Options</h2><p>Basic text.</p>'
            '<section><h3 id="more">More</h3><p>More text.</p></section></section>') in html
    assert '<section><h2 id="recording-options">Recording Options</h2><p>Keep a trace.</p></section>' in html
    assert "<p>Introduction.</p>" in html


def test_page_with_generated_class_names_keeps_its_landing_text(saved):
    snapshot = saved(
        PRIMER,
        '<main id="main-content"><div><section id="landing" class="HomePageHero_hero__HK_fL">'
        '<h1>Actions documentation</h1><p>Automate your workflows.</p>'
        '<button class="HomePageHero_searchRow__VtjwP">Search for anything...</button></section>'
        '<div class="LandingCarousel_carousel__LU_Yg"><h2>Recommended</h2>'
        '<a href="/en/actions/get-started/quickstart">Quickstart for Actions</a></div></div></main>',
    )
    html = snapshot["html"]
    assert snapshot["credit"] == rule_credit(PRIMER)
    assert "Actions documentation" in html
    assert 'href="https://primer.example.test/en/actions/get-started/quickstart"' in html
    assert "Search for anything" not in html


def test_handbook_page_keeps_its_text_without_the_page_tools(saved):
    snapshot = saved(
        HANDBOOK,
        '<main role="main"><div id="handbook-content" role="article"><h1>The Handbook</h1>'
        '<article><div class="whitespace raised"><div class="markdown">'
        '<h2 id="about-this-handbook">About this Handbook</h2><p>A static typechecker.</p></div></div>'
        '<aside class="handbook-toc"><h5>On this page</h5></aside></article>'
        '<div class="whitespace-tight raised"><a href="/docs/handbook/2/basic-types.html">Next</a></div>'
        '<div class="whitespace-tight raised"><p>Contributors to this page</p></div></div></main>',
    )
    html = snapshot["html"]
    assert snapshot["credit"] == rule_credit(HANDBOOK)
    assert "<h1>The Handbook</h1>" in html
    assert '<h2 id="about-this-handbook">About this Handbook</h2>' in html
    for unwanted in ["On this page", "Next", "Contributors"]:
        assert unwanted not in html


def test_read_the_docs_theme_page_keeps_its_article(saved):
    snapshot = saved(
        RTD,
        '<div role="main" class="document"><div itemprop="articleBody">'
        '<div class="toctree-wrapper compound"></div>'
        '<a href="https://social.example.test/@docs" rel="me" style="display: none">Mastodon</a>'
        '<section id="documentation-simplified"><h1>Documentation simplified'
        '<a class="headerlink" href="#documentation-simplified">¶</a></h1>'
        '<p>Building, versioning and hosting of your docs.</p></section></div>'
        '<footer><p>Last updated</p></footer></div>',
    )
    html = snapshot["html"]
    assert snapshot["credit"] == rule_credit(RTD)
    assert "Building, versioning and hosting of your docs." in html
    for unwanted in ["headerlink", "Last updated", "Mastodon", "toctree-wrapper"]:
        assert unwanted not in html


def test_page_found_by_part_of_a_class_keeps_its_text_without_page_tools(saved):
    snapshot = saved(
        GATSBY,
        '<div class="layout-module--Box_2--0f1e2"><aside>Site menu</aside>'
        '<div class="layout-module--Box--be0a1"><div class="layout-module--Box_3--da612">'
        '<nav><ol><li>Using Scripts</li></ol></nav><h1>Scripts</h1>'
        '<div class="layout-module--Box_4--ca368">How the "scripts" field is handled</div></div>'
        '<div id="skip-to-content"></div>'
        '<div class="variant-select-module--Box_1--482fb"><p>Select CLI Version:</p></div>'
        '<div class="table-of-contents-module--tocMobile--def6a"><details><summary>Table of contents</summary>'
        '</details></div><h2 id="description">Description</h2><p>The "scripts" property.</p>'
        '<div class="page-footer-module--Box_1--91805"><a href="/edit">Edit this page</a></div>'
        '</div></div>',
    )
    html = snapshot["html"]
    assert snapshot["credit"] == rule_credit(GATSBY)
    assert "<h1>Scripts</h1>" in html
    assert 'How the "scripts" field is handled' in html
    assert '<section><h2 id="description">Description</h2><p>The "scripts" property.</p></section>' in html
    for unwanted in ["Site menu", "Using Scripts", "skip-to-content", "Select CLI Version",
                     "Table of contents", "Edit this page"]:
        assert unwanted not in html


def test_home_page_without_a_title_keeps_its_description_and_no_heading(saved):
    # The page has no title of its own. Its first heading is over a list of the site's other
    # pages, and a popup takes its title from the first heading, or from the link's text.
    snapshot = saved(
        BOOK,
        '<main><article class="bd-article"><p>A Sphinx theme with a clean design.</p>'
        '<section id="topic-areas"><h1>Topic areas<a class="headerlink" href="#topic-areas">#</a></h1>'
        '<div class="toctree-wrapper"><ul><li>Get started</li></ul></div></section>'
        '<section id="example-pages"><h1>Example pages</h1></section>'
        '<section id="inspiration"><h1>Inspiration</h1></section></article></main>',
    )
    assert snapshot["credit"] == rule_credit(BOOK)
    assert snapshot["html"] == "<article><p>A Sphinx theme with a clean design.</p></article>"


def test_furo_page_keeps_its_sections(saved):
    snapshot = saved(
        FURO,
        '<div class="content"><div class="content-icon-container">View this page</div>'
        '<article role="main"><section id="running-on-read-the-docs">'
        '<h1>Running on Read the Docs<a class="headerlink" href="#running-on-read-the-docs">#</a></h1>'
        '<section id="generating-doxygen-xml-files"><h2>Generating Doxygen XML Files</h2>'
        '<p>Generate them before Sphinx starts.</p></section></section></article>'
        '<footer>Copyright</footer></div>',
    )
    html = snapshot["html"]
    assert snapshot["credit"] == rule_credit(FURO)
    assert "<h1>Running on Read the Docs</h1>" in html
    assert '<section id="generating-doxygen-xml-files">' in html
    for unwanted in ["View this page", "headerlink", "Copyright"]:
        assert unwanted not in html


def test_docsy_page_keeps_the_document_without_page_tools(saved):
    html = saved(
        DOCSY,
        '<main role="main"><nav class="td-breadcrumbs">Documentation</nav>'
        '<div class="td-content"><h1>Page object models</h1><p>Overview text.</p>'
        '<div class="td-page-meta__lastmod">Last modified September 16, 2026</div></div>'
        '<div class="td-page-meta"><a href="/edit">Edit this page</a></div></main>',
    )["html"]
    assert "<h1>Page object models</h1>" in html
    assert "Overview text." in html
    assert "Last modified" not in html
    assert "Edit this page" not in html


def test_page_in_two_content_blocks_joins_its_title_and_its_body(saved):
    html = saved(
        LEARN,
        '<main><div class="content"><h1 id="title">Use DevTools in IE mode</h1></div>'
        '<div id="summary">Summarize this article for me</div>'
        '<div class="content"><p>Body paragraph.</p></div>'
        '<section>Was this page helpful?</section></main>',
    )["html"]
    assert html.index("Use DevTools in IE mode") < html.index("Body paragraph.")
    assert "Summarize this article" not in html
    assert "Was this page helpful" not in html


def test_content_block_inside_another_is_saved_once_in_reading_order(saved):
    html = saved(
        LEARN,
        '<main><div class="content"><h1>Title</h1></div>'
        '<div class="content"><p>Before</p><div class="content"><p>Inside</p></div><p>After</p></div></main>',
    )["html"]
    assert html.count("Inside") == 1
    assert html.index("Before") < html.index("Inside") < html.index("After")


def test_page_keeps_the_product_version_in_its_address(saved):
    html = saved(
        "https://learn.example.test/en-us/visualstudio/javascript/tutorial?view=visualstudio",
        '<main><div class="content"><h1>Tutorial</h1>'
        '<div data-moniker="visualstudio"><p>Current steps</p></div>'
        '<div data-moniker="vs-2022"><p>Older steps</p></div>'
        '<div data-moniker="vs-2022 visualstudio"><p>Shared steps</p></div></div></main>',
    )["html"]
    assert "Current steps" in html
    assert "Shared steps" in html
    assert "Older steps" not in html


@pytest.mark.parametrize("url", [
    "https://learn.example.test/en-us/azure/static-web-apps/overview",
    "https://learn.example.test/visualstudio/ide/",
    "https://learn.example.test/edge/devtools/",
])
def test_pages_under_a_listed_path_are_accepted(saved, url):
    html = saved(url, '<main><div class="content"><h1>Overview</h1></div></main>')["html"]
    assert "Overview" in html


@pytest.mark.parametrize("url", [
    "https://learn.example.test/en-us/azure/app-service/overview",  # a set whose licence was not read
    "https://code.example.test/team/third-tool",                    # another repository
    "https://code.example.test/team/first-tool-fork",               # a name that only starts the same
])
def test_pages_outside_the_listed_paths_are_refused(saved, url):
    with pytest.raises(ValueError, match="paths"):
        saved(url, '<main><div class="content"><article class="markdown-body"><h1>Overview</h1>'
                   '</article></div></main>')


def test_page_under_a_listed_path_with_more_after_it_is_accepted(saved):
    html = saved(FIRST_TOOL + "/blob/main/docs/usage.md",
                 '<main><article class="markdown-body"><h1>Usage</h1></article></main>')["html"]
    assert "Usage" in html


def test_pydata_page_keeps_its_sections_without_empty_contents_lists(saved):
    html = saved(
        PYDATA,
        '<main><article class="bd-article"><section id="overview">'
        '<h1>Overview<a class="headerlink" href="#overview">#</a></h1>'
        '<p>A Sphinx and Docutils extension.</p>'
        '<div class="toctree-wrapper compound">\n</div></section></article></main>',
    )["html"]
    assert '<section id="overview">' in html
    assert "A Sphinx and Docutils extension." in html
    assert "toctree-wrapper" not in html
    assert "headerlink" not in html


def test_readme_keeps_its_text_without_permalinks_or_copy_buttons(saved):
    html = saved(
        FIRST_TOOL,
        '<main><article class="markdown-body entry-content" itemprop="text">'
        '<div class="markdown-heading"><h2 class="heading-element">Why</h2>'
        '<a class="anchor" href="#why" id="user-content-why" aria-label="Permalink: Why">'
        '<svg class="octicon"></svg></a></div>'
        '<p>See <a href="/team/first-tool/blob/main/notes" data-hovercard-url="/hc">here</a>.</p>'
        '<div class="highlight" data-snippet-clipboard-copy-content="pip install first-tool">'
        '<pre><span class="pl-s1">pip</span> install first-tool</pre></div>'
        '</article></main>',
    )["html"]
    assert "Why</h2>" in html
    assert "Permalink" not in html
    assert "<pre><code>pip install first-tool</code></pre>" in html
    assert 'href="https://code.example.test/team/first-tool/blob/main/notes"' in html
    assert "data-" not in html


def test_readme_heading_takes_the_id_of_its_permalink_and_holds_its_section(saved):
    html = saved(
        SECOND_TOOL,
        '<main><article class="markdown-body entry-content" itemprop="text">'
        '<div class="markdown-heading"><h1 class="heading-element">Second tool</h1>'
        '<a class="anchor" href="#second-tool" id="user-content-second-tool" aria-label="Permalink: Second tool">'
        '<svg class="octicon"></svg></a></div>'
        '<p>A tool.</p>'
        '<div class="markdown-heading"><h2 class="heading-element">Why Markdown?</h2>'
        '<a class="anchor" href="#why-markdown" id="user-content-why-markdown" aria-label="Permalink: Why Markdown?">'
        '<svg class="octicon"></svg></a></div>'
        '<p>Markdown is close to plain text.</p>'
        '<div class="markdown-heading"><h2 class="heading-element">Prerequisites</h2>'
        '<a class="anchor" href="#prerequisites" id="user-content-prerequisites" aria-label="Permalink: Prerequisites">'
        '<svg class="octicon"></svg></a></div>'
        '<p>Python 3.10.</p>'
        '</article></main>',
    )["html"]
    assert ('<section><h2 class="heading-element" id="why-markdown">Why Markdown?</h2>'
            '<p>Markdown is close to plain text.</p></section>') in html
    assert "user-content-" not in html
    assert "Permalink" not in html


@pytest.mark.parametrize("order", [["/", "/handbook/"], ["/handbook/", "/"]])
def test_the_longest_credits_path_that_covers_a_page_gives_its_credit(order):
    whole_site = {**GOOD_CREDIT, "name": "Example Wiki"}
    handbook = {**GOOD_CREDIT, "name": "Example Handbook"}
    credits = {"/": whole_site, "/handbook/": handbook}
    sites = {"wiki.example.test": {"content": "main", "credits": {path: credits[path] for path in order}}}

    def credit(url):
        return save.page_snapshot(url, "<main><p>Text</p></main>", "2026-12-01T12:00:00+00:00", sites)["credit"]

    assert credit("https://wiki.example.test/handbook/start") == handbook
    assert credit("https://wiki.example.test/en-us/handbook/start") == handbook
    assert credit("https://wiki.example.test/news/today") == whole_site


def test_each_listed_path_gets_its_own_credit(saved):
    page = '<main><article class="markdown-body"><h1>Title</h1></article></main>'
    credits = {url: saved(url, page)["credit"] for url in (FIRST_TOOL, SECOND_TOOL)}
    assert credits[FIRST_TOOL] == SITE_RULES["code.example.test"]["credits"]["/team/first-tool"]
    assert credits[SECOND_TOOL] == SITE_RULES["code.example.test"]["credits"]["/team/second-tool"]


def test_alabaster_page_keeps_its_body_without_the_sidebar(saved):
    html = saved(
        ALABASTER,
        '<div class="document"><div class="sphinxsidebar">Navigation</div>'
        '<div class="body" role="main"><section id="sphinx">'
        '<h1>Sphinx<a class="headerlink" href="#sphinx">¶</a></h1>'
        '<p>Create intelligent and beautiful documentation with ease</p></section></div></div>',
    )["html"]
    assert '<section id="sphinx">' in html
    assert "Create intelligent and beautiful documentation" in html
    assert "Navigation" not in html
    assert "headerlink" not in html


def test_listed_site_with_a_changed_layout_is_refused(saved):
    with pytest.raises(ValueError, match="layout"):
        saved(DOCUSAURUS, "<article><h1>New layout</h1><p>Text.</p></article>")


def test_pictures_on_a_listed_site_become_their_descriptions(saved):
    html = saved(
        DOCUSAURUS,
        '<article><div class="theme-doc-markdown"><h1>Test generator</h1>'
        '<p><img alt="The recorder" src="/img/recorder.png" width="2770" height="1940"></p></div></article>',
    )["html"]
    assert "<img" not in html
    assert "<p>The recorder</p>" in html


def test_saved_copy_of_a_listed_site_names_its_source_and_license(saved):
    page = ('<main id="main-content"><article class="bd-article markdown-body">'
            '<div class="theme-doc-markdown td-content content body" role="main">'
            '<h1>Title</h1></div></article></main>')
    for url in (DOCUSAURUS, DOCSY, LEARN, PYDATA, FIRST_TOOL, SECOND_TOOL, ALABASTER, PRIMER):
        credit = saved(url, page)["credit"]
        assert set(credit) == {"name", "holder", "license", "licenseUrl"}, url
        assert all(credit.values()), url
        assert credit["licenseUrl"].startswith("https://"), url


# The site rules file ---------------------------------------------------------------------

def write_rules(tmp_path, rules):
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(rules), encoding="utf-8")
    return path


def test_sites_file_with_unknown_key_is_refused(tmp_path):
    path = write_rules(tmp_path, {"docs.example.test": {"content": "main", "colour": "red"}})
    with pytest.raises(ValueError, match=r"docs\.example\.test.*'colour'"):
        save.load_sites(path)


GOOD_CREDIT = credit("Example documentation")


@pytest.mark.parametrize("rules, words", [
    pytest.param(["docs.example.test"], "JSON object", id="not-an-object"),
    pytest.param({"docs.example.test": "main"}, "JSON object", id="rule-not-an-object"),
    pytest.param({"https://docs.example.test": {"content": "main"}}, "host name", id="address-for-host"),
    pytest.param({"docs.example.test": {"drop": "nav"}}, '"content" is required', id="no-content"),
    pytest.param({"docs.example.test": {"content": 3}}, "CSS selector", id="content-not-text"),
    pytest.param({"docs.example.test": {"content": "main["}}, "CSS selector", id="bad-selector"),
    pytest.param({"docs.example.test": {"content": "main", "paths": ["docs/"]}}, "start with /",
                 id="relative-path"),
    pytest.param({"docs.example.test": {"content": "main", "paths": "/docs/"}}, "list", id="paths-not-list"),
    pytest.param({"docs.example.test": {"content": "main", "credit": {"name": "Docs"}}}, "holder",
                 id="credit-missing-parts"),
    pytest.param({"docs.example.test": {"content": "main",
                                        "credit": {**GOOD_CREDIT, "licenseUrl": "http://x.example.test/"}}},
                 "https://", id="licence-not-https"),
    pytest.param({"docs.example.test": {"content": "main", "credit": {**GOOD_CREDIT, "year": "2026"}}},
                 "'year'", id="credit-unknown-key"),
    pytest.param({"docs.example.test": {"content": "main", "credits": {"docs": GOOD_CREDIT}}},
                 "start with /", id="credits-relative-path"),
])
def test_mistakes_in_the_sites_file_are_refused(tmp_path, rules, words):
    with pytest.raises(ValueError, match=words.replace("[", r"\[")) as caught:
        save.load_sites(write_rules(tmp_path, rules))
    assert str(tmp_path / "sites.json") in str(caught.value)


def test_sites_file_that_is_not_json_is_refused(tmp_path):
    path = tmp_path / "sites.json"
    path.write_text("{'docs.example.test': {}}", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        save.load_sites(path)


# Downloading -----------------------------------------------------------------------------

def test_user_agent_names_the_package(web):
    web.pages["https://docs.example.test/guide.html"] = "<article><h1>Guide</h1></article>"
    save.download("https://docs.example.test/guide.html", {})
    (request,) = web.requests
    assert request.get_header("User-agent") == f"sphinx-reference-previews/{__version__}"
    assert sorted(request.header_items()) == [("User-agent", f"sphinx-reference-previews/{__version__}")]


def test_download_saves_the_article_with_the_time_it_was_read(web, sites):
    web.pages[DOCSY] = '<main><div class="td-content"><h1>Page objects</h1></div></main>'
    snapshot = save.download(DOCSY, sites)
    assert snapshot["url"] == DOCSY
    assert "<h1>Page objects</h1>" in snapshot["html"]
    assert snapshot["credit"] == rule_credit(DOCSY)
    assert snapshot["fetchedAt"].endswith("+00:00")


@pytest.mark.parametrize("url", [
    "http://docs.example.test/guide.html",
    "https://docs.example.test/guide.html#part",
    "https://someone@docs.example.test/guide.html",
    "ftp://docs.example.test/guide.html",
])
def test_download_refuses_addresses_that_are_not_plain_https(web, url):
    with pytest.raises(ValueError, match="https://"):
        save.download(url, {})
    assert web.requests == []


@pytest.mark.parametrize("final", [
    "https://elsewhere.example.test/guide.html",
    "http://docs.example.test/guide.html",
])
def test_download_refuses_a_redirect_off_the_site(web, final):
    web.pages["https://docs.example.test/guide.html"] = FakeResponse(final, "<article>Moved</article>")
    with pytest.raises(ValueError, match="redirected"):
        save.download("https://docs.example.test/guide.html", {})


def test_download_follows_a_redirect_on_the_same_site(web):
    web.pages["https://docs.example.test/old.html"] = FakeResponse(
        "https://docs.example.test/new.html", "<article><h1>New</h1></article>")
    assert save.download("https://docs.example.test/old.html", {})["url"] == "https://docs.example.test/new.html"


def test_download_refuses_a_file_that_is_not_a_page(web):
    web.pages["https://docs.example.test/guide.pdf"] = FakeResponse(
        "https://docs.example.test/guide.pdf", b"%PDF-1.7", "application/pdf")
    with pytest.raises(ValueError, match="HTML"):
        save.download("https://docs.example.test/guide.pdf", {})


def test_download_refuses_a_page_over_4_mib(web):
    big = "<article>" + "x" * (4 * 1024 * 1024) + "</article>"
    web.pages["https://docs.example.test/big.html"] = big
    with pytest.raises(ValueError, match="4 MiB"):
        save.download("https://docs.example.test/big.html", {})


def test_download_reads_the_page_in_its_own_character_set(web):
    web.pages["https://docs.example.test/cafe.html"] = FakeResponse(
        "https://docs.example.test/cafe.html", "<article><p>Café</p></article>".encode("latin-1"),
        "text/html; charset=iso-8859-1")
    assert "Café" in save.download("https://docs.example.test/cafe.html", {})["html"]


# Refreshing a manifest -------------------------------------------------------------------

def test_refresh_preserves_previous_snapshot_if_site_is_unavailable(tmp_path, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "https://docs.example.test/": "previous.json",
        "https://new.example.test/": None,
    }))
    previous = tmp_path / "previous.json"
    previous.write_text('{"html": "previous content"}')

    def fetch(url, sites):
        if "docs.example" in url:
            raise OSError("unavailable")
        return {"url": url, "html": "<article>New content</article>"}

    failures = save.refresh(manifest, fetch=fetch)
    entries = json.loads(manifest.read_text())
    assert failures == ["https://docs.example.test/"]
    assert entries["https://docs.example.test/"] == "previous.json"
    assert "previous content" in previous.read_text()
    saved_copy = json.loads((tmp_path / entries["https://new.example.test/"]).read_text())
    assert "New content" in saved_copy["html"]
    assert "https://docs.example.test/: kept the saved copy (unavailable)" in capsys.readouterr().err


def test_refresh_passes_the_site_rules_to_each_download(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"https://docs.example.test/": None}))
    seen = []

    def fetch(url, sites):
        seen.append(sites)
        return {"url": url, "html": "<article>Text</article>"}

    rules = {"docs.example.test": {"content": "main"}}
    save.refresh(manifest, fetch=fetch, sites=rules)
    assert seen == [rules]


def test_refresh_removes_the_copy_it_replaced(tmp_path):
    manifest = tmp_path / "manifest.json"
    old_copy = tmp_path / ("0" * 24 + ".json")
    old_copy.write_text('{"html": "old"}')
    kept = tmp_path / "notes.json"
    kept.write_text("{}")
    manifest.write_text(json.dumps({"https://docs.example.test/": old_copy.name,
                                    "https://other.example.test/": "notes.json"}))

    def fetch(url, sites):
        return {"url": url, "html": f"<article>{url}</article>"}

    save.refresh(manifest, fetch=fetch)
    entries = json.loads(manifest.read_text())
    assert not old_copy.exists()
    assert (tmp_path / entries["https://docs.example.test/"]).exists()
    assert kept.exists()  # only names the save command makes are removed
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        ["manifest.json", "notes.json", *entries.values()])


def test_refreshing_an_unchanged_page_keeps_its_saved_file(tmp_path, capsys):
    # A new file name would change the manifest, and a changed manifest rebuilds every page.
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"https://docs.example.test/": None}))
    times = iter(["2026-12-01T12:00:00+00:00", "2026-12-02T12:00:00+00:00", "2026-12-03T12:00:00+00:00"])
    page = {"html": "<article>Text</article>"}

    def fetch(url, sites):
        return {"url": url, "fetchedAt": next(times), "html": page["html"]}

    save.refresh(manifest, fetch=fetch)
    listed = manifest.read_text()
    name = json.loads(listed)["https://docs.example.test/"]
    saved = (tmp_path / name).read_text()
    save.refresh(manifest, fetch=fetch)
    assert manifest.read_text() == listed
    assert (tmp_path / name).read_text() == saved      # with the time it was first saved
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(["manifest.json", name])
    assert "Unchanged https://docs.example.test/" in capsys.readouterr().out

    page["html"] = "<article>New text</article>"
    save.refresh(manifest, fetch=fetch)
    renamed = json.loads(manifest.read_text())["https://docs.example.test/"]
    assert renamed != name
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(["manifest.json", renamed])


def test_refresh_adds_new_addresses_after_the_listed_ones(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"https://b.example.test/": None}))

    def fetch(url, sites):
        return {"url": url, "html": "<article>Text</article>"}

    save.refresh(manifest, fetch=fetch, add=["https://a.example.test/", "https://b.example.test/"])
    assert list(json.loads(manifest.read_text())) == ["https://b.example.test/", "https://a.example.test/"]


# The command -----------------------------------------------------------------------------

def test_cli_adds_urls_and_reports_failures(tmp_path, web, capsys):
    folder = tmp_path / "_static" / "saved"
    folder.mkdir(parents=True)
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({"https://docs.example.test/old.html": None}))
    web.pages["https://docs.example.test/old.html"] = "<article><h1>Old</h1></article>"
    web.pages["https://docs.example.test/new.html"] = "<article><h1>New</h1></article>"

    code = cli.main(["save", str(manifest), "https://docs.example.test/new.html",
                     "https://docs.example.test/gone.html"])

    out, err = capsys.readouterr()
    assert code == 1
    entries = json.loads(manifest.read_text())
    assert list(entries) == ["https://docs.example.test/old.html", "https://docs.example.test/new.html",
                             "https://docs.example.test/gone.html"]
    assert entries["https://docs.example.test/gone.html"] is None
    for url in ("https://docs.example.test/old.html", "https://docs.example.test/new.html"):
        assert json.loads((folder / entries[url]).read_text(encoding="utf-8"))["url"] == url
        assert f"Saved {url}" in out
    assert "https://docs.example.test/gone.html: no saved copy" in err


def test_cli_returns_0_when_every_page_was_saved(tmp_path, web, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"https://docs.example.test/old.html": None}))
    web.pages["https://docs.example.test/old.html"] = "<article><h1>Old</h1></article>"
    assert cli.main(["save", str(manifest)]) == 0


def test_cli_creates_a_missing_manifest_for_the_pages_it_is_given(tmp_path, web):
    manifest = tmp_path / "_static" / "saved" / "manifest.json"
    web.pages["https://docs.example.test/new.html"] = "<article><h1>New</h1></article>"
    assert cli.main(["save", str(manifest), "https://docs.example.test/new.html"]) == 0
    assert list(json.loads(manifest.read_text())) == ["https://docs.example.test/new.html"]


def test_cli_uses_the_sites_file(tmp_path, web):
    manifest = tmp_path / "manifest.json"
    rules = write_rules(tmp_path, {"docsy.example.test": SITE_RULES["docsy.example.test"]})
    web.pages[DOCSY] = '<main><div class="td-content"><h1>Page objects</h1></div></main>'
    assert cli.main(["save", str(manifest), DOCSY, "--sites", str(rules)]) == 0
    entry = json.loads(manifest.read_text())[DOCSY]
    assert json.loads((tmp_path / entry).read_text(encoding="utf-8"))["credit"] == rule_credit(DOCSY)


def test_cli_takes_page_addresses_after_the_sites_file(tmp_path, web):
    manifest = tmp_path / "manifest.json"
    rules = write_rules(tmp_path, {"docsy.example.test": SITE_RULES["docsy.example.test"]})
    web.pages[DOCSY] = '<main><div class="td-content"><h1>Page objects</h1></div></main>'
    assert cli.main(["save", str(manifest), "--sites", str(rules), DOCSY]) == 0
    assert list(json.loads(manifest.read_text())) == [DOCSY]


@pytest.mark.parametrize("document", ["README.md", "docs/saved-pages.rst"])
def test_the_documented_save_command_works(document, tmp_path, web, monkeypatch):
    root = Path(__file__).resolve().parent.parent
    line = next(text.strip() for text in (root / document).read_text(encoding="utf-8").splitlines()
                if text.strip().startswith("sphinx-reference-previews save "))
    monkeypatch.chdir(tmp_path)
    example = (root / "docs" / "sites.example.json").read_text(encoding="utf-8")
    (tmp_path / "sites.json").write_text(example, encoding="utf-8")
    url = "https://docs.example.org/guide/install.html"
    web.pages[url] = '<article role="main"><h1>Install</h1></article>'
    assert cli.main(line.split()[1:]) == 0
    assert list(json.loads((tmp_path / "_static" / "saved" / "manifest.json").read_text())) == [url]


@pytest.mark.parametrize("arguments, words", [
    pytest.param(["http://docs.example.test/page.html"], "https://", id="address-not-https"),
    pytest.param(["--sites", "missing-sites.json"], "missing-sites.json", id="no-sites-file"),
])
def test_cli_stops_before_saving_anything_when_its_input_is_wrong(tmp_path, web, capsys, arguments, words):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"https://docs.example.test/old.html": None}))
    before = manifest.read_text()
    assert cli.main(["save", str(manifest), *arguments]) == 2
    assert words in capsys.readouterr().err
    assert manifest.read_text() == before
    assert web.requests == []


def test_cli_needs_a_manifest_or_pages_to_add(tmp_path, capsys):
    assert cli.main(["save", str(tmp_path / "manifest.json")]) == 2
    assert "does not exist" in capsys.readouterr().err
    assert not (tmp_path / "manifest.json").exists()


def test_the_example_sites_file_is_valid():
    example = Path(__file__).resolve().parent.parent / "docs" / "sites.example.json"
    sites = save.load_sites(example)
    assert sorted(sites) == ["docs.example.org", "wiki.example.org"]
    assert sites["wiki.example.org"]["paths"] == ("/handbook/",)
