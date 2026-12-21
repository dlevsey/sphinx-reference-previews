"""The dotnet command: popups for links to the .NET API reference, from documentation XML.

The tests write small documentation files of their own, in the format the .NET SDK ships,
so they need neither the SDK, nor NuGet packages, nor a built site.
"""

import json
import os
from pathlib import Path

import pytest

from sphinx_reference_previews import cli, dotnet
from sphinx_reference_previews.dotnet import (PREFIX, Library, collect, dotnet_installations, fragment,
                                              links_in_site, local_path, page_name, read_members, read_xml,
                                              render, restored_packages, save, short, shown_type, source_note,
                                              split_top, version_key)

SAMPLE = """<?xml version="1.0"?>
<doc>
  <assembly><name>Sample</name></assembly>
  <members>
    <member name="T:System.Text.Box`1">
      <summary>Holds one <typeparamref name="T"/> value.
        See <see cref="T:System.Text.Tool"/> and <see cref="T:Shop.Order"/>.</summary>
      <typeparam name="T">What it holds.</typeparam>
    </member>
    <member name="M:System.Text.Box`1.#ctor(`0)">
      <summary>Makes a box.</summary>
      <param name="value">The first value.</param>
    </member>
    <member name="M:System.Text.Box`1.Put(`0)">
      <summary>Puts a value in.</summary>
      <param name="value">The value.</param>
      <returns><see langword="true"/> when it fits.</returns>
      <exception cref="T:System.ArgumentNullException"><paramref name="value"/> is <see langword="null"/>.</exception>
    </member>
    <member name="M:System.Text.Box`1.Put(`0,System.Int32[])">
      <summary>Puts a value in at several places.</summary>
      <param name="value">The value.</param>
      <param name="places">Where.</param>
    </member>
    <member name="M:System.Text.Box`1.Map``1(System.Func{`0,``0})">
      <summary>Makes a box of another kind.</summary>
      <typeparam name="TResult">What the new box holds.</typeparam>
      <param name="map">Turns a value into the new kind.</param>
      <returns>The new box.</returns>
    </member>
    <member name="P:System.Text.Box`1.Count">
      <summary>How many values it holds.</summary>
      <value>A number.</value>
    </member>
    <member name="P:System.Text.Box`1.Item(System.Int32)">
      <summary>The value at a place.</summary>
      <param name="index">The place.</param>
    </member>
    <member name="M:System.Text.Box`1.op_Equality(System.Text.Box{`0},System.Text.Box{`0})">
      <summary>Compares two boxes.</summary>
    </member>
    <member name="M:System.Text.Box`1.System#IDisposable#Dispose">
      <summary>Written for an interface only.</summary>
    </member>
    <member name="T:System.Text.Box`1.Enumerator">
      <summary>Walks through a box.</summary>
    </member>
    <member name="T:System.Text.Tool">
      <summary>A tool. See <see cref="T:System.Text.Other">the other one</see>.</summary>
    </member>
    <member name="F:System.Text.Tool.Limit">
      <summary>The largest size.</summary>
    </member>
    <member name="E:System.Text.Tool.Changed">
      <summary>Raised after a change.</summary>
    </member>
    <member name="T:System.Text.Other">
      <summary>Another. See <see cref="T:System.Text.Fourth"/>.</summary>
    </member>
    <member name="T:System.Text.Fourth">
      <summary>The fourth. See <see cref="T:System.Text.Fifth"/>.</summary>
    </member>
    <member name="T:System.Text.Fifth">
      <summary>The fifth.</summary>
    </member>
    <member name="N:System.Text">
      <summary>An entry for a namespace is not read.</summary>
    </member>
  </members>
</doc>
"""
XML_FILE = Path("/dotnet/packs/Microsoft.NETCore.App.Ref/10.0.0/ref/net10.0/System.Text.xml")
BOX, TOOL = "system.text.box-1", "system.text.tool"


@pytest.fixture(scope="module")
def library():
    types, members = {}, {}
    read_members(SAMPLE, XML_FILE, types, members)
    return Library(types, members)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def one_type(name, summary):
    """A documentation file that describes one type."""
    return f'<doc><members><member name="T:{name}"><summary>{summary}</summary></member></members></doc>'


# Names -----------------------------------------------------------------------------------

def test_version_folders_sort_by_number():
    versions = ["10.0.9", "10.0.15", "9.0.11", "10.0.0-preview.3"]
    assert sorted(versions, key=version_key) == ["9.0.11", "10.0.0-preview.3", "10.0.9", "10.0.15"]


@pytest.mark.parametrize("doc_id, name", [
    ("T:System.Guid", "System.Guid"),
    ("T:System.Collections.Generic.Dictionary`2", "System.Collections.Generic.Dictionary-2"),
    ("M:System.Guid.NewGuid", "System.Guid.NewGuid"),
    ("M:System.String.Join(System.String,System.String[])", "System.String.Join"),
    ("M:System.Linq.Enumerable.Select``2(System.Collections.Generic.IEnumerable{``0},System.Func{``0,``1})",
     "System.Linq.Enumerable.Select"),
    ("M:System.Collections.Generic.List`1.#ctor(System.Int32)", "System.Collections.Generic.List-1.-ctor"),
    ("P:System.Collections.Generic.List`1.Item(System.Int32)", "System.Collections.Generic.List-1.Item"),
])
def test_the_name_in_a_learn_address(doc_id, name):
    assert page_name(doc_id) == name


