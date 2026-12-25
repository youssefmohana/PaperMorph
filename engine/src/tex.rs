//! Reads a LaTeX project down to the words it prints. Coarse on purpose, and written apart from the Python reader: it is the second witness.
use crate::doc::{squeeze, Block, Doc, Kind, CLOSE, OPEN};
use crate::hash;
use std::{collections::HashMap, fs, path::{Path, PathBuf}};

/// Commands whose arguments are not printed: name, number of { } to drop.
const SILENT: [(&str, usize); 48] = [
    ("label", 1), ("nocite", 1), ("bibliography", 1), ("bibliographystyle", 1), ("addbibresource", 1), ("usepackage", 1), ("RequirePackage", 1), ("documentclass", 1), ("vspace", 1), ("hspace", 1),
    ("setlength", 2), ("addtolength", 2), ("newcommand", 2), ("renewcommand", 2), ("providecommand", 2), ("newenvironment", 3), ("newtheorem", 2), ("definecolor", 3), ("textcolor", 1), ("color", 1),
    ("multicolumn", 2), ("multirow", 2), ("cmidrule", 1), ("cline", 1), ("cellcolor", 1), ("rowcolor", 1), ("pagestyle", 1), ("thispagestyle", 1), ("counterwithin", 2), ("setcounter", 2),
    ("addtocounter", 2), ("orcidID", 1), ("orcid", 1), ("titlerunning", 1), ("authorrunning", 1), ("markboth", 2), ("markright", 1), ("inst", 1), ("graphicspath", 1), ("captionsetup", 1),
    ("hypersetup", 1), ("href", 1), ("fontsize", 2), ("rule", 2), ("hyphenation", 1), ("shorttitle", 1), ("shortauthors", 1), ("raisebox", 1),
];
const MATH: [&str; 9] = ["equation", "align", "gather", "multline", "eqnarray", "displaymath", "math", "flalign", "alignat"];
/// Environments with arguments of their own after the name.
const SPECS: [(&str, usize); 12] = [("tabular", 1), ("tabular*", 2), ("tabularx", 2), ("tabulary", 2), ("longtable", 1), ("array", 1), ("minipage", 1), ("subfigure", 1), ("subtable", 1), ("wrapfigure", 2), ("multicols", 1), ("adjustbox", 1)];
const FRONT: [&str; 14] = ["title", "subtitle", "author", "institute", "affiliation", "affil", "address", "email", "keywords", "abstract", "thanks", "ead", "date", "Keywords"];
const HEADINGS: [&str; 6] = ["part", "chapter", "section", "subsection", "subsubsection", "paragraph"];
const MAX_DEPTH: usize = 12;

pub fn read(path: &Path) -> Result<Doc, String> {
    let folder = path.parent().unwrap_or(Path::new("."));
    let mut notes = Vec::new();
    let source = expand(path, folder, 0, &mut notes)?;
    let (head, body) = source.split_once("\\begin{document}").unwrap_or(("", &source));
    let body = body.split("\\end{document}").next().unwrap_or(body);
    let mut reader = Reader { doc: Doc { notes, ..Doc::default() }, folder: folder.to_path_buf(), line: String::new(), kind: Kind::Text, notes: Vec::new(), own: Own::collect(&source), depth: 0 };
    for part in front_matter(head) {
        reader.text(&part);
        reader.flush();
    }
    reader.text(body);
    reader.flush();
    for note in std::mem::take(&mut reader.notes) {
        reader.kind = Kind::Note;
        reader.text(&note);
        reader.kind = Kind::Note;
        reader.flush();
    }
    Ok(reader.doc)
}

