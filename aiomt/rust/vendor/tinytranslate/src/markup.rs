//! HTML on its way into the model and out of it.
//!
//! The model knows `<b> <i> <u> <s> <code> <spoiler>` and numbered slots: `<a0>` for other tags with text in them, and
//! `<u0>` and `<e0>` for things without text such as an emoji. [`parse`] brings any HTML into such tags, and characters
//! such as `&lt;` back to what they mean. Blocks such as paragraphs, table cells and buttons are translated one by one,
//! and their tags never reach the model. Media, formulas and blocks of code stay as they are.
//!
//! [`restore`] does the opposite. The model sometimes forgets one tag of a pair, crosses two pairs or writes a tag
//! around nothing. Programs reject HTML like that, so what comes out is always well formed, whatever the model wrote.

use alloc::collections::BTreeMap;
use alloc::string::{String, ToString};
use alloc::vec::Vec;

use crate::tg_html::{EntityMap, NL_TOKEN};

/// How much of a piece of code the model gets to see. It is only there to be placed, so its beginning is enough.
const CODE_SEEN: usize = 48;

/// The two tags of a pair as they were written.
#[derive(Debug, Clone)]
pub struct Tag {
    open: String,
    close: String,
    /// For code, what is between them.
    code: Option<String>,
}

/// The tags of a whole text. In the text itself they are numbered: `<a17>`, `<code2>`, `<p0>`, `<u3/>`, `<e5/>`.
#[derive(Debug, Default)]
pub struct Markup {
    tags: BTreeMap<String, Tag>,
    atoms: BTreeMap<String, String>,
}

pub enum Segment {
    Text(String),
    /// Goes past the model.
    Fixed(String),
}

/// `<a href="x">`, `</a>` or `<br/>` at the beginning of a text.
struct Found<'a> {
    len: usize,
    name: String,
    /// The name as it was written.
    written: &'a str,
    attributes: &'a str,
    close: bool,
    alone: bool,
}

fn find_tag(text: &str) -> Option<Found<'_>> {
    let rest = text.strip_prefix('<')?;
    let (close, rest) = rest.strip_prefix('/').map_or((false, rest), |r| (true, r));
    let name_len = rest.find(|c: char| !(c.is_ascii_alphanumeric() || c == '-')).unwrap_or(rest.len());
    if !rest.starts_with(|c: char| c.is_ascii_alphabetic()) {
        return None;
    }
    let (name, rest) = rest.split_at(name_len);
    let mut quote = None;
    let end = rest.char_indices().find(|&(_, c)| {
        match quote {
            Some(q) if c == q => quote = None,
            None if c == '"' || c == '\'' => quote = Some(c),
            None if c == '>' => return true,
            _ => (),
        }
        false
    })?;
    let inner = &rest[..end.0];
    if !inner.is_empty() && !inner.starts_with(|c: char| c.is_whitespace() || c == '/') {
        return None;
    }
    let written = name;
    let name = name.to_ascii_lowercase();
    let alone = inner.ends_with('/')
        || matches!(name.as_str(), "br" | "hr" | "img" | "input" | "wbr" | "meta" | "link" | "source" | "col");
    Some(Found { len: text.len() - rest.len() + end.0 + 1, name, written, attributes: inner, close, alone })
}

/// The names of the characters from 160 to 255.
const LATIN: &str = "nbsp iexcl cent pound curren yen brvbar sect uml copy ordf laquo not shy reg macr deg plusmn sup2 sup3 \
    acute micro para middot cedil sup1 ordm raquo frac14 frac12 frac34 iquest Agrave Aacute Acirc Atilde Auml Aring \
    AElig Ccedil Egrave Eacute Ecirc Euml Igrave Iacute Icirc Iuml ETH Ntilde Ograve Oacute Ocirc Otilde Ouml times \
    Oslash Ugrave Uacute Ucirc Uuml Yacute THORN szlig agrave aacute acirc atilde auml aring aelig ccedil egrave eacute \
    ecirc euml igrave iacute icirc iuml eth ntilde ograve oacute ocirc otilde ouml divide oslash ugrave uacute ucirc \
    uuml yacute thorn yuml";

/// The character that `&lt;` or `&#60;` at the beginning of a text stands for.
fn find_character(text: &str) -> Option<(usize, char)> {
    let end = text.bytes().take(10).position(|b| b == b';')?;
    let c = match text.get(1..end)? {
        "lt" => '<',
        "gt" => '>',
        "amp" => '&',
        "quot" => '"',
        "apos" => '\'',
        "hellip" => '…',
        "mdash" => '—',
        "ndash" => '–',
        "lsquo" => '‘',
        "rsquo" => '’',
        "ldquo" => '“',
        "rdquo" => '”',
        "bdquo" => '„',
        "euro" => '€',
        "bull" => '•',
        "trade" => '™',
        name => {
            let Some(number) = name.strip_prefix('#') else {
                let index = LATIN.split(' ').filter(|n| !n.is_empty()).position(|n| n == name)?;
                return Some((end + 1, char::from_u32(160 + index as u32)?));
            };
            let value = match number.strip_prefix(['x', 'X']) {
                Some(hex) => u32::from_str_radix(hex, 16),
                None => number.parse(),
            };
            char::from_u32(value.ok()?).filter(|c| !c.is_control() || c.is_whitespace())?
        }
    };
    Some((end + 1, c))
}

