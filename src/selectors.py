"""A small CSS-selector engine over html.parser, so the scraper needs nothing installed.

Supports the part of CSS that configuration files actually use:
    tag            article
    .class         .product_pod
    #id            #messages
    [attr]         [href]
    [attr="v"]     [class="price"]
    descendant     article.product_pod h3 a
    child          ul > li
Pseudo-classes, sibling combinators and :nth-child are deliberately not supported; a config that
needs them is a sign the page wants a real browser, not a parser.
"""
from __future__ import annotations
from html.parser import HTMLParser
import re

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "_text")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = []
        self.parent = parent
        self._text = []

    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def text(self):
        out = []
        for part in self._text:
            out.append(part if isinstance(part, str) else part.text())
        return re.sub(r"\s+", " ", "".join(out)).strip()

    def attr(self, name, default=None):
        return self.attrs.get(name, default)

    def __repr__(self):
        return f"<{self.tag} {' '.join(self.classes)}>"


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.stack[-1])
        self.stack[-1].children.append(node)
        self.stack[-1]._text.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.stack[-1])
        self.stack[-1].children.append(node)
        self.stack[-1]._text.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1]._text.append(data)


def parse(html: str) -> Node:
    b = _Builder()
    b.feed(html)
    return b.root


_SIMPLE = re.compile(
    r"^(?P<tag>[a-zA-Z][\w-]*|\*)?"
    r"(?P<rest>(?:[.#][\w-]+|\[[^\]]+\])*)$"
)
_PART = re.compile(r"([.#][\w-]+)|(\[[^\]]+\])")
_ATTR = re.compile(r"^\[([\w-]+)(?:([~^$*]?=)\"?([^\"\]]*)\"?)?\]$")


class Simple:
    def __init__(self, token: str):
        m = _SIMPLE.match(token)
        if not m:
            raise ValueError(f"unsupported selector part: {token!r}")
        self.tag = m.group("tag") if m.group("tag") not in (None, "*") else None
        self.classes, self.id, self.attrs = [], None, []
        for cls, attr in _PART.findall(m.group("rest") or ""):
            if cls.startswith("."):
                self.classes.append(cls[1:])
            elif cls.startswith("#"):
                self.id = cls[1:]
            elif attr:
                am = _ATTR.match(attr)
                if not am:
                    raise ValueError(f"unsupported attribute selector: {attr!r}")
                self.attrs.append((am.group(1), am.group(2), am.group(3)))

    def matches(self, node: Node) -> bool:
        if node.tag.startswith("#"):
            return False
        if self.tag and node.tag != self.tag:
            return False
        if self.id and node.attr("id") != self.id:
            return False
        node_classes = set(node.classes)
        if any(c not in node_classes for c in self.classes):
            return False
        for name, op, want in self.attrs:
            have = node.attr(name)
            if have is None:
                return False
            if op is None:
                continue
            if op == "=" and have != want:
                return False
            if op == "~=" and want not in have.split():
                return False
            if op == "^=" and not have.startswith(want):
                return False
            if op == "$=" and not have.endswith(want):
                return False
            if op == "*=" and want not in have:
                return False
        return True


def _walk(node):
    for child in node.children:
        yield child
        yield from _walk(child)


def select(root: Node, selector: str):
    """Every node matching the selector, in document order."""
    steps = []
    for raw in re.split(r"\s*(>)\s*|\s+", selector.strip()):
        if raw:
            steps.append(raw)
    if not steps:
        return []

    combinator = " "
    current = [root]
    for step in steps:
        if step == ">":
            combinator = ">"
            continue
        simple = Simple(step)
        nxt, seen = [], set()
        for node in current:
            pool = node.children if combinator == ">" else _walk(node)
            for cand in pool:
                if simple.matches(cand) and id(cand) not in seen:
                    seen.add(id(cand))
                    nxt.append(cand)
        current = nxt
        combinator = " "
    return current


def select_one(root: Node, selector: str):
    found = select(root, selector)
    return found[0] if found else None