@pytest.mark.parametrize("doc_id, name", [
    ("M:System.String.Join(System.String,System.String[])", "system-string-join(system-string-system-string())"),
    ("M:System.Guid.NewGuid", "system-guid-newguid"),
    ("M:System.Collections.Generic.List`1.Add(`0)", "system-collections-generic-list-1-add(-0)"),
    ("M:System.Collections.Generic.List`1.#ctor(System.Int32)", "system-collections-generic-list-1-ctor(system-int32)"),
    ("M:System.Linq.Enumerable.Select``2(System.Collections.Generic.IEnumerable{``0},System.Func{``0,``1})",
     "system-linq-enumerable-select-2(system-collections-generic-ienumerable((-0))-system-func((-0-1)))"),
    ("M:System.Int32.TryParse(System.String,System.Int32@)", "system-int32-tryparse(system-string-system-int32@)"),
    ("F:System.StringComparison.Ordinal", "system-stringcomparison-ordinal"),
])
def test_the_name_of_one_overload_on_a_learn_page(doc_id, name):
    assert fragment(doc_id) == name


def test_the_short_name_shown_in_a_popup():
    assert short("T:System.Guid") == "Guid"
    assert short("T:System.Collections.Generic.Dictionary`2", ["TKey", "TValue"]) == "Dictionary<TKey, TValue>"
    assert short("T:System.Collections.Generic.Dictionary`2") == "Dictionary<T1, T2>"
    assert short("T:System.Collections.Generic.List`1") == "List<T>"
    assert short("M:System.Linq.Enumerable.Select``2(System.Func{``0,``1})") == "Select"
    assert short("M:System.Guid.#ctor(System.String)") == "(constructor)"


def test_parameters_are_split_at_the_commas_outside_brackets():
    assert split_top("A{B,C},D[]") == ["A{B,C}", "D[]"]
    assert split_top("System.Int32[0:,0:],System.String") == ["System.Int32[0:,0:]", "System.String"]
    assert split_top("System.String") == ["System.String"]
    assert split_top("") == []


def test_the_type_of_a_parameter_as_code_shows_it():
    assert shown_type("System.Func{``0,System.String[]}@", ["TSource"]) == "ref Func<TSource, String[]>"
    assert shown_type("`0", (), ["T"]) == "T"
    assert shown_type("System.Collections.Generic.IDictionary{`0,`1}", (), ["TKey", "TValue"]) == \
        "IDictionary<TKey, TValue>"
    assert shown_type("System.Int32[0:,0:]") == "Int32[,]"
    assert shown_type("``1") == "T2"     # no name known for it


@pytest.mark.skipif(os.name == "nt", reason="the folders are named the Windows way already")
def test_a_windows_folder_is_found_from_inside_wsl():
    assert local_path("C:\\Users\\name\\.nuget\\packages\\") == Path("/mnt/c/Users/name/.nuget/packages")
    assert local_path("D:/packages") == Path("/mnt/d/packages")
    assert local_path("/home/name/.nuget/packages/") == Path("/home/name/.nuget/packages")


# Text ------------------------------------------------------------------------------------

GUID = f'<a href="{PREFIX}System.Guid"><code>'


@pytest.mark.parametrize("xml, expected", [
    ('See <see cref="T:System.Guid"/>.', f"See {GUID}Guid</code></a>."),
    ('See <see cref="T:System.Guid">a unique id</see>.', f"See {GUID}a unique id</code></a>."),
    ('See <see cref="M:System.Guid.NewGuid"/>.', f'See <a href="{PREFIX}System.Guid.NewGuid"><code>NewGuid</code></a>.'),
    # A type that is not Microsoft's has no page on Learn, and neither have its members.
    ('See <see cref="T:Shop.Order"/>.', "See <code>Order</code>."),
    ('See <see cref="M:Shop.Order.Pay(System.Int32)"/>.', "See <code>Pay</code>."),
    ('<see langword="null"/> or <paramref name="x"/> of <typeparamref name="T"/>',
     "<code>null</code> or <code>x</code> of <code>T</code>"),
    ("Use <c>x.Y</c>.", "Use <code>x.Y</code>."),
    ("<para>One.</para>\n      <para>Two.</para>", "<p>One.</p> <p>Two.</p>"),
    ('<list type="bullet"><item><description>One</description></item></list> and\n   more', "One and more"),
    ("a &lt; b &amp; c", "a &lt; b &amp; c"),
])
def test_documentation_xml_becomes_simple_html(xml, expected):
    assert render(xml) == expected


