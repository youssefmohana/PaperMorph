//! The second witness: compares the words of two papers, in order, without knowing anything of the Python check.
use crate::doc::{Block, Doc, Kind, CLOSE, OPEN};
use std::collections::HashMap;

const CITE: char = '\u{2}';
const BESIDE: usize = 7; // so many words before or after a citation may be names that a citation style prints or leaves out
const MAX_CHANGES: usize = 6000;
/// Words of a note inside a numbered citation: [see 4, p. 14]
const NOTE_WORDS: [&str; 18] = ["see", "also", "e", "g", "i", "cf", "p", "pp", "page", "pages", "ch", "sec", "section", "chapter", "table", "fig", "figure", "and"];
const LINKED: [&str; 32] = [
    "figure", "figures", "fig", "figs", "table", "tables", "tab", "section", "sections", "sec", "secs", "equation", "equations", "eq", "eqs", "appendix", "algorithm", "theorem", "lemma", "definition", "part", "chapter", "listing", "proposition", "corollary",
    "scheme", "assumption", "remark", "example", "claim", "conjecture", "observation",
];
const FLOATS: [&str; 8] = ["figure", "figures", "fig", "figs", "table", "tables", "tab", "scheme"];

const LONG: usize = 8;
const SHORT: usize = 16;
const FRONT_WORDS: usize = 100;
const PRINTED_LABELS: [&str; 3] = ["abstract", "keywords", "summary"]; // many templates print them by themselves

pub struct Token {
    pub word: String,
    pub block: usize,
    beside_cite: bool,
}

pub struct Change {
    pub before: String,
    pub after: String,
    pub place: String,
    /// Only names next to a citation: a citation style may do this.
    pub citation: bool,
}

pub struct Witness {
    pub words: (usize, usize),
    pub changes: Vec<Change>,
    pub moved: usize,
    pub only_in_result: Vec<usize>,
}

/// ASCII base letters, so that é, \'e and e + accent are the same word here; the exact check compares the accents.
fn fold(c: char) -> &'static str {
    const TABLE: [(&str, &str); 26] = [
        ("àáâãäåāăą", "a"), ("ÀÁÂÃÄÅĀĂĄ", "A"), ("çćĉċč", "c"), ("ÇĆĈĊČ", "C"), ("ďđ", "d"), ("ĎĐ", "D"), ("èéêëēĕėęě", "e"), ("ÈÉÊËĒĔĖĘĚ", "E"), ("ĝğġģ", "g"), ("ĜĞĠĢ", "G"), ("ìíîïĩīĭįı", "i"), ("ÌÍÎÏĨĪĬĮİ", "I"),
        ("ñńņňŋ", "n"), ("ÑŃŅŇŊ", "N"), ("òóôõöōŏőø", "o"), ("ÒÓÔÕÖŌŎŐØ", "O"), ("ŕŗřśŝşšș", "rs"), ("ŔŖŘŚŜŞŠȘ", "RS"), ("ţťŧț", "t"), ("ŢŤŦȚ", "T"), ("ùúûüũūŭůűų", "u"), ("ÙÚÛÜŨŪŬŮŰŲ", "U"), ("ýÿŷŵ", "yw"), ("źżž", "z"), ("ŹŻŽ", "Z"), ("ĺļľłŁ", "l"),
    ];
    let Some((_, to)) = TABLE.iter().find(|t| t.0.contains(c)) else { return "" };
    match (c, *to) {
        ('ŕ' | 'ŗ' | 'ř', _) => "r",
        ('Ŕ' | 'Ŗ' | 'Ř', _) => "R",
        (_, "rs") => "s",
        (_, "RS") => "S",
        ('ŵ', _) => "w",
        (_, "yw") => "y",
        ('Ł', _) => "L",
        _ => to,
    }
}

