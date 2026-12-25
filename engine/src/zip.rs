//! Just enough ZIP to read a .docx: central directory, stored and deflated entries, CRC check.
const MAX_ENTRY: usize = 512 << 20; // a paper is never larger; stops zip bombs

pub struct Zip {
    data: Vec<u8>,
    entries: Vec<(String, usize, usize, usize, u16, u32)>, // name, header offset, packed, real size, method, crc
}

fn u16_at(d: &[u8], i: usize) -> Option<usize> {
    Some(u16::from_le_bytes(d.get(i..i + 2)?.try_into().ok()?) as usize)
}

fn u32_at(d: &[u8], i: usize) -> Option<usize> {
    Some(u32::from_le_bytes(d.get(i..i + 4)?.try_into().ok()?) as usize)
}

impl Zip {
    pub fn open(data: Vec<u8>) -> Result<Zip, String> {
        let entries = Self::directory(&data).ok_or("not a readable .docx (damaged ZIP)")?;
        Ok(Zip { data, entries })
    }

    fn directory(d: &[u8]) -> Option<Vec<(String, usize, usize, usize, u16, u32)>> {
        let end = (0..=d.len().checked_sub(22)?).rev().find(|&i| d[i..].starts_with(b"PK\x05\x06"))?;
        let (count, mut at) = (u16_at(d, end + 10)?, u32_at(d, end + 16)?);
        let mut out = Vec::with_capacity(count);
        for _ in 0..count {
            if !d.get(at..)?.starts_with(b"PK\x01\x02") {
                return None;
            }
            let (name, extra, note) = (u16_at(d, at + 28)?, u16_at(d, at + 30)?, u16_at(d, at + 32)?);
            let title = String::from_utf8_lossy(d.get(at + 46..at + 46 + name)?).replace('\\', "/");
            out.push((title, u32_at(d, at + 42)?, u32_at(d, at + 20)?, u32_at(d, at + 24)?, u16_at(d, at + 10)? as u16, u32_at(d, at + 16)? as u32));
            at += 46 + name + extra + note;
        }
        Some(out)
    }

    pub fn names(&self) -> impl Iterator<Item = &str> {
        self.entries.iter().map(|e| e.0.as_str())
    }

    /// None: no such entry. Err: it is there, but damaged.
    pub fn read(&self, name: &str) -> Option<Result<Vec<u8>, String>> {
        let (_, at, packed, size, method, crc) = self.entries.iter().find(|e| e.0 == name)?;
        let body = || -> Option<Vec<u8>> {
            let start = at + 30 + u16_at(&self.data, at + 26)? + u16_at(&self.data, at + 28)?;
            let raw = self.data.get(start..start.checked_add(*packed)?)?;
            let out = match method {
                0 => raw.to_vec(),
                8 if *size <= MAX_ENTRY => inflate(raw, *size)?,
                _ => return None,
            };
            (crc32(&out) == *crc).then_some(out)
        };
        Some(body().ok_or_else(|| format!("{name} inside the .docx is damaged")))
    }
}

fn crc32(data: &[u8]) -> u32 {
    let table: Vec<u32> = (0..256u32).map(|n| (0..8).fold(n, |c, _| if c & 1 == 1 { 0xedb88320 ^ (c >> 1) } else { c >> 1 })).collect();
    !data.iter().fold(!0u32, |c, b| table[((c ^ *b as u32) & 255) as usize] ^ (c >> 8))
}

struct Bits<'a> {
    data: &'a [u8],
    at: usize,
    hold: u64,
    count: u32,
}

impl Bits<'_> {
    fn take(&mut self, n: u32) -> Option<usize> {
        while self.count < n {
            self.hold |= (*self.data.get(self.at)? as u64) << self.count;
            self.at += 1;
            self.count += 8;
        }
        let v = self.hold & ((1u64 << n) - 1);
        self.hold >>= n;
        self.count -= n;
        Some(v as usize)
    }
}

/// Canonical Huffman code: how many codes have each length, and the symbols in order.
struct Code {
    counts: [usize; 16],
    symbols: Vec<usize>,
}