fn escape(c: char, out: &mut String) {
    match c {
        '<' => out.push_str("&lt;"),
        '>' => out.push_str("&gt;"),
        '&' => out.push_str("&amp;"),
        _ => out.push(c),
    }
}

/// What happens to a tag.
enum Kind {
    /// The model knows it under this name.
    Known(&'static str),
    /// It goes around text in a sentence.
    Inline,
    /// Its text stays, and the model sees it.
    Code,
    /// It stands in a sentence like a word.
    Atom,
    /// The text before, in and after it is translated separately.
    Block,
    /// A block that stays as it is with everything in it.
    Fixed,
}

fn kind(tag: &Found<'_>) -> Kind {
    match tag.name.as_str() {
        "b" | "strong" => Kind::Known("b"),
        "i" | "em" => Kind::Known("i"),
        "u" | "ins" => Kind::Known("u"),
        "s" | "strike" | "del" => Kind::Known("s"),
        "spoiler" | "tg-spoiler" => Kind::Known("spoiler"),
        "span" if tag.attributes.contains("tg-spoiler") => Kind::Known("spoiler"),
        "code" | "kbd" | "samp" | "var" | "tt" => Kind::Code,
        "emoji" | "tg-emoji" | "tg-math" | "wbr" => Kind::Atom,
        "img" if tag.attributes.contains("tg://emoji") => Kind::Atom,
        "img" | "input" | "hr" | "br" | "pre" | "video" | "audio" | "picture" | "iframe" | "canvas" | "svg"
        | "math" | "script" | "style" | "meta" | "link" | "tg-document" | "tg-map" | "tg-math-block" => Kind::Fixed,
        "address" | "article" | "aside" | "blockquote" | "body" | "button" | "caption" | "col" | "colgroup" | "dd"
        | "details" | "div" | "dl" | "dt" | "figcaption" | "figure" | "footer" | "form" | "h1" | "h2" | "h3" | "h4"
        | "h5" | "h6" | "head" | "header" | "html" | "li" | "main" | "nav" | "ol" | "option" | "p" | "section"
        | "select" | "summary" | "table" | "tbody" | "td" | "tfoot" | "th" | "thead" | "title" | "tr" | "ul"
        | "tg-button" | "tg-button-row" | "tg-collage" | "tg-slideshow" | "tg-thinking" => Kind::Block,
        _ => Kind::Inline,
    }
}

/// Where the element that `tag` begins has its end: before and after its last tag, counted from after `tag`.
fn element_end(tag: &Found<'_>, after: &str) -> Option<(usize, usize)> {
    let mut depth = 0;
    let mut i = 0;
    loop {
        i += after[i..].find('<')?;
        let Some(next) = find_tag(&after[i..]) else {
            i += 1;
            continue;
        };
        if next.name == tag.name && next.close {
            if depth == 0 {
                return Some((i, i + next.len));
            }
            depth -= 1;
        } else if next.name == tag.name && !next.alone {
            depth += 1;
        }
        i += next.len;
    }
}

/// `<!-- a comment -->`, `<!DOCTYPE html>` or `<?xml ?>` at the beginning of a text.
fn find_comment(text: &str) -> Option<usize> {
    if text.starts_with("<!--") {
        return text.find("-->").map(|at| at + 3);
    }
    let named = text.strip_prefix("<!").is_some_and(|rest| rest.starts_with(|c: char| c.is_ascii_alphabetic()));
    (named || text.starts_with("<?")).then(|| text.find('>')).flatten().map(|at| at + 1)
}

/// In HTML with paragraphs, tables or line breaks, the lines of the source mean nothing.
fn has_blocks(html: &str) -> bool {
    let mut i = 0;
    while let Some(at) = html[i..].find('<') {
        i += at;
        let Some(tag) = find_tag(&html[i..]) else {
            i += 1;
            continue;
        };
        if !matches!(tag.name.as_str(), "blockquote" | "pre") && matches!(kind(&tag), Kind::Block | Kind::Fixed) {
            return true;
        }
        i += tag.len;
    }
    false
}

/// A piece of code as the model sees it: its words, without anything that looks like a tag.
fn code_seen(code: &str) -> String {
    let mut out = String::new();
    let mut i = 0;
    while i < code.len() && out.len() < CODE_SEEN {
        if let Some(tag) = find_tag(&code[i..]) {
            i += tag.len;
            continue;
        }
        let (len, c) = find_character(&code[i..]).unwrap_or_else(|| {
            let c = code[i..].chars().next().unwrap_or(' ');
            (c.len_utf8(), c)
        });
        i += len;
        out.push(if c.is_ascii_whitespace() || c == '<' || c == '>' { ' ' } else { c });
    }
    out.trim().to_string()
}

fn number(kind: &str, index: usize) -> String {
    let mut name = kind.to_string();
    name.push_str(&index.to_string());
    name
}

struct Parser {
    markup: Markup,
    segments: Vec<Segment>,
    /// The text of the block so far.
    text: String,
    /// The tags around the current place: name in the HTML, name in the text.
    open: Vec<(String, String)>,
    blocks: bool,
    count: usize,
}

impl Parser {
    fn tag(&mut self, before: &str, name: &str, after: &str) {
        if name.is_empty() {
            return;
        }
        self.text.push_str(before);
        self.text.push_str(name);
        self.text.push_str(after);
    }

