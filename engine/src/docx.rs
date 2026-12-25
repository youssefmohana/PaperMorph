//! Reads a Word file directly from its XML. Written apart from the Python reader on purpose: a fault in one is not a fault in the other.
use crate::doc::{squeeze, Block, Doc, Kind, CLOSE, OPEN};
use crate::{hash, zip::Zip};
use std::{collections::HashMap, fs, path::Path};

enum Event<'a> {
    Start(&'a str, &'a str, bool),
    End(&'a str),
    Text(&'a str),
}

struct Xml<'a>(&'a str);

impl<'a> Iterator for Xml<'a> {
    type Item = Event<'a>;

    fn next(&mut self) -> Option<Event<'a>> {
        loop {
            if self.0.is_empty() {
                return None;
            }
            let Some(rest) = self.0.strip_prefix('<') else {
                let (text, rest) = self.0.split_at(self.0.find('<').unwrap_or(self.0.len()));
                self.0 = rest;
                return Some(Event::Text(text));
            };
            if let Some(comment) = rest.strip_prefix("!--") {
                self.0 = &comment[comment.find("-->")? + 3..];
                continue;
            }
            let end = tag_end(rest)?;
            let tag = &rest[..end];
            self.0 = &rest[end + 1..];
            if tag.starts_with(['?', '!']) {
                continue;
            }
            if let Some(name) = tag.strip_prefix('/') {
                return Some(Event::End(name.trim()));
            }
            let (tag, alone) = tag.strip_suffix('/').map_or((tag, false), |t| (t, true));
            let (name, attrs) = tag.split_at(tag.find(char::is_whitespace).unwrap_or(tag.len()));
            return Some(Event::Start(name, attrs, alone));
        }
    }
}

/// '>' may stand inside an attribute.
fn tag_end(s: &str) -> Option<usize> {
    let mut quote = None;
    s.char_indices().find_map(|(i, c)| match (quote, c) {
        (None, '>') => Some(i),
        (None, '"' | '\'') => {
            quote = Some(c);
            None
        }
        (Some(q), c) if c == q => {
            quote = None;
            None
        }
        _ => None,
    })
}

fn attr<'a>(attrs: &'a str, name: &str) -> Option<&'a str> {
    let at = attrs.match_indices(name).find(|(i, _)| attrs[..*i].ends_with(char::is_whitespace) && attrs[i + name.len()..].starts_with(['=', ' ']))?.0;
    let value = attrs[at + name.len()..].trim_start_matches(['=', ' ']);
    let quote = value.chars().next()?;
    value[1..].split(quote).next()
}

fn unescape(s: &str) -> String {
    if !s.contains('&') {
        return s.to_string();
    }
    let mut out = String::new();
    let mut rest = s;
    while let Some(i) = rest.find('&') {
        out.push_str(&rest[..i]);
        let end = rest[i..].find(';').map_or(rest.len(), |e| i + e);
        let name = &rest[i + 1..end];
        let number = name.strip_prefix("#x").map(|h| u32::from_str_radix(h, 16)).or_else(|| name.strip_prefix('#').map(str::parse));
        match (name, number) {
            ("amp", _) => out.push('&'),
            ("lt", _) => out.push('<'),
            ("gt", _) => out.push('>'),
            ("quot", _) => out.push('"'),
            ("apos", _) => out.push('\''),
            (_, Some(Ok(n))) => out.extend(char::from_u32(n)),
            _ => out.push_str(&rest[i..(end + 1).min(rest.len())]),
        }
        rest = rest.get(end + 1..).unwrap_or("");
    }
    out + rest
}

#[derive(Default)]
struct Para {
    text: String,
    style: String,
}

#[derive(Default)]
struct Walker {
    paras: Vec<Para>,             // open paragraphs; a text box puts one inside another
    done: Vec<(Kind, String, String)>, // kind, style, text
    cells: usize,                 // open table cells
    notes_called: Vec<String>,
    skip: usize,                  // inside deleted text or a second copy of a text box
    math: usize,
    formula: String,
    in_text: bool,
}

const SKIP: [&str; 5] = ["w:del", "w:moveFrom", "mc:Fallback", "w:rPrChange", "w:pPrChange"];

impl Walker {
    fn run(mut self, xml: &str) -> Self {
        for event in Xml(xml) {
            match event {
                Event::Start(name, _, false) if SKIP.contains(&name) => self.skip += 1,
                Event::End(name) if SKIP.contains(&name) => self.skip = self.skip.saturating_sub(1),
                _ if self.skip > 0 => {}
                Event::Start(name, attrs, alone) => {
                    self.start(name, attrs);
                    if alone {
                        self.end(name);
                    }
                }
                Event::End(name) => self.end(name),
                Event::Text(text) if self.in_text => self.push(&unescape(text)),
                Event::Text(_) => {}
            }
        }
        self
    }

    fn push(&mut self, s: &str) {
        if self.math > 0 {
            self.formula.push_str(s);
        } else if let Some(p) = self.paras.last_mut() {
            p.text.push_str(s);
        }
    }

