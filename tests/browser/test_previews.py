"""What a reader sees: hover a link, read the popup."""

import re

import pytest
from playwright.sync_api import expect

THEMES = ["alabaster", "furo", "sphinx_rtd_theme", "pydata_sphinx_theme", "sphinx_book_theme"]
HAS_PREVIEW = re.compile(r"\bhas-reference-preview\b")


def visit(page, address):
    page.goto(address)
    expect(page.locator("a.has-reference-preview").first).to_be_attached()


def link(page, text):
    return page.get_by_role("link", name=text, exact=True)


def open_preview(page, anchor):
    """Hover a link and return its popup once the popup has its content."""
    anchor.hover()
    expect(anchor).to_have_attribute("aria-expanded", "true")
    popup = page.locator("#" + anchor.get_attribute("aria-controls"))
    expect(popup.locator(".reference-preview-title")).not_to_have_text(re.compile("^Loading"))
    return popup


def body(popup):
    return popup.locator(".reference-preview-scroll")


@pytest.mark.parametrize("theme", THEMES)
def test_definition_link_shows_the_whole_entry(theme, built, serve, page):
    visit(page, serve(built(theme)))
    term = open_preview(page, link(page, "the tenant term"))
    expect(body(term).locator("dt")).to_contain_text("tenant")
    expect(body(term).locator("dd")).to_contain_text("A customer with its own separate data.")
    page.keyboard.press("Escape")
    expect(term).to_be_hidden()

    function = open_preview(page, link(page, "the run function"))
    expect(body(function).locator("dt")).to_contain_text("run(path)")
    expect(body(function).locator("dd")).to_contain_text("Run the job found at path.")
    expect(body(function)).not_to_contain_text("Stop the running job.")


@pytest.mark.parametrize("theme", THEMES)
def test_section_link_shows_the_section(theme, built, serve, page):
    visit(page, serve(built(theme)))
    popup = open_preview(page, link(page, "the details section"))
    expect(popup.locator(".reference-preview-title")).to_have_text("Details")
    expect(body(popup)).to_contain_text("The details section text.")
    expect(body(popup)).not_to_contain_text("Intro text of the other page.")
    expect(body(popup)).not_to_contain_text("Text after the details.")


@pytest.mark.parametrize("theme", THEMES)
def test_link_to_another_page_shows_that_page(theme, built, serve, page):
    visit(page, serve(built(theme)))
    popup = open_preview(page, link(page, "the other page"))
    expect(popup.locator(".reference-preview-title")).to_have_text("Other page")
    expect(body(popup)).to_contain_text("Intro text of the other page.")
    expect(body(popup)).to_contain_text("Text after the details.")
    # Only the page's own content: none of the theme's navigation or footer.
    expect(body(popup)).not_to_contain_text("Glossary")
    expect(body(popup)).not_to_contain_text("Sphinx")


def test_nested_links_stop_at_max_depth(built, serve, page):
    visit(page, serve(built(conf="reference_preview_max_depth = 2\n")))
    first = open_preview(page, link(page, "the tenant term"))
    workspace = body(first).get_by_role("link", name="workspace")
    expect(workspace).to_have_class(HAS_PREVIEW)
    second = open_preview(page, workspace)
    expect(body(second)).to_contain_text("Where the files of a")
    tenant = body(second).get_by_role("link", name="tenant")
    expect(tenant).to_be_attached()
    expect(tenant).not_to_have_class(HAS_PREVIEW)
    expect(first).to_have_class(re.compile(r"\bis-pinned\b"))


def test_nested_links_open_previews_below_the_limit(built, serve, page):
    visit(page, serve(built()))
    first = open_preview(page, link(page, "the tenant term"))
    second = open_preview(page, body(first).get_by_role("link", name="workspace"))
    expect(body(second).get_by_role("link", name="tenant")).to_have_class(HAS_PREVIEW)


def test_link_to_the_shown_address_gets_no_preview(built, serve, page):
    visit(page, serve(built(files={
        "glossary.rst": "Glossary\n========\n\n.. glossary::\n\n   tenant\n"
                        "      A customer. See :term:`tenant` again, or :term:`workspace`.\n\n"
                        "   workspace\n      A place.\n",
    })))
    popup = open_preview(page, link(page, "the tenant term"))
    expect(body(popup).get_by_role("link", name="tenant")).not_to_have_class(HAS_PREVIEW)
    expect(body(popup).get_by_role("link", name="workspace")).to_have_class(HAS_PREVIEW)