    fn name(&mut self, kind: &str) -> String {
        self.count += 1;
        number(kind, self.count - 1)
    }

    fn atom(&mut self, kind: &str, written: &str) {
        let name = self.name(kind);
        self.tag("<", &name, "/>");
        self.markup.atoms.insert(name, written.to_string());
    }

    fn fixed(&mut self, text: &str) {
        match self.segments.last_mut() {
            _ if text.is_empty() => (),
            Some(Segment::Fixed(last)) => last.push_str(text),
            _ => self.segments.push(Segment::Fixed(text.to_string())),
        }
    }

    /// Ends the text of a block. What has no letters does not need a translation.
    fn end(&mut self) {
        let text = core::mem::take(&mut self.text);
        let body = text.trim();
        let start = text.len() - text.trim_start().len();
        self.fixed(&text[..start]);
        match self.markup.content(body) {
            Content::Nothing => {
                let spaces: String = body.chars().filter(|c| c.is_whitespace()).collect();
                self.fixed(&spaces);
            }
            Content::Signs => {
                let written = self.markup.original(body);
                self.fixed(&written);
            }
            Content::Words if self.blocks => {
                let mut joined = String::with_capacity(body.len());
                for (i, line) in body.lines().enumerate() {
                    if i > 0 && !joined.ends_with(' ') {
                        joined.push(' ');
                    }
                    joined.push_str(if i > 0 { line.trim() } else { line.trim_end() });
                }
                self.segments.push(Segment::Text(joined));
            }
            Content::Words => self.segments.push(Segment::Text(body.to_string())),
        }
        self.fixed(&text[start + body.len()..]);
    }

    /// Puts something between two blocks. Tags around it end before it and start again after it.
    fn block(&mut self, written: &str) {
        let open = core::mem::take(&mut self.open);
        for (_, name) in open.iter().rev() {
            self.tag("</", name, ">");
        }
        self.end();
        self.fixed(written);
        for (_, name) in &open {
            self.tag("<", name, ">");
        }
        self.open = open;
    }

    fn close(&mut self, tag: &Found<'_>, written: &str) {
        if let Some(at) = self.open.iter().rposition(|(name, _)| *name == tag.name) {
            let inner = self.open.split_off(at);
            for (_, name) in inner.iter().rev() {
                self.tag("</", name, ">");
            }
            for (tag, name) in inner.into_iter().skip(1) {
                self.tag("<", &name, ">");
                self.open.push((tag, name));
            }
        } else if tag.name == "cite" || matches!(kind(tag), Kind::Block) {
            self.block(written);
        }
    }

