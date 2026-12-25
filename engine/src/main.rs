//! witness ORIGINAL RESULT - reads both papers (.docx or .tex) on its own and lists every word that differs.
//! Exit code 0: the same words in the same order. 1: something to judge. 2: could not read.
mod doc;
mod docx;
mod hash;
mod tex;
mod words;
mod zip;

use std::{path::Path, process::ExitCode};

fn report(original: &Path, result: &Path) -> Result<bool, String> {
    let (old, new) = std::thread::scope(|s| {
        let other = s.spawn(|| doc::read(result));
        (doc::read(original), other.join().unwrap_or_else(|_| Err("the result could not be read".into())))
    });
    let (old, new) = (old?, new?);
    let seen = words::compare(&old, &new)?;
    for note in old.notes.iter().chain(&new.notes) {
        println!("note: {note}");
    }
    let (names, open): (Vec<_>, Vec<_>) = seen.changes.iter().partition(|c| c.citation);
    for c in &open {
        println!("DIFFERS after \"{}\": {:?} -> {:?}", c.place, c.before, c.after);
    }
    for c in &names {
        println!("names beside a citation, after \"{}\": {:?} -> {:?}", c.place, c.before, c.after);
    }
    for &i in &seen.only_in_result {
        println!("ONLY IN THE RESULT: {}", new.blocks[i].text);
    }
    let lost = lost_pictures(&old, &new);
    lost.iter().for_each(|n| println!("PICTURE not found unchanged in the result: {n}"));
    println!("words {} -> {} | differ in {} place(s) | names beside citations {} | words moved {}", seen.words.0, seen.words.1, open.len(), names.len(), seen.moved);
    Ok(open.is_empty() && seen.only_in_result.is_empty() && lost.is_empty())
}

fn lost_pictures<'a>(old: &'a doc::Doc, new: &doc::Doc) -> Vec<&'a str> {
    old.images.iter().filter(|(_, mark)| !new.images.iter().any(|(_, m)| m == mark)).map(|(name, _)| name.as_str()).collect()
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [original, result] = args.as_slice() else {
        eprintln!("usage: witness ORIGINAL RESULT   (.docx or the main .tex file)");
        return ExitCode::from(2);
    };
    match report(Path::new(original), Path::new(result)) {
        Ok(true) => ExitCode::SUCCESS,
        Ok(false) => ExitCode::from(1),
        Err(e) => {
            eprintln!("witness: {e}");
            ExitCode::from(2)
        }
    }
}
