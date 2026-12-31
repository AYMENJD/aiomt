"""Write the API reference from the source of the library, which does not have to be installed.

A line such as `::: Recognizer` in a page of the reference becomes the signature, the text and the parameters of that name.
"""

import ast
import html
import json
import re
from pathlib import Path

import griffe
from properdocs.exceptions import PluginError
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

PACKAGE = "aiomt"
ROOT = Path(__file__).parents[2]
DIRECTIVE = re.compile(r"^::: ([\w.]+)$", re.MULTILINE)
PRIVATE = re.compile(r"\b(?:_types|_models|_engine|_errors|_languages|builtins)\.")

pages = {}
entries = []
package = None


def slug(name):
    return name.lower().replace("_", "-").replace(".", "-")


def on_pre_build(config):
    """Load the source again, it may have changed, and note the page of every name."""
    global package
    pages.clear()
    entries.clear()
    package = griffe.load(PACKAGE, search_paths=[ROOT], docstring_parser="google")
    for file in Path(config.docs_dir, "reference").glob("*.md"):
        for name in DIRECTIVE.findall(file.read_text(encoding="utf-8")):
            pages[name] = file.stem
            for member in members(find(name)):
                pages[f"{name}.{member.name}"] = file.stem
    missing = {name for name in package.exports if name not in pages}
    if missing:
        raise PluginError(f"The reference does not mention {', '.join(sorted(missing))}")


def find(name):
    try:
        item = package[name]
        return item.final_target if item.is_alias else item
    except KeyError as error:
        raise PluginError(f"The reference asks for an unknown name: {name}") from error


def members(item):
    """The public methods and properties of a class, in the order of the source."""
    if not item.is_class:
        return []
    return [
        member
        for member in item.members.values()
        if not member.is_alias
        and not member.name.startswith("_")
        and member.has_docstring
        and (member.is_function or "property" in member.labels)
    ]


def link(name):
    return f"{pages[name]}.md#{slug(name)}"


def linked(source):
    """A type, with the names of this library linked."""
    text = html.escape(PRIVATE.sub("", str(source)), quote=False)
    return re.sub(
        r"\b[A-Z]\w+\b",
        lambda match: (
            f'<a href="{pages[match[0]]}/#{slug(match[0])}">{match[0]}</a>'.replace(
                'href="', 'href="../'
            )
            if match[0] in pages
            else match[0]
        ),
        text,
    )


def prose(text):
    """Link the names of this library that a docstring mentions."""

    def replace(match):
        name = match[1].removesuffix("()").removeprefix(f"{PACKAGE}.")
        return f"[{match[0]}]({link(name)})" if name in pages else match[0]

    return re.sub(r"`([\w.]+(?:\(\))?)`", replace, text or "")


def inline(text):
    """Docstrings of parameters go into HTML, where Markdown does not run."""
    text = html.escape(" ".join((text or "").split()), quote=False)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def signature(item, name):
    awaited = "async " if "async" in item.labels else ""
    parameters = [p for p in item.parameters if p.name not in ("self", "cls")]
    parts, star = [], False
    for parameter in parameters:
        if parameter.kind is griffe.ParameterKind.keyword_only and not star:
            parts.append("*")
            star = True
        part = parameter.name
        if parameter.annotation is not None:
            part += f": {PRIVATE.sub('', str(parameter.annotation))}"
        if parameter.default is not None:
            part += f" = {parameter.default}" if parameter.annotation else f"={parameter.default}"
        parts.append(part)
    returns = f" -> {PRIVATE.sub('', str(item.returns))}" if item.returns is not None else ""
    one = f"{awaited}def {name}({', '.join(parts)}){returns}"
    if len(one) > 76:
        one = (
            f"{awaited}def {name}(\n" + "".join(f"    {part},\n" for part in parts) + f"){returns}"
        )
    code = highlight(one, PythonLexer(), HtmlFormatter(nowrap=True)).strip()
    return f'<div class="highlight"><pre><code>{code}</code></pre></div>'


def rows(items, prefix):
    """Parameters or attributes. Each is (name, type, default, text)."""
    if not items:
        return ""
    out = []
    for name, kind, default, text in items:
        default = (
            f"<i>default <code>{html.escape(str(default), quote=False)}</code></i>"
            if default is not None
            else ""
        )
        out.append(
            f'<div id="{slug(prefix + "." + name)}"><dt><b>{name}</b> <span>{linked(kind)}</span>{default}</dt>'
            f"<dd>{inline(text)}</dd></div>"
        )
    return f'<dl class="params">{"".join(out)}</dl>'


