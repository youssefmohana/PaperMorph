"""What belongs to the frame of a LaTeX paper (and is replaced) and what belongs to the author (and stays)."""
import re

from tex_source import balanced

# order: the parts of the title block as the class wants them; ALL CAPITALS stand for the parts of the paper
AFTER_TITLE = '\\title{TITLE}\n\\author{AUTHORS}\n\\maketitle\n\\begin{abstract}\nABSTRACT\n\\end{abstract}\n'
PROFILES = {
    'IEEEtran': {'columns': 2, 'cite': 'cite', 'bst': 'IEEEtran', 'table_caption': 'above', 'front': AFTER_TITLE + '\\begin{IEEEkeywords}\nKEYWORDS\n\\end{IEEEkeywords}\n', 'relax': ('proof', 'endproof'), 'without': ('appendix',),
                 'captions': '\\captionsetup{font=footnotesize,labelsep=period}\\captionsetup[figure]{name=Fig.}\\captionsetup[table]{labelsep=newline,justification=centering,textfont=sc}'},
    'acmart': {'without': ('stix', 'stix2'), 'columns': 2, 'cite': 'natbib', 'bst': 'ACM-Reference-Format', 'table_caption': 'above', 'front': '\\title{TITLE}\n\\author{AUTHORS}\n\\begin{abstract}\nABSTRACT\n\\end{abstract}\n\\keywords{KEYWORDS}\n\\maketitle\n', 'has': ('natbib', 'hyperref', 'amsmath', 'amsthm', 'graphicx', 'xcolor', 'booktabs', 'amssymb', 'amsfonts', 'microtype', 'caption')},
    'elsarticle': {'sign': '\\sep', 'spaces': '\n\\setlength{\\belowcaptionskip}{4pt}', 'plain_fonts': True, 'columns': 1, 'cite': 'natbib', 'bst': 'elsarticle-num', 'table_caption': 'above', 'front': '\\begin{frontmatter}\n\\title{TITLE}\n\\author{AUTHORS}\n\\begin{abstract}\nABSTRACT\n\\end{abstract}\n\\begin{keyword}\nKEYWORDS\n\\end{keyword}\n\\end{frontmatter}\n', 'has': ('natbib', 'graphicx')},
    'llncs': {'sign': '\\and', 'spaces': '\n\\raggedbottom', 'plain_fonts': True, 'columns': 1, 'cite': 'cite', 'bst': 'splncs04', 'table_caption': 'above', 'front': '\\title{TITLE}\n\\author{AUTHORS}\n\\maketitle\n\\begin{abstract}\nABSTRACT\n\\keywords{KEYWORDS}\n\\end{abstract}\n', 'relax': ('proof', 'endproof')},
}
AUTHOR_FORM = {
    'IEEEtran': r'\IEEEauthorblockN{Name\IEEEauthorrefmark{1}, Name} \IEEEauthorblockA{\IEEEauthorrefmark{1}Place\\ mail} between \author{ and }; a note goes into \thanks{..}',
    'elsarticle': r'\author[a]{Name\corref{c}\fnref{n}} \ead{mail} \affiliation[a]{organization={Place}, city={..}, country={..}} \cortext[c]{..} \fntext[n]{note}; leave out the keys the paper does not give',
    'llncs': r'\titlerunning{short title} \authorrunning{F. Name et al.} \author{First Name\inst{1}\thanks{note} \and Next Name\inst{2}} \institute{Place\\ \email{mail} \and Next place}',
    'acmart': r'one \author{Name} \authornote{note} \affiliation{\institution{Place}\city{..}\country{..}} \email{mail} for each author; \country{} when the paper names none; a note shared with an earlier author is \authornotemark[N], N = the place of that \authornote among all notes',
}
OTHER = {'columns': 1, 'cite': 'natbib', 'bst': 'plainnat', 'table_caption': None, 'front': AFTER_TITLE + '\\noindent\\textbf{Keywords:} KEYWORDS\n'}

PAGE_PACKAGES = set('geometry fullpage a4wide anysize vmargin setspace fancyhdr titlesec titling authblk times mathptmx mathpazo palatino txfonts pxfonts newtxtext newtxmath newpxtext newpxmath helvet courier lmodern charter '
                    'parskip lineno natbib cite biblatex chapterbib lipsum layout balance flushend indentfirst abstract secsty sectsty tocloft fourier kpfonts libertine inconsolata cmbright fontspec textpos eso-pic everypage background draftwatermark caption ccaption '
                    'nopageno wrapfig a4 pslatex multibib stfloats dblfloatfix cuted epsfig typearea tgtermes ae epstopdf etoolbox-patches floatrow placeins'.split())
