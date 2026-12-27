"""Test only: put a draft of write_latex.py into an IEEEtran main file."""
import json,re,shutil,sys
from pathlib import Path
out,tpl=Path(sys.argv[1]),Path(sys.argv[2])
rep=json.loads((out/'write_report.json').read_text(encoding='utf-8'))
parts=re.split(r'(?m)^% (title|subtitle|author|abstract|keywords)\n',(out/'front.tex').read_text(encoding='utf-8'))[1:]
f={}
for k,v in zip(parts[::2],parts[1::2]): f.setdefault(k,[]).append(v.strip())
pk=[p for p in rep['packages']]
use='\n'.join('\\usepackage%s{%s}'%(m[0],m[1]) for m in (re.match(r'(\[.*\])?(.*)',p).groups(default='') for p in pk if 'hyperref' not in p))
bib='\\input{references}' if (out/'references.tex').exists() else '\\bibliographystyle{IEEEtran}\n\\bibliography{references}'
shutil.copy(tpl/'IEEEtran.cls',out)
for p in (out/'sections').iterdir(): p.write_text(p.read_text(encoding='utf-8').replace('\\appendix\n','\\appendices\n'),encoding='utf-8')
(out/'main.tex').write_text('\\documentclass[journal]{IEEEtran}\n'+use+'\n\\usepackage{bm,cite,url,hyperref}\n'+('\\input{paper-setup}\n' if (out/'paper-setup.tex').exists() else '')+'\\begin{document}\n\\title{%s}\n\\author{%s}\n\\maketitle\n\\begin{abstract}\n%s\n\\end{abstract}\n'%(f.get('title',[''])[0],'\\\\ '.join(f.get('author',[])),'\n\n'.join(f.get('abstract',[])))
 +('\\begin{IEEEkeywords}\n%s\n\\end{IEEEkeywords}\n'%f['keywords'][0] if 'keywords' in f else '')+'\n'.join('\\input{sections/%s}'%s for s in rep['sections'])+'\n'+bib+'\n\\end{document}\n',encoding='utf-8')
