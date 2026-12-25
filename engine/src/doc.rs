//! What both readers deliver. Places that templates print in their own way (citations, links, formulas) stand in ⟦ ⟧:
//! a person can read them, the comparison of words skips them.
use std::path::Path;

pub const OPEN: char = '⟦';
pub const CLOSE: char = '⟧';

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Kind {
    Heading,
    Text,
    Cell,
    Caption,
    Note,
}

pub struct Block {
    pub kind: Kind,
    pub text: String,
}

#[derive(Default)]
pub struct Doc {
    pub blocks: Vec<Block>,
    /// name and fingerprint of every picture
    pub images: Vec<(String, String)>,
    pub notes: Vec<String>,
}

pub fn read(path: &Path) -> Result<Doc, String> {
    let kind = path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    let doc = match kind.as_str() {
        "docx" => crate::docx::read(path)?,
        "tex" => crate::tex::read(path)?,
        _ => return Err(format!("{}: give a .docx or the main .tex file", path.display())),
    };
    if doc.blocks.is_empty() {
        return Err(format!("{}: no text found, wrong file?", path.display()));
    }
    Ok(doc)
}

pub fn squeeze(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}