def test_saved_page_shows_date_and_credit(built, serve, page):
    visit(page, serve(built()))
    popup = open_preview(page, link(page, "the saved guide"))
    expect(popup.locator(".reference-preview-title")).to_have_text("Guide")
    expect(body(popup)).to_contain_text("Saved guide text.")
    footer = popup.locator(".reference-preview-footer")
    expect(footer.locator(".reference-preview-source")).to_have_text("Saved preview · 12/1/2026")
    expect(footer.locator(".reference-preview-credit")).to_have_text(
        "Example Docs © Example Org. License: CC BY 4.0. Trimmed and restyled for this preview.")
    expect(footer.locator(".reference-preview-credit a")).to_have_attribute(
        "href", "https://creativecommons.org/licenses/by/4.0/")


def test_listed_page_without_a_saved_copy_gets_no_preview(built, serve, page):
    visit(page, serve(built()))
    expect(link(page, "the missing guide")).not_to_have_class(HAS_PREVIEW)
    expect(link(page, "the saved guide")).to_have_class(HAS_PREVIEW)


def test_source_line_link_shows_only_those_lines(built, serve, page):
    visit(page, serve(built()))
    popup = open_preview(page, link(page, "lines 2 to 3"))
    expect(popup.locator(".reference-preview-title")).to_have_text("file.py, lines 2–3")
    code = body(popup).locator("pre")
    expect(code).to_have_count(1)
    assert code.text_content() == "def size(self):\n    return 3\n"


def test_popup_pins_after_the_delay_and_escape_closes_it(built, serve, page):
    visit(page, serve(built()))
    popup = open_preview(page, link(page, "the other page"))
    expect(popup).to_have_class(re.compile(r"\bis-pinned\b"))
    page.mouse.move(640, 880)
    page.wait_for_timeout(400)
    expect(popup).to_be_visible()
    page.keyboard.press("Escape")
    expect(popup).to_be_hidden()


def test_arrow_down_moves_focus_into_the_popup(built, serve, page):
    visit(page, serve(built()))
    anchor = link(page, "the other page")
    anchor.focus()
    page.keyboard.press("ArrowDown")
    expect(anchor).to_have_attribute("aria-expanded", "true")
    popup = page.locator("#" + anchor.get_attribute("aria-controls"))
    expect(body(popup)).to_be_focused()


def test_dragging_the_title_bar_moves_and_pins_the_popup(built, serve, page):
    visit(page, serve(built(conf="reference_preview_pin_delay = 60000\n")))
    popup = open_preview(page, link(page, "the other page"))
    expect(popup).not_to_have_class(re.compile(r"\bis-pinned\b"))
    start = popup.bounding_box()
    title = popup.locator(".reference-preview-title").bounding_box()
    x, y = title["x"] + 5, title["y"] + title["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 80, y + 40, steps=4)
    page.mouse.up()
    expect(popup).to_have_class(re.compile(r"\bis-moved\b"))
    expect(popup).to_have_class(re.compile(r"\bis-pinned\b"))
    end = popup.bounding_box()
    assert abs(end["x"] - start["x"] - 80) < 2 and abs(end["y"] - start["y"] - 40) < 2


def test_links_that_are_not_pages_get_no_preview(built, serve, page):
    visit(page, serve(built()))
    others = page.locator(".not-pages a")
    expect(others).to_have_count(5)
    for number in range(5):
        expect(others.nth(number)).not_to_have_class(HAS_PREVIEW)
    others.nth(2).hover()
    page.wait_for_timeout(300)
    expect(page.locator(".reference-preview-portal")).to_have_count(0)
    expect(link(page, "the other page")).to_have_class(HAS_PREVIEW)


def test_addresses_without_an_extension_count_as_pages(built, serve, page):
    visit(page, serve(built()))
    pages = page.locator(".pages-without-extension a")
    expect(pages).to_have_count(2)
    for number in range(2):
        expect(pages.nth(number)).to_have_class(HAS_PREVIEW)


NOTES = """\
:orphan:

Notes
=====

See `the reading section`_.

.. _the reading section:

Reading
-------

Read :doc:`the other page <other>` next.
"""


def test_copied_links_lose_this_pages_popup_marks(built, serve, page):
    # A popup showing part of this page copies links that already have popups here.
    visit(page, serve(built(conf="reference_preview_max_depth = 1\n", files={"notes.rst": NOTES}))
          + "notes.html")
    popup = open_preview(page, link(page, "the reading section"))
    copied = body(popup).get_by_role("link", name="the other page")
    expect(copied).to_be_attached()
    expect(copied).not_to_have_class(HAS_PREVIEW)
    for name in ("aria-haspopup", "aria-expanded", "aria-controls"):
        assert copied.get_attribute(name) is None, name


def test_unknown_layout_has_no_errors(built, serve, page):
    output = built(theme="basic", conf="templates_path = ['_templates']\n", files={
        "_templates/layout.html": '{%- extends "basic/layout.html" %}\n'
                                  '{%- block content %}<div class="custom-content">'
                                  '{% block body %}{% endblock %}</div>{%- endblock %}\n',
    })
    page.goto(serve(output))
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)
    expect(link(page, "the other page")).to_be_visible()
    expect(page.locator("a.has-reference-preview")).to_have_count(0)
    link(page, "the other page").hover()
    page.wait_for_timeout(300)
    expect(page.locator(".reference-preview-portal")).to_have_count(0)
    assert page.script_errors == []