impl Code {
    fn new(lengths: &[usize]) -> Code {
        let mut counts = [0; 16];
        lengths.iter().for_each(|&l| counts[l] += 1);
        counts[0] = 0;
        let symbols = (1..16).flat_map(|n| (0..lengths.len()).filter(move |&s| lengths[s] == n)).collect();
        Code { counts, symbols }
    }

    fn next(&self, bits: &mut Bits) -> Option<usize> {
        let (mut code, mut first, mut index) = (0, 0, 0);
        for n in 1..16 {
            code |= bits.take(1)?;
            let count = self.counts[n];
            if code < first + count {
                return self.symbols.get(index + code - first).copied();
            }
            index += count;
            first = (first + count) << 1;
            code <<= 1;
        }
        None
    }
}

const LEN_BASE: [usize; 29] = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEN_MORE: [u32; 29] = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE: [usize; 30] = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const ORDER: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

fn dynamic_codes(bits: &mut Bits) -> Option<(Code, Code)> {
    let (literals, distances, small) = (bits.take(5)? + 257, bits.take(5)? + 1, bits.take(4)? + 4);
    let mut lengths = [0; 19];
    for &slot in &ORDER[..small] {
        lengths[slot] = bits.take(3)?;
    }
    let (code, mut all) = (Code::new(&lengths), Vec::with_capacity(320));
    while all.len() < literals + distances {
        let (value, times) = match code.next(bits)? {
            16 => (*all.last()?, 3 + bits.take(2)?),
            17 => (0, 3 + bits.take(3)?),
            18 => (0, 11 + bits.take(7)?),
            n => (n, 1),
        };
        all.extend(std::iter::repeat(value).take(times));
    }
    (all.len() == literals + distances).then(|| (Code::new(&all[..literals]), Code::new(&all[literals..])))
}

fn inflate(data: &[u8], size: usize) -> Option<Vec<u8>> {
    let mut bits = Bits { data, at: 0, hold: 0, count: 0 };
    let mut out: Vec<u8> = Vec::with_capacity(size);
    loop {
        let last = bits.take(1)? == 1;
        let codes = match bits.take(2)? {
            0 => {
                let spare = bits.count % 8;
                bits.take(spare)?;
                let n = bits.take(16)?;
                bits.take(16)?;
                for _ in 0..n {
                    out.push(bits.take(8)? as u8);
                }
                None
            }
            1 => {
                let fixed: Vec<usize> = (0..288).map(|i| if i < 144 { 8 } else if i < 256 { 9 } else if i < 280 { 7 } else { 8 }).collect();
                Some((Code::new(&fixed), Code::new(&[5; 30])))
            }
            2 => Some(dynamic_codes(&mut bits)?),
            _ => return None,
        };
        if let Some((literal, distance)) = codes {
            copy_block(&mut bits, &literal, &distance, &mut out, size)?;
        }
        if last {
            return (out.len() == size).then_some(out);
        }
    }
}

fn copy_block(bits: &mut Bits, literal: &Code, distance: &Code, out: &mut Vec<u8>, size: usize) -> Option<()> {
    loop {
        match literal.next(bits)? {
            256 => return Some(()),
            n if n < 256 => out.push(n as u8),
            n => {
                let length = LEN_BASE.get(n - 257)? + bits.take(LEN_MORE[n - 257])?;
                let d = distance.next(bits)?;
                let back = DIST_BASE.get(d)? + bits.take(if d < 4 { 0 } else { d as u32 / 2 - 1 })?;
                let from = out.len().checked_sub(back)?;
                (0..length).for_each(|i| out.push(out[from + i]));
            }
        }
        if out.len() > size {
            return None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_values() {
        assert_eq!(crc32(b"123456789"), 0xcbf43926);
        assert_eq!(inflate(&[0xf3, 0x48, 0xcd, 0xc9, 0xc9, 0x07, 0x00], 5).unwrap(), b"Hello");
        assert!(inflate(&[0xf3, 0x48, 0xcd], 5).is_none(), "cut data must not pass");
        assert!(Zip::open(b"no zip at all, only some text here".to_vec()).is_err());
    }
}