    /// Reads the tag at the beginning of `rest` and returns how much of the text is done.
    fn read(&mut self, tag: Found<'_>, rest: &str) -> usize {
        let (written, after) = rest.split_at(tag.len);
        if tag.close {
            self.close(&tag, written);
            return tag.len;
        }
        let end = if tag.alone { None } else { element_end(&tag, after) };
        let whole = end.map_or(tag.len, |(_, end)| tag.len + end);
        let inside = end.map_or("", |(end, _)| &after[..end]);
        let author = tag.name == "cite" && rest[whole..].trim_start().starts_with("</");
        match kind(&tag) {
            Kind::Block => self.block(written),
            _ if author => self.block(written),
            Kind::Fixed => {
                self.block(&rest[..whole]);
                return whole;
            }
            Kind::Atom => {
                self.atom(if tag.name.ends_with("emoji") { "e" } else { "u" }, &rest[..whole]);
                return whole;
            }
            _ if tag.alone => self.atom("u", written),
            // An anchor
            _ if end.is_some() && inside.trim().is_empty() => {
                self.atom("u", &rest[..whole]);
                return whole;
            }
            Kind::Code if end.is_some() => {
                let name = self.name("code");
                self.tag("<", &name, ">");
                self.text.push_str(&code_seen(inside));
                self.tag("</", &name, ">");
                let close = after[inside.len()..whole - tag.len].to_string();
                let code = Some(inside.to_string());
                self.markup.tags.insert(name, Tag { open: written.to_string(), close, code });
                return whole;
            }
            kind => {
                let name = match kind {
                    Kind::Known(name) => name.to_string(),
                    _ => self.name("a"),
                };
                // The model cannot tell `<b>` in `<b>` apart, and it means nothing
                if self.open.iter().any(|(_, other)| *other == name) {
                    self.open.push((tag.name, String::new()));
                    return tag.len;
                }
                self.tag("<", &name, ">");
                let mut close = String::from("</");
                close.push_str(tag.written);
                close.push('>');
                let written = Tag { open: written.to_string(), close, code: None };
                self.markup.tags.entry(name.clone()).or_insert(written);
                self.open.push((tag.name, name));
            }
        }
        tag.len
    }
}

/// Reads HTML. Tags in a sentence that have no partner are left out, so every text that comes out is balanced.
pub fn parse(html: &str) -> (Vec<Segment>, Markup) {
    let mut parser = Parser {
        markup: Markup::default(),
        segments: Vec::new(),
        text: String::with_capacity(html.len()),
        open: Vec::new(),
        blocks: has_blocks(html),
        count: 0,
    };
    let mut i = 0;
    while let Some(c) = html[i..].chars().next() {
        let rest = &html[i..];
        if c == '<' {
            if let Some(tag) = find_tag(rest) {
                i += parser.read(tag, rest);
                continue;
            }
            if let Some(len) = find_comment(rest) {
                parser.block(&rest[..len]);
                i += len;
                continue;
            }
        }
        let (len, c) = if c == '&' { find_character(rest).unwrap_or((1, c)) } else { (c.len_utf8(), c) };
        i += len;
        if c == '<' && html[i..].starts_with(|c: char| c.is_ascii_alphanumeric() || c == '/') {
            parser.atom("e", "&lt;"); // It would look like a tag from here on
        } else {
            parser.text.push(c);
        }
    }
    parser.block("");
    (parser.segments, parser.markup)
}

/// Splits `<a1>`, `</a1>` or `<a1/>` at the beginning of a text into its name and whether it closes.
fn token(text: &str) -> Option<(&str, bool, usize)> {
    let end = text.bytes().take(16).position(|b| b == b'>')?;
    let inner = text.get(1..end).filter(|_| text.starts_with('<'))?;
    let name = inner.trim_start_matches('/').trim_end_matches('/');
    let good = name.starts_with(|c: char| c.is_ascii_lowercase()) && name.bytes().all(|b| b.is_ascii_alphanumeric());
    good.then_some((name, inner.starts_with('/'), end + 1))
}

enum Content {
    Nothing,
    /// Numbers, code, emoji.
    Signs,
    Words,
}

impl Markup {
    fn content(&self, text: &str) -> Content {
        let mut found = Content::Nothing;
        let mut code = false;
        let mut i = 0;
        while let Some(c) = text[i..].chars().next() {
            if let Some((name, close, len)) = token(&text[i..]) {
                code = !close && self.tags.get(name).is_some_and(|tag| tag.code.is_some());
                if code || self.atoms.contains_key(name) {
                    found = Content::Signs;
                }
                i += len;
                continue;
            }
            if c.is_alphabetic() && !code {
                return Content::Words;
            }
            if !c.is_whitespace() {
                found = Content::Signs;
            }
            i += c.len_utf8();
        }
        found
    }

    /// The HTML that a text was made of.
    fn original(&self, text: &str) -> String {
        let mut out = String::with_capacity(text.len());
        let mut i = 0;
        while let Some(c) = text[i..].chars().next() {
            let Some((name, close, len)) = token(&text[i..]) else {
                escape(c, &mut out);
                i += c.len_utf8();
                continue;
            };
            i += len;
            if let Some(atom) = self.atoms.get(name) {
                out.push_str(atom);
            } else if let Some(tag) = self.tags.get(name) {
                out.push_str(if close { &tag.close } else { &tag.open });
                if let Some(code) = tag.code.as_deref().filter(|_| !close) {
                    out.push_str(code);
                    i += text[i..].find("</").unwrap_or(0);
                }
            }
        }
        out
    }

    /// Gives the tags in one part of the text the numbers that the model knows. The last value tells if there were
    /// enough of them.
    pub fn number(&self, part: &str) -> (String, EntityMap, bool) {
        let mut map = EntityMap { html: true, ..Default::default() };
        let mut out = String::with_capacity(part.len());
        let mut names: BTreeMap<&str, Option<String>> = BTreeMap::new();
        let mut next: BTreeMap<char, usize> = BTreeMap::new();
        let mut enough = true;
        let mut i = 0;
        while i < part.len() {
            if let Some((name, close, len)) = token(&part[i..]) {
                let kind = name.trim_end_matches(|c: char| c.is_ascii_digit());
                let tag = self.tags.get(name);
                let atom = self.atoms.get(name);
                if tag.is_some() || atom.is_some() {
                    i += len;
                    let local = names.entry(name).or_insert_with(|| {
                        let limit = match (kind, name.len() > kind.len()) {
                            ("a" | "u", true) => 16,
                            ("e", _) => 32,
                            _ => return Some(kind.to_string()),
                        };
                        let slot = kind.chars().next()?;
                        let index = next.entry(slot).or_default();
                        *index += 1;
                        (*index <= limit).then(|| number(kind, *index - 1))
                    });
                    let Some(local) = local else {
                        enough = false;
                        continue;
                    };
                    out.push('<');
                    if close {
                        out.push('/');
                    }
                    out.push_str(local);
                    out.push('>');
                    if let Some(atom) = atom {
                        let mut token = String::from("<");
                        token.push_str(local);
                        token.push('>');
                        if !map.atomic.iter().any(|(known, _)| *known == token) {
                            map.atomic.push((token, atom.clone()));
                        }
                    }
                    if let Some(tag) = tag.filter(|_| !close) {
                        map.tags.push((local.clone(), tag.clone(), 0));
                    }
                    continue;
                }
            }
            let Some(c) = part[i..].chars().next() else {
                break;
            };
            out.push(c);
            i += c.len_utf8();
        }
        map.next_e = next.get(&'e').copied().unwrap_or(0).min(32);
        (out, map, enough)
    }
}

/// Notes how long the text in each pair of tags is, to know later where a forgotten tag belongs.
pub fn measure(text: &str, map: &mut EntityMap) {
    let mut open: Vec<(&str, usize, usize)> = Vec::new();
    let (mut i, mut seen, mut index) = (0, 0, 0);
    while i < text.len() {
        if let Some((name, close, len)) = token(&text[i..]) {
            i += len;
            if close {
                if let Some(at) = open.iter().rposition(|(other, ..)| *other == name) {
                    let (_, index, start) = open.remove(at);
                    if let Some(tag) = map.tags.get_mut(index) {
                        tag.2 = seen - start;
                    }
                }
            } else if map.tags.get(index).is_some_and(|tag| tag.0 == name) {
                open.push((name, index, seen));
                index += 1;
            } else {
                seen += 1;
            }
            continue;
        }
        seen += 1;
        i += text[i..].chars().next().map_or(1, char::len_utf8);
    }
    map.chars = seen;
}

#[derive(Debug, Clone)]
struct Span<'a> {
    name: &'a str,
    start: usize,
    end: usize,
    tag: Option<&'a Tag>,
}

