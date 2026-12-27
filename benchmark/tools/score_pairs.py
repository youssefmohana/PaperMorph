"""Part B: every score of one paper, for both sides, by the same code. usage: score_pairs.py ID... (round 1: folder B; round 2: ROUND=R2 score_pairs.py ID...)"""
import json,os,re,shutil,subprocess,sys,pathlib,tempfile
sys.stdout.reconfigure(encoding='utf8');sys.path.insert(0,str(pathlib.Path(__file__).parent));import score_pdf
R=pathlib.Path(__file__).resolve().parents[2]/'scripts';S=json.load(open('set-final.json',encoding='utf8'))
B=os.environ.get('ROUND','B')
out={}
def run(*a,cwd=None): 
    p=subprocess.run([str(x) for x in a],cwd=cwd,capture_output=True,text=True,encoding='utf8',errors='replace');return p.stdout+p.stderr
for a in sys.argv[1:]:
    src=pathlib.Path('docx/21982869.docx') if a=='word' else pathlib.Path('set')/a/S[a]['main']
    opdf='B/wordpages/p/21982869.pdf' if a=='word' else str((pathlib.Path('orig')/a/S[a]['main']).with_suffix('.pdf'))
    for k in 'kp':
        d=pathlib.Path(f'{B}/runs/{a}-{k}/result');t=pathlib.Path(tempfile.mkdtemp())/'x'
        shutil.copytree(d,t,ignore=shutil.ignore_patterns('main.pdf','*.aux','*.log','*.bbl','*.blg','*.out'))
        run('latexmk','-pdf','-interaction=nonstopmode','-f','main.tex',cwd=t);log=(t/'main.log').read_text('latin1')
        r={'errors':len(re.findall(r'(?m)^!',log)),'undefined':len(re.findall(r"(?:Citation|Reference) `[^']+' on page",log)),'wide_over_5pt':sum(float(x)>5 for x in re.findall(r'Overfull \\hbox \(([\d.]+)pt',log)),
           'pages':int(re.search(r'\((\d+) pages?',log.replace('\n',''))[1])}
        n,h,x=score_pdf.score(opdf,str(t/'main.pdf'));r['found']=round(100*h/n,1);n,h,y=score_pdf.score(str(t/'main.pdf'),opdf);r['back']=round(100*h/n,1);r['runs_lost'],r['runs_new']=x,y
        o=run(sys.executable,R/'check_text.py',src,d/'main.tex','--with-refs');m=re.search(r'compared (\d+) \| changed (\d+) \| missing (\d+) \| moved (\d+) \| added (\d+)',o);r['checker']=m and [int(m[i]) for i in range(1,6)]
        q=run(sys.executable,R/'check_parts.py',src,d/'main.tex');r['parts']=re.findall(r'(\w[\w ]+?) (\d+ -> \d+)',q);(pathlib.Path(B)/f'{a}-{k}-check.txt').write_text(o+'\n=====\n'+q,'utf8')
        out[f'{a}-{k}']=r;print(a,k,{z:v for z,v in r.items() if 'runs' not in z})
json.dump(out,open(f'{B}/scores-{sys.argv[1]}.json','w'),indent=1)