fn expand(path: &Path, folder: &Path, depth: usize, notes: &mut Vec<String>) -> Result<String, String> {
    let bytes = fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let text = without_comments(&String::from_utf8_lossy(&bytes));
    let (mut out, mut rest) = (String::with_capacity(text.len()), text.as_str());
    while let Some(i) = rest.find("\\in") {
        out.push_str(&rest[..i]);
        rest = &rest[i..];
        let found = ["\\input{", "\\include{"].iter().find(|c| rest.starts_with(**c)).and_then(|c| rest[c.len()..].split_once('}'));
        let Some((name, after)) = found else {
            out.push_str("\\in");
            rest = &rest[3..];
            continue;
        };
        let plain = folder.join(name.trim());
        let file = [PathBuf::from(format!("{}.tex", plain.display())), plain].into_iter().find(|p| p.is_file());
        match file {
            Some(f) if depth < MAX_DEPTH => out.push_str(&expand(&f, folder, depth + 1, notes)?),
            _ => notes.push(format!("not found: \\input{{{name}}}")),
        }
        rest = after;
    }
    Ok(out + rest)
}

fn without_comments(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for line in text.lines() {
        let cut = line.match_indices('%').map(|m| m.0).find(|&i| line[..i].chars().rev().take_while(|c| *c == '\\').count() % 2 == 0);
        match cut {
            Some(i) => out.push_str(line[..i].trim_start()), // a comment eats the end of its line
            None => {
                out.push_str(line);
                out.push('\n');
            }
        }
    }
    out
}

fn front_matter(head: &str) -> Vec<String> {
    let mut out = Vec::new();
    for (i, _) in head.match_indices('\\') {
        let name: String = head[i + 1..].chars().take_while(|c| c.is_ascii_alphabetic()).collect();
        let (_, at) = options(head, i + 1 + name.len());
        if FRONT.contains(&name.as_str()) {
            out.extend(group(head, at).map(|g| g.0.to_string()));
        }
    }
    out
}

/// The text inside { } at `at` (after spaces) and the place behind it.
fn group(s: &str, at: usize) -> Option<(&str, usize)> {
    let start = at + s[at..].len() - s[at..].trim_start().len();
    if !s[start..].starts_with('{') {
        return None;
    }
    let (mut depth, mut escaped) = (0, false);
    for (i, c) in s[start..].char_indices() {
        match c {
            _ if escaped => escaped = false,
            '\\' => escaped = true,
            '{' => depth += 1,
            '}' => {
                depth -= 1;
                if depth == 0 {
                    return Some((&s[start + 1..start + i], start + i + 1));
                }
            }
            _ => {}
        }
    }
    None
}

/// Optional arguments [..] at `at`, and the place behind them.
fn options(s: &str, mut at: usize) -> (Vec<&str>, usize) {
    let mut out = Vec::new();
    while s[at..].starts_with('[') {
        let Some(end) = s[at..].find(']') else { break };
        out.push(&s[at + 1..at + end]);
        at += end + 1;
    }
    (out, at)
}

/// What the author defined: short commands and names of theorems.
#[derive(Default)]
struct Own {
    commands: Vec<(String, usize, String)>, // name, number of arguments, text
    theorems: Vec<(String, String)>,
    labels: HashMap<String, String>, // label -> the word \\autoref prints before its number
}

impl Own {
    fn collect(source: &str) -> Own {
        let mut own = Own::default();
        for start in ["\\newcommand", "\\renewcommand", "\\providecommand", "\\DeclareRobustCommand"] {
            for (i, _) in source.match_indices(start) {
                own.commands.extend(Self::command(source, i + start.len()));
            }
        }
        for (i, _) in source.match_indices("\\def\\") {
            let name: String = source[i + 5..].chars().take_while(|c| c.is_ascii_alphabetic()).collect();
            if let Some((body, _)) = group(source, i + 5 + name.len()).filter(|_| source[i + 5 + name.len()..].starts_with('{')) {
                own.commands.push((name, 0, body.to_string()));
            }
        }
        for (i, _) in source.match_indices("\\newtheorem") {
            let at = i + 11 + source[i + 11..].starts_with('*') as usize;
            let Some((name, after)) = group(source, at) else { continue };
            if let Some((title, _)) = group(source, options(source, after).1) {
                own.theorems.push((name.to_string(), title.to_string()));
            }
        }
        own.labels = own.label_words(source);
        own
    }

