"""Give each line of a code block an id (L-1, L-2, ...), so that a link to
page.html#L8-L11 can show just those lines. Only code blocks with the
with-line-ids class get them."""

from docutils import nodes


def add_line_ids(app, doctree, docname):
    for block in doctree.findall(nodes.literal_block):
        if "with-line-ids" in block["classes"]:
            block.setdefault("highlight_args", {})["linespans"] = "L"


def setup(app):
    app.connect("doctree-resolved", add_line_ids)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