SETTINGS_1 = 'pagestyle thispagestyle linespread bibliographystyle setcitestyle bibpunct captionsetup geometry titleformat titlespacing hypersetup thanksref setstretch pagenumbering fancyhf fancyhead fancyfoot lhead rhead chead lfoot rfoot cfoot chead jmlrheading firstpageno ShortHeadings editor restylefloat floatstyle raggedbottomsection captionstyle DeclareCaptionStyle Received Accepted Published setcopyright copyrightyear acmYear acmDOI acmISBN acmPrice acmSubmissionID acmJournal acmConference acmBooktitle acmArticle acmVolume acmNumber acmMonth settopmatter received pdfinfo graphicspathnone preto apptocmd journalname journal volume issue publicationyear subtitlefont affiliationfont sisetupnone received revised accepted preprint pacs'.split()
SETTINGS_0 = 'nocopyright doublespacing onehalfspacing singlespacing linenumbers modulolinenumbers makeatletternone iccvfinalcopy cvprfinalcopy IEEEoverridecommandlockouts overrideIEEEmargins flushbottom raggedbottom sloppy onecolumn twocolumn nolinenumbers balance columnwidthnone'.split()
LENGTHS = 'textwidth textheight oddsidemargin evensidemargin topmargin headheight headsep footskip hoffset voffset parindent parskip columnsep paperwidth paperheight pdfpagewidth pdfpageheight pdfoutput pdfminorversion marginparwidth marginparsep baselineskip topskip textfloatsep floatsep intextsep dbltextfloatsep abovecaptionskip belowcaptionskip abovedisplayskip belowdisplayskip itemsep hsize vsize tabcolsep'.split()
SPACING = re.compile(r'\\(?:setlength|addtolength)\s*(?:\{\s*\\(?:%s)\s*\}|\\(?:%s)(?![A-Za-z]))\s*(?=\{)' % (('|'.join(LENGTHS),) * 2))
PLAIN_LENGTH = re.compile(r'(?m)\\(?:%s)(?![A-Za-z])[ \t]*=?[ \t]*-?[\d.]+[ \t]*(?:true)?(?:pt|em|ex|cm|mm|in|bp|pc)?(?:[ \t]*(?:plus|minus)[ \t]*-?[\d.]+[ \t]*(?:pt|em|ex|cm|mm|in))*[ \t]*' % '|'.join(LENGTHS))
STRETCH = re.compile(r'\\(?:renewcommand|def)\*?\s*\{?\\(?:baselinestretch|refname|headrulewidth|footrulewidth|shortauthors|bibfont|bibsection|floatpagefraction|topfraction|bottomfraction|textfraction|dbltopfraction|dblfloatpagefraction|thesection|thesubsection|thesubsubsection|thepage|abstractname|Authfont|Affilfont|figurename|tablename)\}?\s*(?=\{)')
PACKAGE = re.compile(r'\\(?:usepackage|RequirePackage)\s*(\[(?:[^\[\]]|\[[^\]]*\])*\])?\s*\{([^}]*)\}(?:\[[^\]]*\])?')


def out_of_ieee(body: str) -> str:
    """The commands that only IEEEtran has, in plain LaTeX. Every letter that they print stays."""
    body = re.sub(r'\\IEEEPARstart\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'\1\2', body)
    body = re.sub(r'\\appendices(?![A-Za-z])', r'\\appendix', body)
    body = re.sub(r'\\(?:IEEEtriggeratref|IEEEtriggercmd|enlargethispage)\*?\s*(?:\{(?:[^{}]|\{[^{}]*\})*\})|\\IEEEpeerreviewmaketitle(?![A-Za-z])', '', body)
    body = re.sub(r'\\(begin|end)\s*\{IEEEproof\}', r'\\\1{proof}', body)
    return re.sub(r'\\IEEEQEDhere(?![A-Za-z])', r'\\qedhere', re.sub(r'\\(?:IEEEQED|qed)(?:closed|open)?(?![A-Za-z])', r'\\qed', body))


def cut(source, start, end, out):
    out.append(re.sub(r'\s+', ' ', source[start:end]).strip()[:70])
    return source[:start] + source[end:]


def without_settings(pre, dropped):
    """The preamble without the lines that set the page, the fonts or the running heads of the old class."""
    for pattern in (SPACING, STRETCH):
        while m := pattern.search(pre):
            pre = cut(pre, m.start(), balanced(pre, m.end()), dropped)
    ones = re.compile(r'\\(%s)\*?(?![A-Za-z])\s*' % '|'.join(SETTINGS_1))
    pos = 0
    while m := ones.search(pre, pos):
        end = m.end()
        while pre[end:end + 1] in ('{', '['):
            end = balanced(pre, end, '{}' if pre[end] == '{' else '[]')
        if re.search(r'\\(?:(?:re)?newcommand|def|providecommand|let)\*?\s*\{?$', pre[:m.start()]) or end == m.end():
            pos = m.end()  # the author defines a command of this name
            continue
        pre = cut(pre, m.start(), end, dropped)
        pos = m.start()
    pre = PLAIN_LENGTH.sub(lambda m: dropped.append(m[0].strip()) or '', pre)
    return re.sub(r'\\(?:%s)(?![A-Za-z])' % '|'.join(SETTINGS_0), lambda m: dropped.append(m[0]) or '', pre)


def packages(pre, profile, venue, dropped):
    """The packages the text needs stay in their order; those of the page, of the class and of the old venue go."""
    seen, never = set(), PAGE_PACKAGES | set(venue) | set(profile.get('has', ()))

    def keep(m):
        names = [n.strip() for n in m[2].split(',') if n.strip()]
        stay = [n for n in names if n not in never and n not in seen]
        seen.update(stay)
        dropped.extend(n for n in names if n not in stay and n not in seen)
        options = re.sub(r'\b(?:latin\d+|ansinew|cp125\d|applemac)\b', 'utf8', m[1] or '') if 'inputenc' in stay else m[1] or ''
        return f'\\usepackage{options}{{{",".join(stay)}}}' if stay else ''
    return PACKAGE.sub(keep, pre), seen
