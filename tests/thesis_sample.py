"""An invented master's thesis in Word, with the parts and the open places that real drafts have."""
import struct
import zlib
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH


def picture(path: Path) -> Path:
    """A grey square as PNG, without any package."""
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + b'\x88' * 80 for _ in range(60))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 80, 60, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
    return path


def word_thesis(path: Path) -> Path:
    d = docx.Document()
    d.add_paragraph('Harbours of the North in Winter', style='Title')
    for line in ('A thesis submitted for the degree of Master of Science', 'Ann Oar', 'Supervisor: Prof. Bo Sail', 'June 2026'):
        d.add_paragraph(line).alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.add_heading('Abstract', 1)
    d.add_paragraph('We measured the ice in 12 harbours over 3 winters.')
    d.add_heading('Acknowledgements', 1)
    d.add_paragraph('Thanks to the harbour master for the boat.')
    d.add_heading('Introduction', 1)
    d.add_paragraph('Harbours freeze in winter [1]. The ice stops 40 % of the boats [2].')
    d.add_heading('Aim of the Work', 2)
    d.add_paragraph('The aim is to measure the ice. TODO: add the research questions.')
    d.add_heading('Methods', 1)
    d.add_paragraph('We drilled 12 holes in each harbour, as Table 1 shows.')
    d.add_paragraph('Table 1. Holes in each harbour.', style='Caption')
    table = d.add_table(rows=3, cols=2)
    for cell, text in zip((c for r in table.rows for c in r.cells), ('Harbour', 'Holes', 'North Bay', '12', 'East Bay', '15')):
        cell.text = text
    d.add_paragraph('The drill is shown in Figure 1.')
    d.add_picture(str(picture(path.with_suffix('.png'))))
    d.add_paragraph('Figure 1. The drill.', style='Caption')
    d.add_heading('Calibration', 2)
    d.add_heading('Results', 1)
    d.add_paragraph('The mean thickness was 12.5 cm in North Bay and 14.2 cm in East Bay. Figure 7 shows the trend.')
    d.add_heading('Conclusion', 1)
    d.add_paragraph('Ice of 12.5 cm closes a harbour for XX days.')
    d.add_heading('References', 1)
    d.add_paragraph('[1] A. Oar and B. Sail, "Ice in harbours," Journal of Sea Travel, vol. 3, no. 2, pp. 1-9, 2015.')
    d.add_paragraph('[2] C. Mast, "Boats in winter," Journal of Sea Travel, vol. 6, pp. 4-8, 2018.')
    d.add_paragraph('[3] D. Keel, "Drills," Journal of Ice, vol. 1, pp. 2-3, 2019.')
    d.add_heading('Appendix A: Drill Data', 1)
    d.add_paragraph('The drill turns 90 times per minute.')
    d.save(path)
    return path