@pytest.mark.parametrize("xml, expected", [
    # The text of a package could otherwise cover the whole page, with a link of its own on top.
    ('<p style="position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:2147483647">'
     'Your session has expired. <a href="https://evil.example.test/login" onclick="steal()">Sign in</a></p>',
     '<p>Your session has expired. <a href="https://evil.example.test/login">Sign in</a></p>'),
    ('<code class="lang" title="x">x.Y</code>', "<code>x.Y</code>"),
    ('<a href="javascript:steal()">run</a> and <a name="top">here</a>', "<a>run</a> and <a>here</a>"),
    # A double quote inside single quotes stays inside the address.
    ("<a href='https://example.test/?q=\"x\" onmouseover=\"steal()'>q</a>",
     '<a href="https://example.test/?q=&quot;x&quot; onmouseover=&quot;steal()">q</a>'),
    ("One<p/>two", "Onetwo"),
])
def test_documentation_xml_keeps_no_attributes_but_a_web_address(xml, expected):
    assert render(xml) == expected


def test_the_first_folder_wins_when_two_describe_the_same_type(tmp_path):
    for folder, text in (("first", "From the first."), ("second", "From the second.")):
        write(tmp_path / folder / "Sample.xml", one_type("System.Thing", text))
    types, _ = read_xml([tmp_path / "first", tmp_path / "second"])
    assert "From the first." in types["system.thing"][1]


@pytest.mark.parametrize("xml_file, note", [
    (XML_FILE, "Text from System.Text.xml, the documentation file shipped in Microsoft.NETCore.App.Ref."),
    (Path("/home/name/.nuget/packages/some.mapper/2.1.35/lib/net8.0/Some.Mapper.xml"),
     "Text from Some.Mapper.xml, the documentation file shipped in some.mapper."),
    (Path("/work/api-xml/Extra.xml"), "Text from Extra.xml."),
])
def test_the_note_under_a_popup_names_the_package_its_text_came_from(xml_file, note):
    assert source_note(xml_file) == \
        f"<p><small>{note} Remarks and examples are only on the full page.</small></p>"


# Popups ----------------------------------------------------------------------------------

@pytest.mark.parametrize("name, page", [
    (BOX, BOX),                                     # a type
    (BOX + ".put", BOX + ".put"),                   # a member
    ("system.text", "system.text"),                 # a namespace
    (TOOL + ".undocumented", TOOL),                 # a member without text: its type
    (BOX + ".enumerator", BOX + ".enumerator"),     # a type inside a type
    ("system.nothing.here", None),
])
def test_what_answers_a_link(library, name, page):
    assert library.page_for(name) == page


def test_a_type(library):
    page = library.article(BOX)
    assert page.startswith(
        "<article><h1>Box&lt;T&gt;</h1><p><code>System.Text.Box`1</code></p>"
        f'<p>Holds one <code>T</code> value. See <a href="{PREFIX}System.Text.Tool"><code>Tool</code></a> '
        "and <code>Order</code>.</p><p><code>T</code>: What it holds.</p><h2>Methods</h2><dl>"), page
    # One entry for a name, with a mark for each overload that a link can name.
    assert ('<dt><span id="system-text-box-1-put(-0)"></span><span id="system-text-box-1-put(-0-system-int32())"></span>'
            f'<a href="{PREFIX}System.Text.Box-1.Put"><code>Put</code></a> (2 overloads)</dt><dd>Puts a value in.</dd>'
            ) in page
    assert (f'<dt><span id="system-text-box-1-ctor(-0)"></span><a href="{PREFIX}System.Text.Box-1.-ctor">'
            "<code>(constructor)</code></a></dt><dd>Makes a box.</dd>") in page
    assert page.index("(constructor)") < page.index("<code>Map</code>") < page.index("<code>Put</code>")
    assert "<h2>Properties</h2><dl>" in page
    assert "<code>Count</code></a></dt><dd>How many values it holds.</dd>" in page
    assert "<h2>Fields</h2>" not in page
    # Operators and members written for an interface only are left out.
    assert "op_Equality" not in page
    assert "Dispose" not in page
    assert page.endswith(
        "<p><small>Text from System.Text.xml, the documentation file shipped in Microsoft.NETCore.App.Ref. "
        "Remarks and examples are only on the full page.</small></p></article>"), page


def test_fields_and_events_of_a_type(library):
    page = library.article(TOOL)
    assert (f'<h2>Fields</h2><dl><dt><span id="system-text-tool-limit"></span><a href="{PREFIX}System.Text.Tool.Limit">'
            "<code>Limit</code></a></dt><dd>The largest size.</dd></dl><h2>Events</h2>") in page