fn without_marks(text: &str) -> String {
    let (mut out, mut hidden) = (String::with_capacity(text.len()), None::<String>);
    for c in text.chars() {
        match (&mut hidden, c) {
            (_, OPEN) => hidden = Some(String::new()),
            (Some(h), CLOSE) => {
                out.push(if h.starts_with("cite ") { CITE } else { ' ' });
                hidden = None;
            }
            (Some(h), c) => h.push(c),
            (None, c) => out.push(c),
        }
    }
    out
}

fn has_year(s: &str) -> bool {
    s.split(|c: char| !c.is_ascii_digit()).any(|n| n.len() == 4 && (n.starts_with("19") || n.starts_with("20")))
}

/// '(Marrow, 2019)', '(see \cite{..})' and '[3, 5]' become one sign: how a citation looks is the choice of the template.
fn cites_as_signs(text: &str) -> String {
    let (mut out, mut rest) = (String::with_capacity(text.len()), text);
    while let Some(i) = rest.find(['(', '[']) {
        out.push_str(&rest[..i]);
        let close = if rest[i..].starts_with('(') { ')' } else { ']' };
        let end = rest[i + 1..].find(['(', '[', ')', ']']).map(|e| i + 1 + e).filter(|&e| rest[e..].starts_with(close));
        let Some(end) = end else {
            out.push(' ');
            rest = &rest[i + 1..];
            continue;
        };
        let inner = &rest[i + 1..end];
        let number = close == ']' && inner.contains(|c: char| c.is_ascii_digit()) && inner.split(|c: char| !c.is_alphanumeric()).all(|w| w.chars().all(|c| c.is_ascii_digit()) || NOTE_WORDS.contains(&w.to_lowercase().as_str()));
        if number || inner.contains(CITE) || has_year(inner) {
            out.push(CITE);
        } else {
            out.push_str(&format!(" {inner} "));
        }
        rest = &rest[end + 1..];
    }
    out + rest
}

pub fn tokens(blocks: &[Block]) -> Vec<Token> {
    let mut all: Vec<Token> = Vec::new();
    for (block, b) in blocks.iter().enumerate() {
        let (first, text) = (all.len(), cites_as_signs(&without_marks(&b.text)));
        let (mut word, mut cites) = (String::new(), Vec::new());
        for c in text.chars().chain([' ']) {
            if c.is_alphanumeric() {
                let c = match c { '¹' => '1', '²' => '2', '³' => '3', c => c };
                match fold(c) {
                    "" => word.push(c),
                    base => word.push_str(base),
                }
            } else if !matches!(c, '\u{ad}' | '\u{200b}' | '\u{300}'..='\u{36f}') {
                if !word.is_empty() {
                    all.push(Token { word: std::mem::take(&mut word), block, beside_cite: false });
                }
                if c == CITE {
                    cites.push(all.len());
                }
            }
        }
        for at in cites {
            let (from, to) = (at.saturating_sub(BESIDE).max(first), (at + BESIDE).min(all.len()));
            all[from..to].iter_mut().for_each(|t| t.beside_cite = true);
        }
        all.iter_mut().take(FRONT_WORDS).skip(first).for_each(|t| t.word = without_affiliation_mark(&t.word));
        let only_number = all.len() == first + 1 && all[first].word.len() <= 4 && (b.text.contains(OPEN) || b.text.starts_with('(') && block > 0 && blocks[block - 1].text.contains(OPEN)); // the number of a formula
        let part = b.text.starts_with('(') && all.len() > first + 1 && all[first].word.len() == 1 && all[first].word.chars().all(char::is_lowercase); // (a) before a part of a figure
        if only_number || part || all.get(first).is_some_and(|t| PRINTED_LABELS.contains(&t.word.to_lowercase().as_str())) {
            all.remove(first);
        }
        drop_numbers(&mut all, first, b.kind);
    }
    all
}

/// 'Marrow1' and '1Institute' in the author block: every template sets these marks in its own way.
fn without_affiliation_mark(word: &str) -> String {
    let name = word.trim_matches(|c: char| c.is_ascii_digit());
    if name.chars().count() >= 3 && name.starts_with(char::is_uppercase) && name.chars().all(char::is_alphabetic) && word.len() - name.len() <= 2 { name.to_string() } else { word.to_string() }
}