fn unspaced(c: char) -> bool {
    matches!(c as u32, 0x0E00..=0x0EFF | 0x1000..=0x109F | 0x1780..=0x17FF | 0x2E80..=0xD7AF | 0xF900..=0xFAFF | 0x20000..)
}

/// The letters of a text and the slots in it, each as (start, end, character).
fn letters(text: &str) -> Vec<(usize, usize, char)> {
    let mut out = Vec::with_capacity(text.len());
    let mut i = 0;
    while let Some(c) = text[i..].chars().next() {
        let (len, c) = match token(&text[i..]) {
            Some(("nl", _, len)) => (len, '\n'),
            Some((_, _, len)) => (len, '\u{FFFC}'),
            None => (c.len_utf8(), c),
        };
        out.push((i, i + len, c));
        i += len;
    }
    out
}

/// Where a pair ends that is about `count` letters long and starts at `from`: at the end of a word.
fn end_after(letters: &[(usize, usize, char)], from: usize, count: usize) -> usize {
    let mut left = count.max(1);
    let mut end = from;
    for &(start, stop, c) in letters {
        if start < from || (end == from && c.is_whitespace()) {
            continue;
        }
        if left == 0 && (unspaced(c) || !c.is_alphanumeric()) {
            break;
        }
        end = stop;
        left = left.saturating_sub(1);
    }
    end
}

/// Where a pair starts that is about `count` letters long and ends at `to`: at the beginning of a word.
fn start_before(letters: &[(usize, usize, char)], to: usize, count: usize) -> usize {
    let mut left = count.max(1);
    let mut begin = to;
    for &(start, stop, c) in letters.iter().rev() {
        if stop > to || (begin == to && c.is_whitespace()) {
            continue;
        }
        if left == 0 && (unspaced(c) || !c.is_alphanumeric()) {
            break;
        }
        begin = start;
        left = left.saturating_sub(1);
    }
    begin
}