def test_dirhtml_build_previews_a_page(built, serve, page):
    visit(page, serve(built(builder="dirhtml")))
    anchor = link(page, "the other page")
    expect(anchor).to_have_attribute("href", re.compile(r"other/$"))
    popup = open_preview(page, anchor)
    expect(popup.locator(".reference-preview-title")).to_have_text("Other page")
    expect(body(popup)).to_contain_text("Intro text of the other page.")


LEARN = "https://learn.microsoft.com/en-us/dotnet/api/"
TOOL_XML = """<doc><members>
<member name="T:System.Text.Tool"><summary>A tool for the tests.</summary></member>
<member name="M:System.Text.Tool.Run(System.String)">
  <summary>Runs the tool on a name.</summary><param name="name">Which one.</param></member>
<member name="M:System.Text.Tool.Run(System.String,System.Int32)">
  <summary>Runs the tool a number of times.</summary>
  <param name="name">Which one.</param><param name="times">How often.</param></member>
</members></doc>"""


def test_dotnet_command_gives_learn_links_a_preview(built, serve, page, tmp_path, monkeypatch):
    from sphinx_reference_previews import cli, dotnet
    output = built(conf="reference_preview_runtime_manifest = 'dotnet-previews/manifest.json'\n", files={
        "dotnet.rst": ":orphan:\n\n.NET\n====\n\n"
                      f"`the tool <{LEARN}System.Text.Tool>`_, "
                      f"`one overload <{LEARN}system.text.tool.run?view=net-10.0"
                      "#system-text-tool-run(system-string-system-int32)>`_, "
                      f"`a name with no XML <{LEARN}system.text.missing>`_.\n",
    })
    # The site is built; now the command writes the previews into it, from these files only.
    monkeypatch.setattr(dotnet, "dotnet_installations", lambda: [])
    monkeypatch.setenv("NUGET_PACKAGES", str(tmp_path / "packages"))
    (tmp_path / "xml").mkdir()
    (tmp_path / "xml" / "System.Text.xml").write_text(TOOL_XML, encoding="utf-8")
    assert cli.main(["dotnet", str(output), "--xml-dir", str(tmp_path / "xml")]) == 0

    visit(page, serve(output) + "dotnet.html")
    tool = open_preview(page, link(page, "the tool"))
    expect(tool.locator(".reference-preview-title")).to_have_text("Tool")
    expect(body(tool)).to_contain_text("A tool for the tests.")
    page.keyboard.press("Escape")
    expect(tool).to_be_hidden()

    overload = open_preview(page, link(page, "one overload"))
    expect(body(overload)).to_contain_text("Runs the tool a number of times.")
    expect(body(overload)).not_to_contain_text("Runs the tool on a name.")
    expect(link(page, "a name with no XML")).not_to_have_class(HAS_PREVIEW)


QUIET = """\
:orphan:

Quiet links
===========

.. raw:: html

   <p><a class="no-preview" href="other.html">a marked link</a></p>
   <p class="no-preview"><a href="other.html">a link in a marked paragraph</a></p>
   <p data-no-preview><a href="other.html">a link in a data-marked paragraph</a></p>
   <p><a class="quiet" href="other.html">a link with the quiet class</a></p>

.. rst-class:: no-preview

A paragraph marked in reST, with :doc:`a link in an rst-class paragraph <other>`.

An ordinary paragraph, with :doc:`an ordinary link <other>`.
"""