/// Numbers that LaTeX or Word make by themselves: of headings, captions, and after words such as 'Table'.
fn drop_numbers(all: &mut Vec<Token>, first: usize, kind: Kind) {
    let is_number = |w: &str| w.len() <= 4 && (w.chars().any(|c| c.is_ascii_digit()) || w.len() == 1 && w.chars().all(char::is_uppercase) || w.chars().all(|c| "IVXLC".contains(c)));
    let mut tail = all.split_off(first);
    let short_title = kind == Kind::Text && tail.len() <= SHORT && tail.first().is_some_and(|t| is_number(&t.word)); // '2.1 Lantern' where Word has no heading style
    let label = |t: &Token| LINKED.contains(&t.word.to_lowercase().trim_end_matches('.'));
    if kind == Kind::Heading || kind == Kind::Caption || short_title || tail.first().is_some_and(label) && tail.get(1).is_some_and(|t| is_number(&t.word)) {
        let start = tail.first().is_some_and(label) as usize;
        let numbers = tail[start..].iter().take_while(|t| is_number(&t.word)).count();
        let title = tail.get(start + numbers).is_some_and(|t| t.word.starts_with(char::is_uppercase)); // 'Table 1 gives' is a sentence
        if kind != Kind::Text || title {
            let from = if kind == Kind::Text && start == 1 && !FLOATS.contains(&tail[0].word.to_lowercase().as_str()) { 1 } else { 0 }; // 'Theorem 4.1 Every ..': both papers print the word
            tail.drain(from..if numbers > 0 { start + numbers } else { from });
        }
    }
    let mut after_label = false;
    for t in tail {
        let greek = t.word.chars().count() == 1 && !t.word.is_ascii(); // a sign, typed or as a formula
        if after_label && (is_number(&t.word) || t.word == "and" || t.word == "to") {
            if is_number(&t.word) {
                continue;
            }
            all.push(t);
            continue;
        }
        after_label = label(&t);
        if !greek {
            all.push(t);
        }
    }
}

/// Myers' comparison: the pairs (place in a, place in b) that stay. None: too different to be the same paper.
fn matches(a: &[u32], b: &[u32]) -> Option<Vec<(usize, usize)>> {
    let head = a.iter().zip(b).take_while(|(x, y)| x == y).count();
    let (n, m) = ((a.len() - head) as isize, (b.len() - head) as isize);
    let (a, b) = (&a[head..], &b[head..]);
    let limit = MAX_CHANGES.min((n + m) as usize) as isize;
    let at = |k: isize| (k + limit + 1) as usize;
    let mut v = vec![0isize; 2 * limit as usize + 3];
    let mut trace: Vec<Vec<isize>> = Vec::new();
    let mut found = None;
    'search: for d in 0..=limit {
        trace.push(v[at(-d - 1).max(0)..=at(d + 1).min(v.len() - 1)].to_vec());
        for k in (-d..=d).step_by(2) {
            let mut x = if k == -d || k != d && v[at(k - 1)] < v[at(k + 1)] { v[at(k + 1)] } else { v[at(k - 1)] + 1 };
            while x < n && x - k < m && x - k >= 0 && a[x as usize] == b[(x - k) as usize] {
                x += 1;
            }
            v[at(k)] = x;
            if x >= n && x - k >= m {
                found = Some(d);
                break 'search;
            }
        }
    }
    let mut out = Vec::new();
    let (mut x, mut y) = (n, m);
    for d in (0..=found?).rev() {
        let old = &trace[d as usize];
        let get = |k: isize| old[(k + d + 1) as usize];
        let k = x - y;
        let from = if k == -d || k != d && get(k - 1) < get(k + 1) { k + 1 } else { k - 1 };
        let px = if d == 0 { 0 } else { get(from) };
        let py = if d == 0 { 0 } else { px - from };
        while x > px && y > py {
            x -= 1;
            y -= 1;
            out.push((x as usize + head, y as usize + head));
        }
        (x, y) = (px, py);
    }
    out.extend((0..head).rev().map(|i| (i, i)));
    out.reverse();
    Some(out)
}