/// Pairs up the tags that the model wrote, and finds a place for those it forgot.
fn pair<'a>(events: &[(usize, bool, &'a str)], plain: &str, map: &EntityMap, done: bool) -> Vec<Span<'a>> {
    let mut spans: Vec<Span<'a>> = Vec::new();
    let mut open: Vec<(&'a str, usize)> = Vec::new();
    let mut alone: Vec<(usize, bool, &'a str)> = Vec::new();
    for &(at, close, name) in events {
        if !close {
            open.push((name, at));
        } else if let Some(i) = open.iter().rposition(|(other, _)| *other == name) {
            spans.push(Span { name, start: open.remove(i).1, end: at, tag: None });
        } else {
            alone.push((at, true, name));
        }
    }
    alone.extend(open.iter().map(|&(name, at)| (at, false, name)));
    if alone.is_empty() {
        return spans;
    }
    let letters = letters(plain);
    for (at, close, name) in alone {
        let found = spans.iter().filter(|span| span.name == name).count();
        let Some((_, _, size)) = map.tags.iter().filter(|tag| tag.0 == name).nth(found) else {
            continue;
        };
        let size = size * letters.len() / map.chars.max(1);
        let around = spans.iter().filter(|span| {
            if close {
                span.start < at && at <= span.end
            } else {
                span.start <= at && at < span.end
            }
        });
        let around = around.min_by_key(|span| span.end - span.start);
        let (start, end) = if close {
            (start_before(&letters, at, size).max(around.map_or(0, |span| span.start)), at)
        } else if done {
            (at, end_after(&letters, at, size).min(around.map_or(plain.len(), |span| span.end)))
        } else {
            (at, plain.len())
        };
        spans.push(Span { name, start, end, tag: None });
    }
    spans
}

/// Turns what the model wrote back into HTML. While it still writes, `done` is false.
pub fn restore(raw: &str, map: &EntityMap, done: bool) -> String {
    let mut plain = String::with_capacity(raw.len());
    let mut events = Vec::new();
    let mut i = 0;
    while let Some(c) = raw[i..].chars().next() {
        if let Some((name, close, len)) = token(&raw[i..]) {
            let text = &raw[i..i + len];
            let kind = name.trim_end_matches(|c: char| c.is_ascii_digit());
            if map.tags.iter().any(|tag| tag.0 == name) {
                events.push((plain.len(), close, name));
            } else if text == NL_TOKEN || map.atomic.iter().any(|(known, _)| known == text) {
                plain.push_str(text);
            } else if !matches!(
                kind,
                "a" | "b" | "e" | "i" | "p" | "s" | "u" | "code" | "pre" | "spoiler" | "bqe" | "blockquote"
            ) {
                plain.push(c);
                i += c.len_utf8();
                continue;
            } // Everything else was made up
            i += len;
            continue;
        }
        plain.push(c);
        i += c.len_utf8();
    }

    let mut spans = pair(&events, &plain, map, done);
    for span in &mut spans {
        let text = &plain[span.start..span.end];
        span.start += text.len() - text.trim_start().len();
        span.end = span.start + text.trim().len();
        span.tag = map.tags.iter().find(|tag| tag.0 == span.name).map(|tag| &tag.1);
    }
    spans.retain(|span| span.start < span.end);
    place_code(&mut spans, &plain, map);
    spans.sort_by(|a, b| a.start.cmp(&b.start).then(b.end.cmp(&a.end)));

    write(&plain, &spans, map)
}

/// Finds out which code belongs where, and moves other tags out of it.
fn place_code<'a>(spans: &mut Vec<Span<'a>>, plain: &str, map: &'a EntityMap) {
    let mut left: Vec<(&str, &Tag)> =
        map.tags.iter().filter(|t| t.1.code.is_some()).map(|t| (t.0.as_str(), &t.1)).collect();
    if left.is_empty() {
        return;
    }
    let mut codes: Vec<Span<'a>> = Vec::new();
    spans.retain(|span| {
        let code = span.tag.is_some_and(|tag| tag.code.is_some());
        if code && !codes.iter().any(|other| span.start < other.end && other.start < span.end) {
            codes.push(span.clone());
        }
        !code
    });
    codes.sort_by_key(|span| span.start);
    for span in codes.iter_mut() {
        span.tag = None;
    }
    // The same code first, then one that begins the same, then the next one
    for round in 0..3 {
        for span in codes.iter_mut().filter(|span| span.tag.is_none()) {
            let text = &plain[span.start..span.end];
            let found = left.iter().position(|&(name, tag)| {
                let seen = code_seen(tag.code.as_deref().unwrap_or_default());
                name == span.name && (round == 2 || text == seen || (round == 1 && text.starts_with(&seen)))
            });
            if let Some(at) = found {
                span.tag = Some(left.remove(at).1);
            }
        }
    }
    codes.retain(|span| span.tag.is_some());
    // Sometimes the model ends the code much too late. What follows it is a part of the translation then.
    for span in codes.iter_mut() {
        let code = span.tag.and_then(|tag| tag.code.as_deref()).unwrap_or_default();
        let size = code_seen(code).chars().count();
        if plain[span.start..span.end].chars().count() > size * 2 + 8 {
            span.end = end_after(&letters(plain), span.start, size).min(span.end);
        }
    }
    for code in &codes {
        for span in spans.iter_mut() {
            if code.start < span.start && span.start < code.end {
                span.start = code.end;
            }
            if code.start < span.end && span.end < code.end {
                span.end = code.end;
            }
        }
    }
    spans.retain(|span| span.start < span.end);
    spans.extend(codes);
}