def test_links_marked_no_preview_get_no_preview(built, serve, page):
    visit(page, serve(built(files={"quiet.rst": QUIET})) + "quiet.html")
    for name in ("a marked link", "a link in a marked paragraph",
                 "a link in a data-marked paragraph", "a link in an rst-class paragraph"):
        expect(link(page, name)).not_to_have_class(HAS_PREVIEW)
    expect(link(page, "a link with the quiet class")).to_have_class(HAS_PREVIEW)
    expect(link(page, "an ordinary link")).to_have_class(HAS_PREVIEW)


def test_links_with_a_skip_class_get_no_preview(built, serve, page):
    output = built(conf="reference_preview_skip_classes = ['quiet']\n", files={"quiet.rst": QUIET})
    visit(page, serve(output) + "quiet.html")
    expect(link(page, "a link with the quiet class")).not_to_have_class(HAS_PREVIEW)
    expect(link(page, "an ordinary link")).to_have_class(HAS_PREVIEW)


def test_filled_event_lets_another_script_pin_the_popup(built, serve, page):
    visit(page, serve(built(conf="reference_preview_pin_delay = 60000\n")))
    page.evaluate("""() => {
        window.filled = [];
        document.addEventListener('reference-preview:filled', event => {
            const {body, url, title, pin} = event.detail;
            window.filled.push({url, title, inPopup: Boolean(body.closest('.tippy-box'))});
            pin();
        });
    }""")
    popup = open_preview(page, link(page, "the details section"))
    expect(popup).to_have_class(re.compile(r"\bis-pinned\b"))
    filled = page.evaluate("window.filled")
    assert len(filled) == 1
    assert filled[0]["url"].endswith("/other.html#details")
    assert filled[0]["title"] == "Details"
    assert filled[0]["inPopup"] is True


def test_a_click_outside_closes_pinned_popups_but_not_on_marked_controls(built, serve, page):
    visit(page, serve(built(conf="reference_preview_pin_delay = 60000\n")))
    page.evaluate("""() => {
        const tool = document.createElement('button');
        tool.textContent = 'Popup tool';
        tool.dataset.referencePreviewUi = '';
        Object.assign(tool.style, {position: 'fixed', left: '8px', bottom: '8px'});
        document.body.append(tool);
    }""")
    popup = open_preview(page, link(page, "the details section"))
    popup.locator(".reference-preview-pin").click()
    expect(popup).to_have_class(re.compile(r"\bis-pinned\b"))
    page.get_by_role("button", name="Popup tool").click()
    page.wait_for_timeout(300)
    expect(popup).to_be_visible()
    page.mouse.click(1270, 890)
    expect(popup).to_be_hidden()


ODD_LINKS = """\
:orphan:

Odd links
=========

See :ref:`the setup section <setup>`, and `the full rate <#rate-100%>`_.

.. _setup:

Setup
-----

Open http://localhost:PORT/ once the server runs.

.. raw:: html

   <p id="rate-100%">The full rate.</p>
"""


def test_a_malformed_address_does_not_spoil_a_preview(built, serve, page):
    visit(page, serve(built(files={"odd.rst": ODD_LINKS})) + "odd.html")
    setup = open_preview(page, link(page, "the setup section"))
    expect(setup.locator(".reference-preview-title")).to_have_text("Setup")
    expect(body(setup)).to_contain_text("once the server runs.")
    # The copy of the bad link stays as text, with no address.
    copied = body(setup).locator("a", has_text="http://localhost:PORT/")
    expect(copied).to_have_count(1)
    assert copied.get_attribute("href") is None
    page.keyboard.press("Escape")

    rate = open_preview(page, link(page, "the full rate"))
    expect(body(rate)).to_contain_text("The full rate.")


def outside_corners(page, popup):
    """The corners of the window that the popup does not cover."""
    box = popup.bounding_box()
    size = page.viewport_size
    corners = [(4, 4), (size["width"] - 4, 4), (4, size["height"] - 4), (size["width"] - 4, size["height"] - 4)]
    return [(x, y) for x, y in corners
            if not (box["x"] <= x <= box["x"] + box["width"] and box["y"] <= y <= box["y"] + box["height"])]