    fn start(&mut self, name: &str, attrs: &str) {
        match name {
            "w:p" => self.paras.push(Para::default()),
            "w:pStyle" => {
                if let (Some(p), Some(v)) = (self.paras.last_mut(), attr(attrs, "w:val")) {
                    p.style = v.to_string();
                }
            }
            "w:t" | "m:t" => self.in_text = true,
            "w:tab" | "w:br" | "w:cr" => self.push(" "),
            "w:noBreakHyphen" => self.push("-"),
            "w:sym" => self.push(" "),
            "m:oMath" => self.math += 1,
            "m:f" => self.push("("),
            "m:den" => self.push(")/("),
            "m:sup" => self.push("^{"),
            "m:sub" => self.push("_{"),
            "m:rad" => self.push("√("),
            "m:chr" | "m:begChr" | "m:endChr" => self.push(&unescape(attr(attrs, "m:val").unwrap_or(""))),
            "w:footnoteReference" | "w:endnoteReference" => {
                if let Some(id) = attr(attrs, "w:id") {
                    self.notes_called.push(format!("{}{id}", &name[2..3]));
                    self.push(&format!("{OPEN}note{CLOSE}"));
                }
            }
            "w:tc" => self.cells += 1,
            _ => {}
        }
    }

    fn end(&mut self, name: &str) {
        match name {
            "w:t" | "m:t" => self.in_text = false,
            "m:f" | "m:rad" => self.push(")"),
            "m:sup" | "m:sub" => self.push("}"),
            "m:oMath" => {
                self.math = self.math.saturating_sub(1);
                if self.math == 0 {
                    let formula = std::mem::take(&mut self.formula);
                    self.push(&format!("{OPEN}{formula}{CLOSE}"));
                }
            }
            "w:p" => self.end_paragraph(),
            "w:tc" => self.cells = self.cells.saturating_sub(1),
            _ => {}
        }
    }

    fn end_paragraph(&mut self) {
        let Some(p) = self.paras.pop() else { return };
        let text = squeeze(&p.text);
        if text.is_empty() {
            return;
        }
        let style = p.style.to_lowercase();
        let kind = match style.as_str() {
            _ if self.cells > 0 => Kind::Cell,
            s if s.contains("heading") || s.starts_with("berschrift") => Kind::Heading,
            s if s.contains("caption") => Kind::Caption,
            _ => Kind::Text,
        };
        self.done.push((kind, style, text));
    }
}

fn notes(zip: &Zip, part: &str, tag: &str, mark: char) -> Result<HashMap<String, Vec<String>>, String> {
    let mut out = HashMap::new();
    let Some(xml) = zip.read(&format!("word/{part}.xml")) else { return Ok(out) };
    let xml = String::from_utf8_lossy(&xml?).into_owned();
    for piece in xml.split(&format!("<{tag} ")).skip(1) {
        let id = attr(&format!(" {}", &piece[..tag_end(piece).unwrap_or(0)]), "w:id").unwrap_or("").to_string();
        let walked = Walker::default().run(&piece[tag_end(piece).map_or(0, |e| e + 1)..]);
        out.insert(format!("{mark}{id}"), walked.done.into_iter().map(|d| d.2).collect());
    }
    Ok(out)
}

pub fn is_reference_heading(text: &str) -> bool {
    let word = text.trim_matches(|c: char| !c.is_alphabetic()).to_lowercase();
    ["references", "bibliography", "literature", "works cited", "literature cited", "reference list", "cited references"].contains(&word.as_str())
}

pub fn read(path: &Path) -> Result<Doc, String> {
    let zip = Zip::open(fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?)?;
    let xml = zip.read("word/document.xml").ok_or("no Word document inside this file")??;
    let walked = Walker::default().run(&String::from_utf8_lossy(&xml));
    let mut texts = notes(&zip, "footnotes", "w:footnote", 'f')?;
    texts.extend(notes(&zip, "endnotes", "w:endnote", 'e')?);

    let mut doc = Doc::default();
    let (mut in_refs, mut entry_style) = (false, None);
    for (kind, style, text) in walked.done {
        if is_reference_heading(&text) {
            in_refs = true;
        } else if in_refs && kind != Kind::Heading && kind != Kind::Cell && *entry_style.get_or_insert(style.clone()) == style {
            continue; // every template prints the list in its own style; check_parts.py compares the entries
        } else {
            in_refs = in_refs && kind == Kind::Cell;
            doc.blocks.push(Block { kind, text });
        }
    }
    for id in walked.notes_called {
        doc.blocks.extend(texts.remove(&id).unwrap_or_default().into_iter().map(|text| Block { kind: Kind::Note, text }));
    }
    for name in zip.names().filter(|n| n.starts_with("word/media/") && !n.ends_with('/')) {
        if let Some(Ok(data)) = zip.read(name) {
            doc.images.push((name.trim_start_matches("word/media/").to_string(), hash::sha256(&data)));
        }
    }
    Ok(doc)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deleted_text_and_second_copies_do_not_count() {
        let xml = "<w:p><w:pPr><w:pStyle w:val=\"Heading1\"/></w:pPr><w:r><w:t>Quiet &amp; calm</w:t></w:r></w:p><w:p><w:del><w:r><w:delText>old</w:delText><w:t>x</w:t></w:r></w:del><w:r><w:t xml:space=\"preserve\">New </w:t></w:r><m:oMath><m:r><m:t>a&lt;b</m:t></m:r></m:oMath></w:p>";
        let done = Walker::default().run(xml).done;
        assert_eq!((done[0].0, done[0].2.as_str()), (Kind::Heading, "Quiet & calm"));
        assert_eq!(done[1].2, "New ⟦a<b⟧");
    }

    #[test]
    fn cells_are_told_from_text() {
        let done = Walker::default().run("<w:tbl><w:tr><w:tc><w:p><w:r><w:t>4.5</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p><w:r><w:t>End</w:t></w:r></w:p>").done;
        assert_eq!((done[0].0, done[1].0), (Kind::Cell, Kind::Text));
    }
}