/// Writes the text with its tags. Where two pairs cross, the inner one ends and starts again.
fn write(plain: &str, spans: &[Span<'_>], map: &EntityMap) -> String {
    let mut out = String::with_capacity(plain.len() + 32);
    let mut stack: Vec<&Span<'_>> = Vec::new();
    let mut next = spans.iter().peekable();
    let mut i = 0;
    loop {
        if let Some(first) = stack.iter().position(|span| span.end <= i) {
            let closed = stack.split_off(first);
            for span in closed.iter().rev() {
                out.push_str(span.tag.map_or("", |tag| &tag.close));
            }
            for span in closed.into_iter().filter(|span| span.end > i) {
                out.push_str(span.tag.map_or("", |tag| &tag.open));
                stack.push(span);
            }
        }
        let mut jump = None;
        while let Some(span) = next.next_if(|span| span.start <= i) {
            let Some(tag) = span.tag else { continue };
            out.push_str(&tag.open);
            if let Some(code) = &tag.code {
                out.push_str(code);
                out.push_str(&tag.close);
                jump = Some(span.end);
                break;
            }
            stack.push(span);
        }
        if let Some(end) = jump {
            i = end;
            continue;
        }
        let Some(c) = plain[i..].chars().next() else {
            break;
        };
        if let Some((_, _, len)) = token(&plain[i..]) {
            let text = &plain[i..i + len];
            if text == NL_TOKEN {
                out.push('\n');
                i += len;
                continue;
            }
            if let Some((_, atom)) = map.atomic.iter().find(|(known, _)| known == text) {
                out.push_str(atom);
                i += len;
                continue;
            }
        }
        escape(c, &mut out);
        i += c.len_utf8();
    }
    out
}

/// What the model reads for a text, for tests.
#[cfg(test)]
pub(crate) fn encode(text: &str, is_html: bool) -> (String, EntityMap) {
    if !is_html {
        return crate::tg_html::encode_for_model(text, EntityMap::default());
    }
    let (segments, markup) = parse(text);
    let first = segments.iter().find_map(|s| if let Segment::Text(text) = s { Some(text) } else { None }).unwrap();
    let (numbered, map, _) = markup.number(first);
    let (encoded, mut map) = crate::tg_html::encode_for_model(&numbered, map);
    measure(&encoded, &mut map);
    (encoded, map)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn number_all(html: &str) -> (String, EntityMap) {
        let (segments, markup) = parse(html);
        assert_eq!(segments.len(), 1, "{html}");
        let Segment::Text(text) = &segments[0] else { panic!("{html}") };
        let (text, mut map, enough) = markup.number(text);
        assert!(enough);
        measure(&text, &mut map);
        (text, map)
    }

    fn check(html: &str, model: &str, from_model: &str, back: &str) {
        let (text, map) = number_all(html);
        assert_eq!(text, model);
        assert_eq!(restore(from_model, &map, true), back, "{from_model}");
    }

    #[test]
    fn any_html_becomes_tags_of_the_model() {
        for (html, model) in [
            ("<strong>a</strong> <em>b</em> <ins>c</ins> <DEL>d</DEL>", "<b>a</b> <i>b</i> <u>c</u> <s>d</s>"),
            ("<tg-spoiler>a</tg-spoiler>", "<spoiler>a</spoiler>"),
            (r#"<span class="tg-spoiler">a</span>"#, "<spoiler>a</spoiler>"),
            (r#"<a href='x>y'>a</a> <a href="z">b</a>"#, "<a0>a</a0> <a1>b</a1>"),
            (r#"<a href="1" /> a <tg-emoji emoji-id="5">x</tg-emoji>"#, "<u0> a <e0>"),
            (r#"<a name="top"></a>a <tg-math>x<y</tg-math>"#, "<u0>a <u1>"),
            (r#"<img src="tg://emoji?id=5" alt="x"/> a"#, "<u0> a"),
            ("H<sub>2</sub>O, <mark>a</mark>", "H<a0>2</a0>O, <a1>a</a1>"),
            (r#"<tg-time unix="1" format="t">at noon</tg-time>"#, "<a0>at noon</a0>"),
        ] {
            let (text, map) = number_all(html);
            assert_eq!(text, model);
            assert_eq!(restore(&text, &map, true), html);
        }
        let (text, map) = number_all("3 &lt; 5 &amp;&amp; 7 &#62; 2 &quot;&#x41;&quot; &lt;b&gt; a < b & c");
        assert_eq!(text, r#"3 < 5 && 7 > 2 "A" <e0>b> a < b & c"#);
        assert_eq!(restore(&text, &map, true), r#"3 &lt; 5 &amp;&amp; 7 &gt; 2 "A" &lt;b&gt; a &lt; b &amp; c"#);
    }

    #[test]
    fn forgotten_tags_find_their_place() {
        let html = "one <b>two three</b> four";
        let model = "one <b>two three</b> four";
        check(html, model, "eins <b>zwei drei</b> vier", "eins <b>zwei drei</b> vier");
        check(html, model, "eins <b>zwei drei vier", "eins <b>zwei drei</b> vier");
        check(html, model, "eins zwei drei</b> vier", "eins <b>zwei drei</b> vier");
        check(html, model, "eins <b></b> zwei", "eins  zwei");
        check(html, model, "eins<b> zwei </b>vier", "eins <b>zwei</b> vier");
        check(html, model, "eins <b><b>zwei</b> vier", "eins <b>zwei</b> vier");
        check(html, model, "eins <i>zwei</i> <a3>vier<e7>", "eins zwei vier");
        check(html, model, "eins <b>二三四", "eins <b>二三四</b>");
        let (_, map) = number_all(html);
        assert_eq!(restore("eins <b>zwei dr", &map, false), "eins <b>zwei dr</b>");
    }

    #[test]
    fn crossed_tags_are_untangled() {
        let html = "<b>one <i>two</i></b> <u>three</u>";
        check(html, html, "<b>one <i>two</b> three</i> <u>four</u>", "<b>one <i>two</i></b><i> three</i> <u>four</u>");
        check(html, html, "<b><i>one</b></i>", "<b><i>one</i></b>");
    }

    #[test]
    fn code_stays_as_it_is() {
        let html = "Run <code>pip install &lt;x&gt;</code> or <code>uv add</code> now";
        let model = "Run <code>pip install  x</code> or <code>uv add</code> now";
        let (text, map) = number_all(html);
        assert_eq!(text, model);
        let swapped = "Jetzt <code>uv add</code> oder <code>Pip installieren</code>";
        assert_eq!(restore(swapped, &map, true), "Jetzt <code>uv add</code> oder <code>pip install &lt;x&gt;</code>");
        let late = "Jetzt <code>uv add oder auch etwas ganz anderes, das kein Code ist</code>";
        assert_eq!(
            restore(late, &map, true),
            "Jetzt <code>uv add</code> oder auch etwas ganz anderes, das kein Code ist"
        );
        let crossed = "Jetzt <code>uv add oder</code> das <code>Pip</code> und <code>mehr</code>";
        assert_eq!(restore(crossed, &map, true).matches("<code>").count(), 2);
    }

    /// Every text in square brackets, the rest as it is.
    fn blocks(html: &str) -> String {
        let (segments, markup) = parse(html);
        let mut out = String::new();
        for segment in &segments {
            match segment {
                Segment::Text(text) => {
                    let text = markup.original(text);
                    out.extend(["[", text.as_str(), "]"]);
                }
                Segment::Fixed(text) => out.push_str(text),
            }
        }
        out
    }

    #[test]
    fn blocks_stay_outside() {
        for (html, expected) in [
            ("Look:\n<pre>a  b</pre>\nNice", "[Look:]\n<pre>a  b</pre>\n[Nice]"),
            ("<b>Look <pre>a</pre> there</b>", "[<b>Look </b>]<pre>a</pre>[<b> there</b>]"),
            ("a\nb <blockquote expandable>c\nd</blockquote>", "[a\nb] <blockquote expandable>[c\nd]</blockquote>"),
            ("<p>a\n   b <i>c</i></p>\n<hr/>", "<p>[a b <i>c</i>]</p>\n<hr/>"),
            ("<b>a<br>b</b>", "[<b>a</b>]<br>[<b>b</b>]"),
            ("<b><ul><li>a</li></ul></b>", "<ul><li>[<b>a</b>]</li></ul>"),
            (
                "<table bordered><tr><th>a</th><td align=\"right\">42</td><td><code>x</code> <b>7</b></td></tr></table>",
                "<table bordered><tr><th>[a]</th><td align=\"right\">42</td><td><code>x</code> <b>7</b></td></tr></table>",
            ),
            (
                "<ol start=\"3\" reversed><li><input type=\"checkbox\" checked>a</li></ol>",
                "<ol start=\"3\" reversed><li><input type=\"checkbox\" checked>[a]</li></ol>",
            ),
            (
                "<figure><img src=\"x\" tg-spoiler/><figcaption>a<cite>b</cite></figcaption></figure>",
                "<figure><img src=\"x\" tg-spoiler/><figcaption>[a]<cite>[b]</cite></figcaption></figure>",
            ),
            ("<details open><summary>a</summary>b</details>", "<details open><summary>[a]</summary>[b]</details>"),
            (
                "<p>a: <tg-button type=\"url\">b</tg-button>\n</p><tg-math-block>E = m</tg-math-block>",
                "<p>[a:] <tg-button type=\"url\">[b]</tg-button>\n</p><tg-math-block>E = m</tg-math-block>",
            ),
            ("<!DOCTYPE html><style>a > b</style><!-- c --> a &eacute; <video src=\"x\"></video>", "<!DOCTYPE html><style>a > b</style><!-- c --> [a é] <video src=\"x\"></video>"),
            ("As <cite>a</cite> says", "[As <cite>a</cite> says]"),
            ("<b>a <b>b</b> c</b>", "[<b>a b c</b>]"),
            ("a</b> <i>b", "[a <i>b</i>]"),
            ("<b>a <i>b</b> c</i>", "[<b>a <i>b</i></b><i> c</i>]"),
            ("12:30 👍", "12:30 👍"),
        ] {
            assert_eq!(blocks(html), expected);
        }
    }

    /// The parts of tags in every order: whatever the model writes, the result is balanced.
    #[test]
    fn the_result_is_always_well_formed() {
        let html = r#"<b>one <i>two</i></b> <a href="x">three <code>four</code></a> <tg-spoiler>five</tg-spoiler>"#;
        let (_, map) = number_all(html);
        let pieces = [
            "<b>",
            "</b>",
            "<i>",
            "</i>",
            "<a0>",
            "</a0>",
            "<code>",
            "</code>",
            "<spoiler>",
            "</spoiler>",
            "<u>",
            " ",
            "x",
            "zwei drei",
            "<",
            "&",
            "<nl>",
            "四",
            ".",
        ];
        let mut seed = 1u32;
        for _ in 0..200_000 {
            let mut raw = String::new();
            for _ in 0..12 {
                seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                raw.push_str(pieces[(seed >> 16) as usize % pieces.len()]);
            }
            for done in [true, false] {
                let out = restore(&raw, &map, done);
                let mut open = Vec::new();
                let mut i = 0;
                while i < out.len() {
                    if let Some(tag) = find_tag(&out[i..]) {
                        if tag.close {
                            assert_eq!(open.pop(), Some(tag.name), "{raw} -> {out}");
                        } else {
                            open.push(tag.name);
                        }
                        i += tag.len;
                        continue;
                    }
                    assert_ne!(out.as_bytes()[i], b'<', "{raw} -> {out}");
                    i += out[i..].chars().next().unwrap().len_utf8();
                }
                assert!(open.is_empty(), "{raw} -> {out}");
            }
        }
    }
}