    fn label_words(&self, source: &str) -> HashMap<String, String> {
        let (mut out, mut open): (HashMap<String, String>, Vec<String>) = (HashMap::new(), Vec::new());
        for (i, _) in source.match_indices('\\') {
            let rest = &source[i + 1..];
            if rest.starts_with("begin{") {
                open.extend(group(source, i + 6).map(|g| g.0.trim_end_matches('*').to_string()));
            } else if rest.starts_with("end{") {
                open.pop();
            } else if rest.starts_with("label{") {
                let word = open.iter().rev().find_map(|env| match env.as_str() {
                    e if e.contains("figure") => Some("Figure"),
                    e if e.contains("table") => Some("Table"),
                    e if MATH.contains(&e) => Some("Equation"),
                    e => self.theorems.iter().find(|t| t.0 == e).map(|t| t.1.as_str()),
                });
                if let Some((label, _)) = group(source, i + 6) {
                    out.insert(label.trim().to_string(), word.unwrap_or("section").to_string());
                }
            }
        }
        out
    }

    fn command(source: &str, at: usize) -> Option<(String, usize, String)> {
        let at = at + source[at..].starts_with('*') as usize;
        let (name, after) = match group(source, at) {
            Some((n, after)) => (n.trim().strip_prefix('\\')?.to_string(), after),
            None => {
                let n: String = source[at..].strip_prefix('\\')?.chars().take_while(|c| c.is_ascii_alphabetic()).collect();
                (n.clone(), at + 1 + n.len())
            }
        };
        let (opts, after) = options(source, after);
        let count = opts.first().map_or(Some(0), |n| n.trim().parse().ok())?;
        (opts.len() < 2 && count < 10).then_some(())?; // an optional argument of its own: left to the exact check
        Some((name, count, group(source, after)?.0.to_string()))
    }
}

struct Reader {
    doc: Doc,
    folder: PathBuf,
    line: String,
    kind: Kind,
    notes: Vec<String>,
    own: Own,
    depth: usize,
}

impl Reader {
    fn flush(&mut self) {
        let text = squeeze(&std::mem::take(&mut self.line));
        if text.chars().any(char::is_alphanumeric) {
            let kind = if text.contains(" | ") { Kind::Cell } else { self.kind };
            self.doc.blocks.push(Block { kind, text });
        }
        self.kind = Kind::Text;
    }

    fn formula(&mut self, tex: &str) {
        let tex = squeeze(tex);
        if !tex.is_empty() && tex.chars().all(|c| c.is_ascii_digit() || "^_{} ".contains(c)) {
            return self.line.extend(tex.chars().filter(char::is_ascii_digit)); // m$^3$
        }
        self.line.push_str(&format!("{OPEN}{tex}{CLOSE}"));
    }

    fn text(&mut self, s: &str) {
        let mut at = 0;
        while let Some(c) = s[at..].chars().next() {
            let next = at + c.len_utf8();
            at = match c {
                '\\' => self.command(s, next),
                '$' => {
                    let double = s[next..].starts_with('$');
                    let (mark, from) = if double { ("$$", next + 1) } else { ("$", next) };
                    let end = closing_dollar(s, from, mark);
                    self.formula(&s[from..end]);
                    (end + mark.len()).min(s.len())
                }
                '\n' if s[next..].trim_start_matches([' ', '\t']).starts_with('\n') => {
                    self.flush();
                    next
                }
                '{' | '}' => next,
                '~' | '&' => {
                    self.line.push(' ');
                    if c == '&' {
                        self.line.push_str("| ");
                    }
                    next
                }
                _ => {
                    self.line.push(c);
                    next
                }
            };
        }
    }