def sections(item):
    text, documented, returns, raises = [], {}, "", []
    for section in item.docstring.parsed if item.docstring else []:
        if section.kind is griffe.DocstringSectionKind.text:
            text.append(section.value)
        elif section.kind is griffe.DocstringSectionKind.parameters:
            documented = {entry.name: entry.description for entry in section.value}
        elif section.kind in (
            griffe.DocstringSectionKind.returns,
            griffe.DocstringSectionKind.yields,
        ):
            returns = " ".join(entry.description for entry in section.value)
        elif section.kind is griffe.DocstringSectionKind.raises:
            raises = [(str(entry.annotation), entry.description) for entry in section.value]
    return "\n\n".join(text), documented, returns, raises


def summary(item):
    text = sections(item)[0].split("\n\n")[0]
    return " ".join(text.split()).split(". ")[0].rstrip(".")


def described(parameters, documented, prefix):
    return rows(
        [
            (p.name, p.annotation, p.default, documented.get(p.name, ""))
            for p in parameters
            if p.name not in ("self", "cls")
        ],
        prefix,
    )


def function(item, name, level):
    text, documented, returns, raises = sections(item)
    shown = name.split(".")[-1]
    title = f"{'await ' if 'async' in item.labels else ''}{name}()"
    parts = [
        f"{'#' * level} `{title}` {{ #{slug(name)} }}",
        prose(text),
        signature(item, shown),
        described(item.parameters, documented, name),
    ]
    if returns:
        parts.append(f"**Returns** {prose(returns)}")
    if raises:
        parts.append("**Raises**")
        parts.append(
            "\n".join(
                f"- [`{error}`]({link(error)}): {text}"
                if error in pages
                else f"- `{error}`: {text}"
                for error, text in raises
            )
        )
    return "\n\n".join(part for part in parts if part)


def of_class(item, name, level):
    text, documented, _, _ = sections(item)
    parts = [f"{'#' * level} `{name}` {{ #{slug(name)} }}"]
    bases = [str(base) for base in item.bases if str(base) in pages or str(base) == "Exception"]
    if bases:
        base = bases[0]
        parts.append(f"A kind of {f'[`{base}`]({link(base)})' if base in pages else f'`{base}`'}.")
    parts.append(prose(text))
    fields = [
        (a.name, a.annotation, field_default(a.value), documented.get(a.name, ""))
        for a in item.members.values()
        if a.is_attribute
        and "property" not in a.labels
        and "instance-attribute" in a.labels
        and "class-attribute" not in a.labels | set()
        and not a.name.startswith("_")
        and a.annotation is not None
    ]
    if "dataclass" in item.labels:
        fields = [
            (a.name, a.annotation, field_default(a.value), documented.get(a.name, ""))
            for a in item.members.values()
            if a.is_attribute
            and "property" not in a.labels
            and not a.name.startswith("_")
            and a.annotation is not None
        ]
    parts.append(rows(fields, name))
    for member in members(item):
        full = f"{name}.{member.name}"
        if member.is_function:
            parts.append(function(member, full, level + 1))
        else:
            parts.append(
                f"{'#' * (level + 1)} `{full}` {{ #{slug(full)} }}\n\n"
                f'<p class="kind">Property, <code>{linked(member.annotation)}</code></p>\n\n'
                f"{prose(sections(member)[0])}"
            )
        entries.append(
            [full, "method" if member.is_function else "property", summary(member), address(full)]
        )
    return "\n\n".join(part for part in parts if part)


def field_default(value):
    """The default a dataclass field is written with, also inside `field()`."""
    if value is None:
        return None
    call = ast.parse(str(value), mode="eval").body
    if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "field":
        return next((ast.unparse(k.value) for k in call.keywords if k.arg == "default"), None)
    return str(value)


def attribute(item, name, level):
    text = sections(item)[0]
    kind = "" if item.annotation is None or "TypeAlias" in str(item.annotation) else item.annotation
    value = (
        PRIVATE.sub("", str(item.value)) if not kind and "_native" not in str(item.value) else ""
    )
    return "\n\n".join(
        part
        for part in (
            f"{'#' * level} `{name}` {{ #{slug(name)} }}",
            prose(text),
            f"```python\n{name} = {value}\n```" if value else "",
        )
        if part
    )


def address(name):
    return f"reference/{pages[name]}/#{slug(name)}"


def on_page_markdown(markdown, page, config, files):
    if not page.file.src_uri.startswith("reference/"):
        return markdown

    def write(match):
        name = match[1]
        item = find(name)
        if item.is_class:
            kind, text = "class", of_class(item, name, 2)
        elif item.is_function:
            kind, text = "function", function(item, name, 2)
        else:
            kind, text = "value", attribute(item, name, 2)
        entries.append([name, kind, summary(item), address(name)])
        return text

    return DIRECTIVE.sub(write, markdown)


def on_post_build(config):
    folder = Path(config.site_dir, "search")
    folder.mkdir(exist_ok=True)
    folder.joinpath("reference.json").write_text(
        json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