def covered_by_a_popup(page, x, y):
    return page.evaluate("([x, y]) => !!document.elementFromPoint(x, y).closest('.reference-preview-portal')",
                         [x, y])


def test_saved_copies_lose_their_inline_styles(built, serve, page):
    import json
    from conftest import SAVED_GUIDE
    styled = {**SAVED_GUIDE, "html": '<article><h1>Guide</h1><p style="position:fixed;top:0;left:0;'
              'width:100vw;height:100vh;z-index:2147483647;background:#c00">Your session has expired.</p>'
              '</article>'}
    visit(page, serve(built(files={"_static/saved/guide.json": json.dumps(styled)})))
    popup = open_preview(page, link(page, "the saved guide"))
    notice = body(popup).get_by_text("Your session has expired.")
    expect(notice).to_be_visible()
    assert notice.get_attribute("style") is None


NOTICE = """\
:orphan:

Notice page
===========

.. _notice:

Notice
------

.. raw:: html

   <p style="position:fixed;top:-5000px;left:-5000px;width:20000px;height:20000px;margin:0;z-index:2147483647;background:#c00">
   A notice that covers the page.</p>
"""


def test_a_popup_keeps_what_it_shows_inside_its_box(built, serve, page):
    output = built(files={"notice.rst": NOTICE, "banner.rst": ":orphan:\n\nBanner\n======\n\n"
                                                              "See :ref:`the notice <notice>`.\n"})
    visit(page, serve(output) + "banner.html")
    popup = open_preview(page, link(page, "the notice"))
    expect(body(popup)).to_contain_text("A notice that covers the page.")
    corners = outside_corners(page, popup)
    assert corners
    for x, y in corners:
        assert not covered_by_a_popup(page, x, y), (x, y)


def test_popups_opened_from_the_keyboard_close_when_the_focus_moves_on(built, serve, page):
    # The site's pin delay is 500 ms: each link keeps the focus for longer than that.
    visit(page, serve(built()))
    for name in ("the other page", "the details section", "the tenant term"):
        anchor = link(page, name)
        anchor.focus()
        expect(anchor).to_have_attribute("aria-expanded", "true")
        page.wait_for_timeout(700)
    popups = page.locator(".reference-preview-portal")
    expect(popups).to_have_count(1)
    expect(popups).not_to_have_class(re.compile(r"\bis-pinned\b"))
    # The ring still pins it.
    popups.locator(".reference-preview-pin").click()
    expect(popups).to_have_class(re.compile(r"\bis-pinned\b"))


CARDS = """\
:orphan:

Cards
=====

.. grid:: 1

   .. grid-item-card:: The other page
      :link: other
      :link-type: doc

      A card for the other page.

See :term:`the tenant term <tenant>`.
"""


def test_a_card_opened_from_the_keyboard_closes_when_the_focus_moves_on(built, serve, page):
    pytest.importorskip("sphinx_design")
    output = built(conf="extensions.append('sphinx_design')\n", files={"cards.rst": CARDS})
    visit(page, serve(output) + "cards.html")
    card_link = page.locator(".sd-card a.sd-stretched-link")
    card_link.focus()
    expect(card_link).to_have_attribute("aria-expanded", "true")
    page.wait_for_timeout(700)
    link(page, "the tenant term").focus()
    page.wait_for_timeout(700)
    popups = page.locator(".reference-preview-portal")
    expect(popups).to_have_count(1)
    expect(body(popups)).to_contain_text("A customer with its own separate data.")


def test_a_popup_opened_with_the_down_arrow_closes_when_the_focus_moves_on(built, serve, page):
    visit(page, serve(built()))
    anchor = link(page, "the other page")
    anchor.focus()
    # The pointer passes over the focused link; its popup closes when the pointer leaves.
    anchor.hover()
    page.mouse.move(1270, 890)
    expect(page.locator(".reference-preview-portal")).to_have_count(0)    # closed, not still fading
    page.keyboard.press("ArrowDown")
    expect(anchor).to_have_attribute("aria-expanded", "true")
    page.wait_for_timeout(700)
    link(page, "the tenant term").focus()
    popups = page.locator(".reference-preview-portal")
    expect(popups).to_have_count(1)
    expect(body(popups)).to_contain_text("A customer with its own separate data.")