    fn command(&mut self, s: &str, at: usize) -> usize {
        let name: String = s[at..].chars().take_while(|c| c.is_ascii_alphabetic() || *c == '@').collect();
        if name.is_empty() {
            return self.sign(s, at);
        }
        let mut end = at + name.len();
        if s[end..].starts_with('*') {
            end += 1;
        }
        let spaced = end + s[end..].len() - s[end..].trim_start_matches([' ', '\t']).len();
        if let Some(letter) = letter(&name) {
            self.line.push_str(letter);
            return if s[spaced..].starts_with("{}") { spaced + 2 } else { spaced };
        }
        if name.len() == 1 && "ucvHkrdbt".contains(&name) {
            return spaced; // an accent: words are compared without accents, the exact check looks at them
        }
        if let Some((_, count, body)) = self.own.commands.iter().find(|c| c.0 == name).cloned().filter(|_| self.depth < MAX_DEPTH) {
            return self.own_command(s, if count == 0 { end } else { spaced }, count, body);
        }
        let (opts, after) = options(s, spaced);
        match name.as_str() {
            "begin" => return self.begin(s, end),
            "end" => {
                self.flush();
                return group(s, end).map_or(end, |g| g.1);
            }
            "verb" => {
                let mark = s[end..].chars().next().unwrap_or(' ');
                let from = end + mark.len_utf8().min(s.len() - end);
                let stop = s[from..].find(mark).map_or(s.len(), |i| from + i);
                self.line.push_str(&s[from..stop]);
                return (stop + mark.len_utf8()).min(s.len());
            }
            "par" | "item" | "newline" | "linebreak" | "and" | "And" | "AND" | "maketitle" | "sep" => {
                self.flush();
                return if name == "item" { opts.first().map_or(after, |o| { self.text(o); after }) } else { spaced };
            }
            "footnote" | "thanks" | "footnotetext" | "tablefootnote" => {
                if let Some((inner, stop)) = group(s, after) {
                    self.notes.push(inner.to_string());
                    self.line.push_str(&format!("{OPEN}note{CLOSE}"));
                    return stop;
                }
            }
            "includegraphics" => {
                if let Some((file, stop)) = group(s, after) {
                    self.picture(file.trim());
                    return stop;
                }
            }
            "caption" | "captionof" => {
                self.flush();
                let from = if name == "captionof" { group(s, after).map_or(after, |g| g.1) } else { after };
                if let Some((inner, stop)) = group(s, from) {
                    self.text(inner);
                    self.kind = Kind::Caption;
                    self.flush();
                    return stop;
                }
            }
            _ => {}
        }
        if HEADINGS.contains(&name.as_str()) {
            self.flush();
            if let Some((inner, stop)) = group(s, after) {
                self.text(inner);
                self.kind = Kind::Heading;
                self.flush();
                return stop;
            }
        }
        let lower = name.to_lowercase();
        if lower.contains("cite") && name != "nocite" {
            if let Some((keys, stop)) = group(s, after) {
                let extra: String = opts.iter().filter(|o| !o.is_empty()).map(|o| format!("; {o}")).collect();
                self.line.push_str(&format!(" {OPEN}cite {keys}{extra}{CLOSE}"));
                return stop;
            }
        }
        if ["ref", "eqref", "autoref", "cref", "Cref", "pageref", "nameref"].contains(&name.as_str()) {
            if let Some((label, stop)) = group(s, after) {
                for (n, one) in label.split(',').map(str::trim).enumerate() {
                    self.line.push_str(if n > 0 { " and " } else { "" });
                    let word = self.own.labels.get(one).map_or("", String::as_str);
                    match name.as_str() {
                        "autoref" | "Cref" => self.line.push_str(&format!("{word} ")),
                        "cref" => self.line.push_str(&format!("{} ", word.to_lowercase())),
                        _ => {}
                    }
                    self.line.push_str(&format!("{OPEN}to {one}{CLOSE}"));
                }
                return stop;
            }
        }
        if let Some((_, count)) = SILENT.iter().find(|x| x.0 == name) {
            return self.skip_arguments(s, &name, after, *count);
        }
        end
    }