def test_a_method_with_two_overloads(library):
    page = library.article(BOX + ".put")
    owner = f'<a href="{PREFIX}System.Text.Box-1"><code>Box&lt;T&gt;</code></a>'
    assert page == (
        "<article><h1>Box&lt;T&gt;.Put method</h1><p>2 overloads.</p>"
        '<section id="system-text-box-1-put(-0)"><h2>Box&lt;T&gt;.Put(T)</h2><p>Puts a value in.</p>'
        "<p><strong>Parameters</strong></p><dl><dt><code>value</code> <code>T</code></dt><dd>The value.</dd></dl>"
        "<p><strong>Returns:</strong> <code>true</code> when it fits.</p>"
        f'<p><strong>Exceptions</strong></p><dl><dt><a href="{PREFIX}System.ArgumentNullException">'
        "<code>ArgumentNullException</code></a></dt><dd><code>value</code> is <code>null</code>.</dd></dl>"
        f"<p><small>Method of {owner}</small></p></section>"
        '<section id="system-text-box-1-put(-0-system-int32())"><h2>Box&lt;T&gt;.Put(T, Int32[])</h2>'
        "<p>Puts a value in at several places.</p>"
        "<p><strong>Parameters</strong></p><dl><dt><code>value</code> <code>T</code></dt><dd>The value.</dd>"
        "<dt><code>places</code> <code>Int32[]</code></dt><dd>Where.</dd></dl>"
        f"<p><small>Method of {owner}</small></p></section>"
        "<p><small>Text from System.Text.xml, the documentation file shipped in Microsoft.NETCore.App.Ref. "
        "Remarks and examples are only on the full page.</small></p></article>")


def test_a_method_with_a_type_parameter_of_its_own(library):
    page = library.article(BOX + ".map")
    assert "<h1>Box&lt;T&gt;.Map method</h1>" in page
    assert "overloads" not in page
    assert ('<section id="system-text-box-1-map-1(system-func((-0-0)))">'
            "<h2>Box&lt;T&gt;.Map&lt;TResult&gt;(Func&lt;T, TResult&gt;)</h2>") in page
    assert ("<p><strong>Type parameters</strong></p><dl><dt><code>TResult</code></dt><dd>What the new box holds.</dd></dl>"
            "<p><strong>Parameters</strong></p><dl><dt><code>map</code> <code>Func&lt;T, TResult&gt;</code></dt>") in page


@pytest.mark.parametrize("name, title, heading, also", [
    (BOX + ".-ctor", "Box&lt;T&gt; constructor", "Box&lt;T&gt;(T)", "<small>Constructor of "),
    (BOX + ".count", "Box&lt;T&gt;.Count property", "Box&lt;T&gt;.Count", "<p><strong>Value:</strong> A number.</p>"),
    (BOX + ".item", "Box&lt;T&gt;.Item property", "Box&lt;T&gt;.Item[Int32]",
     "<dt><code>index</code> <code>Int32</code></dt><dd>The place.</dd>"),
    (TOOL + ".limit", "Tool.Limit field", "Tool.Limit", "<small>Field of "),
    (TOOL + ".changed", "Tool.Changed event", "Tool.Changed", "<small>Event of "),
])
def test_a_constructor_a_property_an_indexer_a_field_and_an_event(library, name, title, heading, also):
    page = library.article(name)
    assert f"<article><h1>{title}</h1>" in page
    assert f"<h2>{heading}</h2>" in page
    assert also in page


def test_a_namespace_lists_its_types(library):
    page = library.article("system.text")
    assert page.startswith(
        "<article><h1>System.Text namespace</h1>"
        "<p>5 types of this namespace, from the documentation files this site was built with.</p><dl>"
        f'<dt><a href="{PREFIX}System.Text.Box-1"><code>Box&lt;T&gt;</code></a></dt><dd>Holds one <code>T</code> value.'
    ), page
    assert "Enumerator" not in page    # a type inside a type is listed with that type


# Collecting ------------------------------------------------------------------------------

def test_a_popup_inside_a_popup_has_its_text_too_two_popups_deep(library):
    pages, answers, missing = collect(library, {BOX: {""}})
    # Box names Tool, Tool names Other, Other names Fourth. Fourth would be a third popup inside.
    assert sorted(pages) == [BOX, "system.text.other", TOOL]
    assert answers == {name: name for name in pages}
    assert missing == set()


def test_a_member_without_text_is_answered_by_its_type(library):
    pages, answers, _ = collect(library, {TOOL + ".undocumented": {""}})
    assert answers[TOOL + ".undocumented"] == TOOL
    assert TOOL in pages
    assert TOOL + ".undocumented" not in pages


def test_the_types_of_a_namespace_are_not_saved_for_the_namespace_alone(library):
    pages, _, _ = collect(library, {"system.text": {""}})
    assert sorted(pages) == ["system.text"]


def test_a_name_without_any_text_is_reported(library):
    pages, answers, missing = collect(library, {"system.nothing": {""}, TOOL + ".limit": {""}})
    assert missing == {"system.nothing"}
    assert "system.nothing" not in answers
    assert TOOL + ".limit" in pages


# The built site --------------------------------------------------------------------------

def test_the_learn_addresses_a_site_links_to(tmp_path):
    site = tmp_path / "site"
    write(site / "index.html",
          f'<a href="{PREFIX}System.Guid">a</a> <a href="{PREFIX}system.guid?view=net-10.0#system-guid-newguid">b</a> '
          f'<a href="{PREFIX}">the start page of the API browser</a> <a href="https://example.org/dotnet/api/x">c</a> '
          f'<a href="{PREFIX}system.string.join?view=net-10.0&amp;viewFallbackFrom=net-9.0">d</a>')
    write(site / "api" / "page.html", f'<a href="{PREFIX}System.Guid.NewGuid#system-guid-newguid">e</a>')
    write(site / "guide" / "index.html", f'<a href="{PREFIX}system.text.json">f</a>')     # a dirhtml page
    write(site / "_static" / "popup.html", f'<a href="{PREFIX}system.hidden">not a page of the site</a>')
    assert links_in_site(site) == {
        "system.guid": {"", "view=net-10.0"}, "system.guid.newguid": {""},
        "system.string.join": {"view=net-10.0&viewFallbackFrom=net-9.0"}, "system.text.json": {""}}