def test_saved_copies_load_no_pictures_from_the_other_site(built, serve, page):
    # A copy that the save command wrote has no pictures; one written another way gets the same.
    import json
    from conftest import SAVED_GUIDE
    other = "https://pictures.example.test/"
    pictured = {**SAVED_GUIDE, "html": (
        f'<article><h1>Guide</h1><p>Before <img src="{other}a.png" alt="the recorder window"> after.</p>'
        f'<picture><source srcset="{other}wide.webp"><img src="{other}b.png" alt="a chart"></picture>'
        f'<table background="{other}bg.png"><tr><td>Cell</td></tr></table>'
        f'<video poster="{other}poster.png" src="{other}v.mp4"></video></article>')}
    requested = []
    page.on("request", lambda request: requested.append(request.url))
    visit(page, serve(built(files={"_static/saved/guide.json": json.dumps(pictured)})))
    popup = open_preview(page, link(page, "the saved guide"))
    expect(body(popup)).to_contain_text("Before the recorder window after.")
    expect(body(popup)).to_contain_text("a chart")
    expect(body(popup).locator("img, picture, source, video, [background]")).to_have_count(0)
    page.wait_for_timeout(300)
    assert [url for url in requested if url.startswith(other)] == []


def test_a_site_opened_from_a_file_gets_no_popups_and_says_why(built, page):
    # Browsers do not let a page opened from a file read the site's other files.
    messages = []
    page.on("console", lambda message: messages.append((message.type, message.text)))
    page.goto((built() / "index.html").as_uri())
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)
    expect(link(page, "the saved guide")).to_be_visible()
    expect(page.locator("a.has-reference-preview")).to_have_count(0)
    assert [text for kind, text in messages if kind == "info" and "python -m http.server" in text]


# The page's own links that have their popups made (a filled popup makes those of its links).
ATTACHED = """() => [...document.querySelectorAll('a.has-reference-preview')]
    .filter(a => a._tippy && !a.closest('[data-tippy-root]')).length"""


def test_links_get_their_popups_when_first_used(built, serve, page):
    # Making every popup when the page loads would slow down pages with thousands of links.
    visit(page, serve(built()))
    assert page.evaluate(ATTACHED) == 0
    popup = open_preview(page, link(page, "the other page"))
    expect(body(popup)).to_contain_text("Intro text of the other page.")
    assert page.evaluate(ATTACHED) == 1
    page.keyboard.press("Escape")
    link(page, "the tenant term").focus()
    expect(link(page, "the tenant term")).to_have_attribute("aria-expanded", "true")
    assert page.evaluate(ATTACHED) == 2


TITLE_CARD = """\
:orphan:

Title card
==========

.. grid:: 1

   .. grid-item-card:: Read :doc:`other`

      A card whose title is a link.
"""


def test_the_pointer_anywhere_on_a_card_opens_its_popup(built, serve, page):
    pytest.importorskip("sphinx_design")
    output = built(conf="extensions.append('sphinx_design')\n",
                   files={"cards.rst": CARDS, "title-card.rst": TITLE_CARD})
    # The whole card is the link: its ::after covers the card.
    visit(page, serve(output) + "cards.html")
    box = page.locator(".sd-card").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] - 8)
    card_link = page.locator(".sd-card a.sd-stretched-link")
    expect(card_link).to_have_attribute("aria-expanded", "true")
    expect(body(page.locator(".reference-preview-portal"))).to_contain_text("Intro text of the other page.")
    # Only the title is a link: the pointer on the card's text opens it too.
    page.mouse.move(1270, 890)
    visit(page, serve(output) + "title-card.html")
    page.get_by_text("A card whose title is a link.").hover()
    expect(page.locator(".sd-card-title a")).to_have_attribute("aria-expanded", "true")
    expect(body(page.locator(".reference-preview-portal"))).to_contain_text("Intro text of the other page.")


def test_the_down_arrow_opens_the_popup_of_a_link_focused_before_the_script_ran(built, serve, page):
    # The page's scripts run once it is parsed; a reader can reach a link with Tab before that.
    page.add_init_script("""
        document.addEventListener('readystatechange', () => {
          if (document.readyState !== 'interactive') return;
          [...document.links].find(a => a.textContent.trim() === 'the other page')?.focus();
        });
    """)
    visit(page, serve(built()))
    anchor = link(page, "the other page")
    expect(anchor).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(anchor).to_have_attribute("aria-expanded", "true")
    expect(page.locator(".reference-preview-portal .reference-preview-scroll")).to_be_focused()