    fn own_command(&mut self, s: &str, mut at: usize, count: usize, mut body: String) -> usize {
        for n in 1..=count {
            let Some((value, stop)) = group(s, at) else { break };
            body = body.replace(&format!("#{n}"), value);
            at = stop;
        }
        self.depth += 1;
        self.text(&body);
        self.depth -= 1;
        at
    }

    fn skip_arguments(&mut self, s: &str, name: &str, mut at: usize, count: usize) -> usize {
        if name == "cmidrule" && s[at..].starts_with('(') {
            at += s[at..].find(')').map_or(0, |i| i + 1);
        }
        for _ in 0..count {
            at = options(s, at).1;
            let Some((_, stop)) = group(s, at) else { break };
            at = stop;
        }
        at
    }

    fn sign(&mut self, s: &str, at: usize) -> usize {
        let Some(c) = s[at..].chars().next() else { return at };
        let next = at + c.len_utf8();
        let (close, math) = match c {
            '(' => ("\\)", true),
            '[' => ("\\]", true),
            _ => ("", false),
        };
        if math {
            let end = s[next..].find(close).map_or(s.len(), |i| next + i);
            self.formula(&s[next..end]);
            return (end + 2).min(s.len());
        }
        match c {
            '\\' => {
                self.line.push_str(" / ");
                let next = if s[next..].starts_with('*') { next + 1 } else { next };
                return if s[next..].starts_with('[') { options(s, next).1 } else { next };
            }
            '%' | '&' | '_' | '#' | '$' | '{' | '}' => self.line.push(c),
            ' ' | ',' | ';' | ':' | '\n' => self.line.push(' '),
            _ => {} // an accent, a hyphenation point
        }
        next
    }

    fn begin(&mut self, s: &str, at: usize) -> usize {
        self.flush();
        let Some((name, after)) = group(s, at) else { return at };
        let base = name.trim_end_matches('*');
        let stop = format!("\\end{{{name}}}");
        if MATH.contains(&base) {
            let end = s[after..].find(&stop).map_or(s.len(), |i| after + i);
            self.formula(&s[after..end]);
            return (end + stop.len()).min(s.len());
        }
        if name == "thebibliography" {
            return s[after..].find(&stop).map_or(s.len(), |i| after + i + stop.len());
        }
        if name.starts_with("verbatim") || name == "lstlisting" {
            let end = s[after..].find(&stop).map_or(s.len(), |i| after + i);
            self.line.push_str(&s[after..end]);
            return (end + stop.len()).min(s.len());
        }
        if let Some((_, title)) = self.own.theorems.iter().find(|t| t.0 == name) {
            self.line.push_str(&format!("{title} "));
        }
        if name == "proof" {
            self.line.push_str("Proof ");
        }
        if self.own.theorems.iter().any(|t| t.0 == name) || name == "proof" {
            let (opts, stop) = options(s, after);
            opts.first().into_iter().for_each(|o| self.text(&format!("{o} ")));
            return stop;
        }
        let count = SPECS.iter().find(|x| x.0 == name).map_or(0, |x| x.1);
        self.skip_arguments(s, name, options(s, after).1, count)
    }

    fn picture(&mut self, name: &str) {
        let file = ["", ".pdf", ".png", ".jpg", ".jpeg", ".eps"].iter().map(|e| self.folder.join(format!("{name}{e}"))).find(|p| p.is_file());
        match file.map(|f| hash::file(&f)) {
            Some(Ok(mark)) => self.doc.images.push((name.to_string(), mark)),
            _ => self.doc.notes.push(format!("picture not found: {name}")),
        }
    }
}

