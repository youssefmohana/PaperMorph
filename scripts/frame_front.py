"""Take the title block of a LaTeX paper apart: title, abstract and keywords word for word, and the source of everything else."""
import re

from tex_source import balanced

BODY_START = re.compile(r'\\(?:section|chapter|part)\*?\s*(?:\[[^\]]*\]\s*)?\{|\\IEEEPARstart|\\begin\s*\{thebibliography\}')
ENDS = re.compile(r'\\maketitle\b|\\end\s*\{(?:abstract|keywords?|frontmatter|IEEEkeywords|CCSXML|titlepage|highlights)\}|\\end@?twocolumnfalse')
WRAP = re.compile(r'\\(?:begin|end)\s*\{(?:frontmatter|titlepage)\}|\\maketitle\b|\\(?:thispagestyle|pagestyle)\s*\{\w*\}|\\(?:newpage|clearpage|flushbottom|linenumbers)\b')
KEYWORD = r'(?:keywords?|IEEEkeywords|Keywords|kwd|indexterms)'


def command(source, name):
    """(start, end, content) of \\name[..]{content}, or None."""
    m = re.search(r'\\%s\*?(?![A-Za-z])\s*(?:\[[^\]]*\]\s*)?(?=\{)' % name, source)
    return (m.start(), balanced(source, m.end()), source[m.end() + 1:balanced(source, m.end()) - 1]) if m else None


def environment(source, name):
    m = re.search(r'\\begin\s*\{(%s)\}\s*(?:\[[^\]]*\])?(.*?)\\end\s*\{\1\}' % name, source, re.S)
    return (m.start(), m.end(), m[2]) if m else None


def take(source, *finders):
    for finder, name in finders:
        if found := finder(source, name):
            return source[:found[0]] + source[found[1]:], found[2].strip()
    return source, ''


def end_of_front(body):
    """Where the title block ends: behind the last of \\maketitle, abstract and keywords that stands before the first section."""
    first = BODY_START.search(body)
    limit = first.start() if first else len(body)
    ends = [m.end() for m in ENDS.finditer(body, 0, limit)]
    for name in ('abstract', KEYWORD):
        if (found := command(body[:limit], name)):
            ends.append(found[1])
    return max(ends, default=0)


def split_front(pre, body):
    """(preamble, body, parts): parts has title, abstract, keywords and rest, the source an agent turns into the author block."""
    at = end_of_front(body)
    front, body = body[:at], body[at:]
    moved = []
    names = r'(?:title|author|affiliations|affiliation|affil|address|institute|email|date|thanks|abstract|keywords?|subtitle|titlerunning|authorrunning|corref|cortext|icmltitle|orcidlink)'
    while m := re.search(r'(?<![{\w])\\%s\*?(?![A-Za-z])\s*(?:\[[^\]]*\]\s*)?(?=\{)' % names, pre):
        end = balanced(pre, m.end())
        if re.search(r'\\(?:(?:re|provide)?(?:new)?command|def|let)\*?\s*\{?$', pre[:m.start()]):
            break
        moved.append(pre[m.start():end])
        pre = pre[:m.start()] + pre[end:]
    front = '\n'.join(moved) + '\n' + front
    if found := environment(pre, 'abstract'):  # some classes want it before the document begins
        front, pre = pre[found[0]:found[1]] + '\n' + front, pre[:found[0]] + pre[found[1]:]
    parts = {}
    front, parts['keywords'] = take(front, (environment, KEYWORD), (command, KEYWORD))
    front, parts['abstract'] = take(front, (environment, 'abstract'), (command, 'abstract'))
    inner, more = take(parts['abstract'], (environment, KEYWORD), (command, KEYWORD))
    if more:
        parts['abstract'], parts['keywords'] = inner, more
    typed = re.search(r'(?:\\noindent\s*)?(?:\\textbf\s*\{|\{\s*\\(?:bf|bfseries|it|em)(?![A-Za-z])\s*)\s*(?:Keywords?|Key words|Index Terms)\s*[:.]?\s*\}\s*[:.]?\s*', parts['abstract'], re.I)
    if typed and not parts['keywords']:  # the author typed the word; the class prints it
        parts['keywords'], parts['abstract'] = parts['abstract'][typed.end():].strip(), re.sub(r'(?:\\\\|\\(?:par|smallskip|medskip|bigskip)(?![A-Za-z])|\s)+$', '', parts['abstract'][:typed.start()])
    parts['abstract'] = re.sub(r'^(?:\\noindent\s*)?(?:\\textbf\s*\{|\{\s*\\(?:bf|bfseries|it|em)(?![A-Za-z])\s*)\s*Abstract\s*[:.]?\s*\}\s*[:.]?\s*', '', parts['abstract'], flags=re.I)
    front, parts['title'] = take(front, (command, 'title'), (command, 'icmltitle'))
    parts['title'] = re.sub(r'\\[vh]space\*?\s*\{[^{}]*\}|\\(?:LARGE|Large|large|huge|Huge|bf|bfseries|normalsize)(?![A-Za-z])\s*', '', parts['title']).strip()
    parts['title'] = re.sub(r'\s*\\\\(?:\[[^\]]*\])?\s*', lambda m: '' if parts['title'][:m.start()].endswith('-') else ' ', parts['title'])  # the new class breaks the lines itself
    front = re.sub(r'\\title(?:running)?\s*\{\s*\}|\\date\s*\{\s*(?:\\today)?\s*\}', '', WRAP.sub('', front))
    parts['rest'] = re.sub(r'\n\s*\n+', '\n', re.sub(r'\\[vh]space\*?\s*\{[^{}]*\}', '', front)).strip()
    return pre, body, parts