pub fn compare(old: &Doc, new: &Doc) -> Result<Witness, String> {
    let (a, b) = (tokens(&old.blocks), tokens(&new.blocks));
    let mut ids: HashMap<&str, u32> = HashMap::new();
    let numbers: Vec<u32> = a.iter().chain(&b).map(|t| {
        let next = ids.len() as u32;
        *ids.entry(&t.word).or_insert(next)
    }).collect();
    let (x, y) = numbers.split_at(a.len());
    let same = matches(x, y).ok_or("the two papers are too different: is this the right result?")?;
    let (changes, moved) = changes(&a, &b, &same);
    let only_in_result = unmatched(new.blocks.len(), &b, &same);
    Ok(Witness { words: (a.len(), b.len()), changes, moved, only_in_result })
}

type Stretch = (std::ops::Range<usize>, std::ops::Range<usize>);

fn changes(a: &[Token], b: &[Token], same: &[(usize, usize)]) -> (Vec<Change>, usize) {
    let mut stretches: Vec<Stretch> = Vec::new();
    let (mut i, mut j) = (0, 0);
    for &(x, y) in same.iter().chain([&(a.len(), b.len())]) {
        if x > i || y > j {
            match stretches.last_mut() {
                Some(s) if i - s.0.end <= 1 => *s = (s.0.start..x, s.1.start..y), // one equal word between two changes tells nothing
                _ => stretches.push((i..x, j..y)),
            }
        }
        (i, j) = (x + 1, y + 1);
    }
    let glued = |t: &[Token]| t.iter().map(|t| t.word.as_str()).collect::<String>();
    stretches.retain(|s| glued(&a[s.0.clone()]) != glued(&b[s.1.clone()])); // 'data set' and 'data-set'
    let mut balance: HashMap<&str, i64> = HashMap::new();
    for s in &stretches {
        a[s.0.clone()].iter().for_each(|t| *balance.entry(&t.word).or_default() += 1);
        b[s.1.clone()].iter().for_each(|t| *balance.entry(&t.word).or_default() -= 1);
    }
    let (mut out, mut moved) = (Vec::new(), 0);
    for (p, q) in &stretches {
        let (lost, came) = (&a[p.clone()], &b[q.clone()]);
        let open: Vec<&Token> = lost.iter().filter(|t| balance[t.word.as_str()] > 0).chain(came.iter().filter(|t| balance[t.word.as_str()] < 0)).collect();
        if open.is_empty() {
            moved += lost.len().max(came.len());
            continue;
        }
        let words = |t: &[Token]| t.iter().map(|t| t.word.as_str()).collect::<Vec<_>>().join(" ");
        let shown = |t: &[Token], sign: i64| match t.len() {
            0..=LONG => words(t),
            _ => t.iter().filter(|t| balance[t.word.as_str()] * sign > 0).map(|t| t.word.as_str()).collect::<Vec<_>>().join(" "), // the rest only moved
        };
        out.push(Change { before: shown(lost, 1), after: shown(came, -1), place: words(&a[p.start.saturating_sub(5)..p.start]), citation: open.iter().all(|t| t.beside_cite) });
    }
    (out, moved)
}