fn closing_dollar(s: &str, from: usize, mark: &str) -> usize {
    s[from..].match_indices(mark).map(|m| from + m.0).find(|&i| s[from..i].chars().rev().take_while(|c| *c == '\\').count() % 2 == 0).unwrap_or(s.len())
}

fn letter(name: &str) -> Option<&'static str> {
    Some(match name {
        "o" => "ø", "O" => "Ø", "l" => "ł", "L" => "Ł", "ae" => "æ", "AE" => "Æ", "oe" => "œ", "OE" => "Œ", "aa" => "å", "AA" => "Å", "ss" => "ß", "i" => "ı", "j" => "j",
        "dh" => "ð", "DH" => "Ð", "th" => "þ", "TH" => "Þ", "texteuro" | "euro" => "€", "textbackslash" => "\\", "textasciitilde" => "~", "ldots" | "dots" | "textellipsis" => "…", "textdegree" => "°", "S" => "§",
        "quad" | "qquad" => " ",
        _ => return None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn blocks(tex: &str) -> Vec<String> {
        let mut r = Reader { doc: Doc::default(), folder: PathBuf::from("."), line: String::new(), kind: Kind::Text, notes: Vec::new(), own: Own::collect(tex), depth: 0 };
        r.text(tex);
        r.flush();
        r.doc.blocks.into_iter().map(|b| b.text).collect()
    }

    #[test]
    fn prints_words_and_marks_the_rest() {
        assert_eq!(blocks(r"Old \emph{buoys}~\cite[p.~4]{a,b} drift by 3\% in $x_1$, see Table~\ref{t:1}."), vec!["Old buoys ⟦cite a,b; p.~4⟧ drift by 3% in ⟦x_1⟧, see Table ⟦to t:1⟧."]);
        assert_eq!(blocks(r"{\O}deg{\aa}rd and \L{}\'{o}d\'z"), vec!["Ødegård and Łodz"]);
    }

    #[test]
    fn own_commands_and_theorems_are_printed() {
        let tex = r"\newtheorem{thm}{Theorem}\newcommand{\bot}{DripBot}\newcommand{\unit}[2]{#1 #2}\bot{} uses \unit{3}{m$^3$}. \begin{thm}[Bound] It holds.\end{thm}";
        assert_eq!(blocks(tex), vec!["DripBot uses 3 m3.", "Theorem Bound It holds."]);
        assert_eq!(blocks(r"\newcommand{\a}{\a x}\a").len(), 1, "a command that calls itself ends");
    }

    #[test]
    fn table_definitions_are_not_text() {
        assert_eq!(blocks(r"\begin{tabular}{@{}p{3cm}l@{}} \toprule a & \multicolumn{2}{l}{b} \\[2pt] \cmidrule(lr){2-3} c & d \\ \end{tabular}"), vec!["a | b / c | d /"]);
    }

    #[test]
    fn a_reference_prints_the_word_of_its_target() {
        let tex = "\\begin{figure}\\caption{Drops}\\label{f}\\end{figure}\n\nSee \\autoref{f} and \\cref{f}.";
        assert_eq!(blocks(tex)[1], "See Figure ⟦to f⟧ and figure ⟦to f⟧.");
    }

    #[test]
    fn a_line_break_before_a_formula_is_no_escaped_dollar() {
        assert_eq!(blocks("a \\\\$x$ b $y \\\\$ c"), vec!["a / ⟦x⟧ b ⟦y \\\\⟧ c"]);
    }

    #[test]
    fn strange_input_does_not_stop_it() {
        for tex in ["\\", "$", "\\begin{", "\\cite[", "{\\", "\\verb", "\\begin{equation}x", "\\[", "a\\footnote{b", "\\verb|ü"] {
            blocks(tex);
        }
    }

    #[test]
    fn a_comment_ends_at_its_line() {
        assert_eq!(without_comments("a 5\\% b % no\n c\\\\% x\nd"), "a 5\\% b c\\\\d\n");
    }
}