def test_a_page_that_is_not_utf_8_still_has_its_links_read(tmp_path):
    page = tmp_path / "site" / "old.html"      # copied into the site as it was, in Latin-1
    page.parent.mkdir()
    page.write_bytes(b"<p>Caf\xe9</p><a href=\"" + PREFIX.encode() + b"System.Guid\">Guid</a>")
    assert links_in_site(tmp_path / "site") == {"system.guid": {""}}


def test_the_saved_files_and_the_list_the_page_script_reads(tmp_path):
    site = tmp_path / "site"
    folder = site / "_static" / "api-previews"
    write(folder / "0123456789abcdef01234567.json", "{}")     # a popup saved by an earlier run
    write(folder / "notes.json", "{}")                         # a file this command did not write
    linked = {TOOL: {"", "view=net-10.0"}, TOOL + ".undocumented": {"view=net-10.0"}}
    save(site, {TOOL: "<article>Tool</article>"}, {TOOL: TOOL, TOOL + ".undocumented": TOOL}, linked,
         "2026-01-02T03:04:05+00:00", folder="api-previews")
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    # An address is listed without "?view=..." and with every "?view=..." it is linked with.
    assert sorted(manifest) == [PREFIX + TOOL, PREFIX + TOOL + ".undocumented",
                                PREFIX + TOOL + ".undocumented?view=net-10.0", PREFIX + TOOL + "?view=net-10.0"]
    assert len(set(manifest.values())) == 1
    assert sorted(path.name for path in folder.glob("*.json")) == \
        sorted(["manifest.json", "notes.json", manifest[PREFIX + TOOL]])
    assert json.loads((folder / manifest[PREFIX + TOOL]).read_text(encoding="utf-8")) == \
        {"url": PREFIX + TOOL, "html": "<article>Tool</article>", "fetchedAt": "2026-01-02T03:04:05+00:00"}


# Finding the documentation XML -----------------------------------------------------------