/// Blocks of the result without a single word that the original has at this place.
fn unmatched(blocks: usize, b: &[Token], same: &[(usize, usize)]) -> Vec<usize> {
    let mut state = vec![None; blocks];
    b.iter().for_each(|t| state[t.block] = Some(false));
    same.iter().for_each(|&(_, y)| state[b[y].block] = Some(true));
    (0..blocks).filter(|&i| state[i] == Some(false)).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn doc(texts: &[&str]) -> Doc {
        Doc { blocks: texts.iter().map(|t| Block { kind: Kind::Text, text: t.to_string() }).collect(), ..Doc::default() }
    }

    fn found(a: &[&str], b: &[&str]) -> Vec<(String, String, bool)> {
        compare(&doc(a), &doc(b)).unwrap().changes.into_iter().map(|c| (c.before, c.after, c.citation)).collect()
    }

    #[test]
    fn one_changed_word_is_found() {
        assert_eq!(found(&["The waste is measured by hand every day."], &["The wastes is measured by hand every day."]), vec![("waste".into(), "wastes".into(), false)]);
        assert_eq!(found(&["It fell from 4.71 to 1.38."], &["It fell from 4.71 to 1.83."]), vec![("38".into(), "83".into(), false)]);
    }

    #[test]
    fn a_lost_not_is_found() {
        assert_eq!(found(&["We do not claim that it works there."], &["We do claim that it works there."]), vec![("not".into(), "".into(), false)]);
    }

    #[test]
    fn the_look_of_citations_and_links_does_not_count() {
        assert!(found(&["Drift is noise (Marrow, 2019a; Orlin & Sahin, 2020), see Table 1 and [3, 5]."], &["Drift is noise ⟦cite m,o⟧, see Table ⟦to t⟧ and ⟦cite c,e⟧."]).is_empty());
        assert_eq!(found(&["As Orlin and Sahin (2020) say."], &["As ⟦cite o⟧ say."]), vec![("Orlin and Sahin".into(), "".into(), true)]);
    }

    #[test]
    fn numbers_in_tables_count() {
        let cells = |last: &str| Doc { blocks: ["Mean", "4.52", "1.10", last].iter().map(|t| Block { kind: Kind::Cell, text: t.to_string() }).collect(), ..Doc::default() };
        assert_eq!(compare(&cells("4.90"), &cells("4.09")).unwrap().changes.len(), 1);
        assert_eq!(compare(&cells("3"), &cells("(3)")).unwrap().changes.len(), 0);
        assert_eq!(compare(&cells("(3)"), &cells("(4)")).unwrap().changes.len(), 1);
    }

    #[test]
    fn a_number_in_a_sentence_counts() {
        assert_eq!(found(&["We used 48 buoys (n = 48)."], &["We used 48 buoys (n = 84)."]).len(), 1);
    }

    #[test]
    fn moved_text_is_no_lost_text() {
        let w = compare(&doc(&["one two three four", "five six seven eight nine ten"]), &doc(&["five six seven eight nine ten", "one two three four"])).unwrap();
        assert!(w.changes.is_empty() && w.moved > 0);
    }

    #[test]
    fn accents_in_any_writing_are_one_word() {
        assert!(found(&["Łódź and Şahin"], &["Lodz and S\u{327}ahin"]).is_empty());
    }

    #[test]
    fn different_ways_through_the_table_agree() {
        // against a slow but simple table on many small random texts
        let mut seed = 7u32;
        for _ in 0..400 {
            let mut next = |n: u32| { seed = seed.wrapping_mul(1664525).wrapping_add(1013904223); (seed >> 16) % n };
            let (n, m) = (next(12) as usize, next(12) as usize);
            let a: Vec<u32> = (0..n).map(|_| next(4)).collect();
            let b: Vec<u32> = (0..m).map(|_| next(4)).collect();
            let mut t = vec![vec![0; m + 1]; n + 1];
            for i in 0..n { for j in 0..m { t[i + 1][j + 1] = if a[i] == b[j] { t[i][j] + 1 } else { t[i][j + 1].max(t[i + 1][j]) }; } }
            let got = matches(&a, &b).unwrap();
            assert_eq!(got.len(), t[n][m], "{a:?} {b:?}");
            assert!(got.iter().all(|&(i, j)| a[i] == b[j]) && got.windows(2).all(|w| w[0].0 < w[1].0 && w[0].1 < w[1].1));
        }
    }
}