@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine with .NET in tmp_path/dotnet and NuGet packages in tmp_path/packages, both empty
    until a test writes into them."""
    monkeypatch.setenv("NUGET_PACKAGES", str(tmp_path / "packages"))
    monkeypatch.setattr(dotnet, "dotnet_installations", lambda: [tmp_path / "dotnet"])
    return tmp_path


def assets(root, project, **more):
    content = {
        "targets": {"net10.0": {
            "Some.Package/1.2.3": {"type": "package", "compile": {"lib/net8.0/Some.Package.dll": {"related": ".xml"}}},
            "Other.Folder/2.0.0": {"type": "package", "compile": {"lib/net10.0/Other.Folder.dll": {"related": ".pdb;.xml"}}},
            "No.Docs/1.0.0": {"type": "package", "compile": {"lib/net8.0/No.Docs.dll": {}}},
            "Not.On.Disk/1.0.0": {"type": "package", "compile": {"lib/net8.0/Not.On.Disk.dll": {"related": ".xml"}}},
            "Other.Project/1.0.0": {"type": "project", "compile": {"bin/placeholder/Other.Project.dll": {"related": ".xml"}}},
        }},
        "libraries": {"Some.Package/1.2.3": {"path": "some.package/1.2.3"}, "Other.Folder/2.0.0": {"path": "other.folder/2.0.0"},
                      "No.Docs/1.0.0": {"path": "no.docs/1.0.0"}, "Not.On.Disk/1.0.0": {"path": "not.on.disk/1.0.0"}},
        "packageFolders": {str(root / "named-in-the-file") + os.sep: {}},
        **more,
    }
    write(root / project / "obj" / "project.assets.json", json.dumps(content))
    return root / project


def test_the_packages_that_other_packages_bring_along(tmp_path):
    project = assets(tmp_path, "src/App")
    write(tmp_path / "cache/some.package/1.2.3/lib/net8.0/Some.Package.xml", "<doc/>")
    write(tmp_path / "named-in-the-file/other.folder/2.0.0/lib/net10.0/Other.Folder.xml", "<doc/>")
    write(tmp_path / "cache/no.docs/1.0.0/lib/net8.0/No.Docs.xml", "<doc/>")     # the assets file does not name it
    found = restored_packages([project, tmp_path / "src" / "NeverRestored"], [tmp_path / "cache"])
    assert found == {
        "some.package/1.2.3": tmp_path / "cache" / "some.package" / "1.2.3" / "lib" / "net8.0",
        "other.folder/2.0.0": tmp_path / "named-in-the-file" / "other.folder" / "2.0.0" / "lib" / "net10.0",
    }


def find_xml(root, pinned=(), in_project=(), framework="net10.0", chosen=None):
    """xml_folders() for one project, root/repo/src/App, built for `framework`.

    `pinned` versions go in root/repo/Directory.Packages.props, `in_project` ones in the project file.
    """
    if pinned:
        write(root / "repo" / "Directory.Packages.props", "<Project><ItemGroup>" + "".join(
            f'<PackageVersion Include="{name}" Version="{version}" />' for name, version in pinned)
            + "</ItemGroup></Project>")
    project = write(
        root / "repo/src/App/App.csproj",
        f"<Project><PropertyGroup><TargetFramework>{framework}</TargetFramework></PropertyGroup><ItemGroup>"
        + "".join(f'<PackageReference Include="{name}" Version="{version}" />' for name, version in in_project)
        + "</ItemGroup></Project>").parent
    return dotnet.xml_folders([project], chosen)


def test_the_newest_reference_pack_and_the_pinned_packages(machine):
    for version in ("10.0.9", "10.0.15", "9.0.11"):
        framework = "net9.0" if version.startswith("9") else "net10.0"
        write(machine / f"dotnet/packs/Microsoft.NETCore.App.Ref/{version}/ref/{framework}/System.Runtime.xml", "<doc/>")
    write(machine / "packages/microsoft.entityframeworkcore/10.0.15/lib/net10.0/Microsoft.EntityFrameworkCore.xml", "<doc/>")
    write(machine / "packages/older.package/3.0.0/lib/net8.0/Older.Package.xml", "<doc/>")
    write(machine / "packages/older.package/3.0.0/lib/net6.0/Older.Package.xml", "<doc/>")
    found, not_found = find_xml(machine, [("Microsoft.EntityFrameworkCore", "10.0.15"), ("Older.Package", "3.0.0"),
                                          ("Never.Downloaded", "1.0.0")])
    assert found == [
        machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0",
        machine / "packages/microsoft.entityframeworkcore/10.0.15/lib/net10.0",
        machine / "packages/older.package/3.0.0/lib/net8.0",      # no folder for net10.0: the newest it has
    ]
    assert len(not_found) == 1
    assert "Microsoft.AspNetCore.App.Ref for net10.0" in not_found[0]


def test_a_pack_for_an_older_framework_comes_from_the_installation_that_has_it(machine, monkeypatch):
    # WSL has .NET 10 only; the Windows installation, which Visual Studio uses, also has .NET 8.
    write(machine / "wsl/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Runtime.xml", "<doc/>")
    write(machine / "windows/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Runtime.xml", "<doc/>")
    write(machine / "windows/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0/System.Runtime.xml", "<doc/>")
    write(machine / "windows/packs/Microsoft.AspNetCore.App.Ref/8.0.34/ref/net8.0/Microsoft.AspNetCore.Mvc.Core.xml", "<doc/>")
    monkeypatch.setattr(dotnet, "dotnet_installations", lambda: [machine / "wsl", machine / "windows"])
    found, not_found = find_xml(machine, framework="net8.0")
    assert found == [machine / "windows/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0",
                     machine / "windows/packs/Microsoft.AspNetCore.App.Ref/8.0.34/ref/net8.0"]
    assert not_found == []


def test_a_pack_is_also_looked_for_in_the_package_folders(machine):
    # A build downloads a reference pack as a NuGet package when the installation does not have it.
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.20/ref/net8.0/System.Runtime.xml", "<doc/>")
    write(machine / "packages/microsoft.netcore.app.ref/8.0.27/ref/net8.0/System.Runtime.xml", "<doc/>")
    write(machine / "named-in-the-file/microsoft.aspnetcore.app.ref/8.0.27/ref/net8.0/Microsoft.AspNetCore.Mvc.Core.xml",
          "<doc/>")
    assets(machine, "repo/src/App", targets={})
    found, not_found = find_xml(machine, framework="net8.0")
    assert found == [machine / "packages/microsoft.netcore.app.ref/8.0.27/ref/net8.0",      # newer than 8.0.20
                     machine / "named-in-the-file/microsoft.aspnetcore.app.ref/8.0.27/ref/net8.0"]
    assert not_found == []


def test_a_version_written_in_a_project_file_counts_as_pinned(machine):
    write(machine / "packages/some.mapper/2.1.35/lib/net461/Some.Mapper.xml", "<doc/>")    # the old .NET Framework
    write(machine / "packages/some.mapper/2.1.35/lib/net7.0/Some.Mapper.xml", "<doc/>")
    write(machine / "packages/some.mapper/2.1.35/lib/net9.0/Some.Mapper.xml", "<doc/>")    # newer than the project
    write(machine / "packages/only.standard/1.0.0/lib/netstandard2.0/Only.Standard.xml", "<doc/>")
    found, _ = find_xml(machine, in_project=[("Some.Mapper", "2.1.35"), ("Only.Standard", "1.0.0")], framework="net8.0")
    assert found == [machine / "packages/some.mapper/2.1.35/lib/net7.0",
                     machine / "packages/only.standard/1.0.0/lib/netstandard2.0"]


def test_a_project_that_was_never_restored_is_reported_with_what_to_do(machine):
    _, not_found = find_xml(machine, in_project=[("Some.Mapper", "2.1.35")])
    assert len(not_found) == 3        # the two reference packs, and the packages of the project
    assert "the packages of App" in not_found[2]
    assert "dotnet restore" in not_found[2]

    assets(machine, "repo/src/App")
    _, not_found = find_xml(machine, in_project=[("Some.Mapper", "2.1.35")])
    assert len(not_found) == 2


def test_the_framework_given_wins_over_the_projects(machine):
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Runtime.xml", "<doc/>")
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0/System.Runtime.xml", "<doc/>")
    found, _ = find_xml(machine, framework="net10.0", chosen="net8.0")
    assert found == [machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0"]


def test_a_framework_for_one_platform_reads_the_plain_frameworks_files(machine):
    # A Windows desktop app is built for net8.0-windows. The reference pack is the one for net8.0.
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0/System.Runtime.xml", "<doc/>")
    found, _ = find_xml(machine, framework="net8.0-windows")
    assert found == [machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0"]


def test_a_framework_set_by_a_property_counts_as_none(machine):
    # <TargetFramework>$(AppFramework)</TargetFramework>: the value is set somewhere else.
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Runtime.xml", "<doc/>")
    found, _ = find_xml(machine, framework="$(AppFramework)")
    assert found == [machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0"]


def test_a_project_file_that_is_not_utf_8_is_still_read(machine):
    write(machine / "packages/some.mapper/2.1.35/lib/net8.0/Some.Mapper.xml", "<doc/>")
    project = machine / "repo" / "App"
    project.mkdir(parents=True)
    (project / "App.csproj").write_bytes(
        b"<Project><!-- Caf\xe9 --><PropertyGroup><TargetFramework>net8.0</TargetFramework></PropertyGroup>"
        b'<ItemGroup><PackageReference Include="Some.Mapper" Version="2.1.35" /></ItemGroup></Project>')
    found, not_found = dotnet.xml_folders([project])
    assert found == [machine / "packages/some.mapper/2.1.35/lib/net8.0"]
    assert "the packages of App" in not_found[-1]


def test_without_projects_the_newest_reference_packs_are_read(machine):
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Runtime.xml", "<doc/>")
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0/System.Runtime.xml", "<doc/>")
    found, not_found = dotnet.xml_folders([])
    assert found == [machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0"]
    assert len(not_found) == 1 and "Microsoft.AspNetCore.App.Ref" in not_found[0]


def test_where_dotnet_is_installed(tmp_path, monkeypatch):
    for name in ("root/dotnet", "wsl/dotnet", "windows/dotnet.exe"):
        write(tmp_path / name, "")
    programs = {"dotnet": str(tmp_path / "wsl" / "dotnet"), "dotnet.exe": str(tmp_path / "windows" / "dotnet.exe")}
    monkeypatch.setattr(dotnet.shutil, "which", programs.get)
    monkeypatch.setattr(dotnet, "WINDOWS_DOTNET", tmp_path / "not-there")
    monkeypatch.setenv("DOTNET_ROOT", str(tmp_path / "root"))
    assert dotnet_installations() == [tmp_path / "root", tmp_path / "wsl", tmp_path / "windows"]
    monkeypatch.setenv("DOTNET_ROOT", str(tmp_path / "wsl"))       # the same folder twice
    assert dotnet_installations() == [tmp_path / "wsl", tmp_path / "windows"]
    monkeypatch.setenv("DOTNET_ROOT", str(tmp_path / "gone"))      # a folder that is not there
    assert dotnet_installations() == [tmp_path / "wsl", tmp_path / "windows"]


# The command -----------------------------------------------------------------------------

@pytest.fixture
def site(machine):
    folder = machine / "html"
    write(folder / "_static" / "basic.css", "")
    return folder


def run(site, *options):
    return cli.main(["dotnet", str(site), *map(str, options)])


def saved_html(site, name):
    folder = site / "_static" / "dotnet-previews"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return json.loads((folder / manifest[PREFIX + name]).read_text(encoding="utf-8"))["html"]


def test_cli_writes_manifest_into_the_built_site(machine, site, capsys):
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Tool?view=net-10.0">Tool</a>')
    xml = write(machine / "xml" / "System.Text.xml", SAMPLE).parent
    assert run(site, "--xml-dir", xml) == 0
    out, err = capsys.readouterr()
    folder = site / "_static" / "dotnet-previews"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    # Tool, and what its popup names two popups deep: Other and Fourth.
    assert sorted(address[len(PREFIX):] for address in manifest) == [
        "system.text.fourth", "system.text.other", TOOL, TOOL + "?view=net-10.0"]
    assert "<h1>Tool</h1>" in saved_html(site, TOOL)
    assert out.startswith("Saved 3 .NET popups (")
    assert f"for 1 linked name, from 1 folder of documentation XML, into {folder}\n" in out
    assert "note: documentation XML not found for Microsoft.NETCore.App.Ref" in err


def test_cli_lists_the_linked_names_that_no_documentation_describes(machine, site, capsys):
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Fifth">a</a> <a href="{PREFIX}system.nothing">b</a>')
    xml = write(machine / "xml" / "System.Text.xml", SAMPLE).parent
    assert run(site, "--xml-dir", xml) == 0
    out, err = capsys.readouterr()
    assert out.startswith("Saved 1 .NET popup (")
    assert "for 2 linked names, from 1 folder" in out
    assert "note: no documentation XML describes these linked names, so they get no popup: system.nothing\n" in err


@pytest.mark.parametrize("given", ["project file", "project folder"])
def test_cli_reads_the_packages_of_a_project(machine, site, given):
    project = write(machine / "src/App/App.csproj",
                    "<Project><PropertyGroup><TargetFramework>net8.0</TargetFramework></PropertyGroup>"
                    '<ItemGroup><PackageReference Include="Some.Mapper" Version="2.1.35" /></ItemGroup></Project>')
    write(machine / "packages/some.mapper/2.1.35/lib/net8.0/Some.Mapper.xml",
          one_type("Microsoft.Mapping.Mapper", "Maps one object to another."))
    write(site / "index.html", f'<a href="{PREFIX}Microsoft.Mapping.Mapper">Mapper</a>')
    assert run(site, "--project", project if given == "project file" else project.parent) == 0
    assert "Maps one object to another." in saved_html(site, "microsoft.mapping.mapper")


def test_cli_reads_the_framework_it_is_given(machine, site):
    for version, framework in (("8.0.34", "net8.0"), ("10.0.15", "net10.0")):
        write(machine / f"dotnet/packs/Microsoft.NETCore.App.Ref/{version}/ref/{framework}/System.Text.xml",
              one_type("System.Text.Tool", f"From {framework}."))
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Tool">Tool</a>')
    assert run(site, "--framework", "net8.0") == 0
    assert "From net8.0." in saved_html(site, TOOL)


def test_cli_folders_given_win_over_the_folders_it_finds(machine, site):
    write(machine / "dotnet/packs/Microsoft.NETCore.App.Ref/10.0.15/ref/net10.0/System.Text.xml",
          one_type("System.Text.Tool", "From the SDK."))
    xml = write(machine / "xml" / "System.Text.xml", one_type("System.Text.Tool", "From the folder given.")).parent
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Tool">Tool</a>')
    assert run(site, "--xml-dir", xml) == 0
    assert "From the folder given." in saved_html(site, TOOL)


@pytest.mark.parametrize("option, value, words", [
    pytest.param("--project", "missing/App.csproj", "does not exist", id="no-project"),
    pytest.param("--project", "empty", "no .csproj file", id="folder-without-a-project-file"),
    pytest.param("--project", "notes.txt", "is not a .csproj file", id="not-a-project-file"),
    pytest.param("--xml-dir", "missing", "is not a folder", id="no-xml-folder"),
    pytest.param("--framework", "net*", "target framework", id="not-a-framework"),
])
def test_cli_stops_before_writing_anything_when_its_input_is_wrong(machine, site, capsys, option, value, words):
    (machine / "empty").mkdir()
    write(machine / "notes.txt", "")
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Tool">Tool</a>')
    assert run(site, option, value if option == "--framework" else machine / value) == 2
    assert words in capsys.readouterr().err
    assert not (site / "_static" / "dotnet-previews").exists()


def test_cli_needs_a_built_site(machine, capsys):
    write(machine / "notes" / "index.html", "<p>Not built by Sphinx.</p>")
    assert run(machine / "notes") == 2
    assert "not a built Sphinx HTML site" in capsys.readouterr().err
    assert not (machine / "notes" / "_static").exists()


@pytest.mark.parametrize("options", [
    pytest.param([], id="nothing-installed"),
    pytest.param(["--xml-dir", "empty"], id="a-folder-without-xml"),
])
def test_cli_keeps_the_last_popups_when_it_finds_no_documentation_xml(machine, site, capsys, options):
    # Writing would remove every popup of the last run and save none in their place.
    (machine / "empty").mkdir()
    write(site / "index.html", f'<a href="{PREFIX}System.Text.Tool">Tool</a>')
    folder = site / "_static" / "dotnet-previews"
    last = {name: write(folder / name, text) for name, text in
            [("manifest.json", json.dumps({PREFIX + TOOL: "tool.json"})), ("tool.json", '{"html": "<h1>Tool</h1>"}')]}
    assert run(site, *[machine / option if option == "empty" else option for option in options]) == 2
    out, err = capsys.readouterr()
    assert "found no documentation XML" in err and not out
    assert {name: path.read_text(encoding="utf-8") for name, path in last.items()} == {
        "manifest.json": json.dumps({PREFIX + TOOL: "tool.json"}), "tool.json": '{"html": "<h1>Tool</h1>"}'}


def test_cli_needs_no_documentation_xml_for_a_site_without_dotnet_links(machine, site, capsys):
    write(site / "index.html", "<p>No links to .NET.</p>")
    assert run(site) == 0
    assert capsys.readouterr().out.startswith("Saved 0 .NET popups (")
