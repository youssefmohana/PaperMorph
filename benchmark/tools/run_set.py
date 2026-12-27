"""Part A: PaperMorph's scripts alone. usage, in the folder made by collect.py: python run_set.py SET_JSON OUT TEMPLATE_FOLDER id id ...  (the folder holds IEEEtran.cls)"""
import json,re,subprocess,sys,pathlib,time,concurrent.futures as cf
sys.stdout.reconfigure(encoding='utf8')
B=pathlib.Path('.').resolve();S=json.load(open(sys.argv[1]));O=pathlib.Path(sys.argv[2]).resolve();H=pathlib.Path(__file__).resolve().parent;R=H.parents[1];T=pathlib.Path(sys.argv[3]).resolve()
sys.path.insert(0,str(H));import score_pdf
def sh(*a,t=400):
    try: p=subprocess.run([sys.executable,*map(str,a)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=t); return p.returncode,p.stdout+p.stderr
    except subprocess.TimeoutExpired: return 99,'TIMEOUT'
def one(a):
    t=time.time();d=O/a;d.mkdir(parents=True);src=B/'set'/a/S[a]['main'];r={'id':a};root=B/'set'/a
    ro=['--root',root] if src.parent!=root else []
    steps=[('start',[R/'scripts/morph.py','start',src,T/'IEEEtran.cls','-o',d/'w',*ro]),('write',[R/'scripts/write_latex.py',d/'w/paper.json','-o',d/'out','--cite','cite','--columns','2']),
      ('assemble',[H/'assemble_ieee.py',d/'out',T]),('fit',[R/'scripts/fit_equations.py',d/'out/main.tex']),('check',[R/'scripts/morph.py','check',d/'w',d/'out/main.tex'])]
    for n,c in steps:
        code,o=sh(*c);(d/f'{n}.txt').write_text(o,'utf8')
        if code and n not in('check',) and not(n=='fit'): r['stopped']=n+': '+(o.strip().splitlines() or ['?'])[-1][:150];return r
    g=lambda p,s=o:(re.search(p,s) or [None,None])[1]
    m=re.search(r'blocks compared (\d+) \| changed (\d+) \| missing (\d+) \| moved (\d+) \| added (\d+)',o)
    r.update(blocks=m and int(m[1]),chg=m and [int(m[i]) for i in(2,3,4,5)],unk=g(r'(?m)^NOT CHECKED:.*?: (\\.*)$'),refs=g(r'references (\d+ -> \d+)'),cites=g(r'citations (\d+ -> \d+)'),
      parts=g(r'(?m)^problems: (\d+)'),err=len(re.findall(r'(?m)^ERROR',o)),undef=len(re.findall(r'(?m)^UNDEFINED',o)),wide=len(re.findall(r'(?m)^TOO WIDE',o)))
    pdf=d/'w/pages-1/build/main.pdf';orig=B/'orig'/a/S[a]['main'];orig=orig.with_name(orig.stem+'.pdf')
    if pdf.exists(): 
        for k,(n,h,x) in (('found',score_pdf.score(str(orig),str(pdf))),('back',score_pdf.score(str(pdf),str(orig)))): r[k]=round(100*h/max(n,1),1);(d/f'{k}.txt').write_text('\n'.join(x),'utf8')
    r['s']=round(time.time()-t);return r
with cf.ThreadPoolExecutor(3) as ex:
    res=[]
    for r in ex.map(one,sys.argv[4:]): print(json.dumps(r,ensure_ascii=False),flush=True);res.append(r)
(O/f'result-{int(time.time())}.json').write_text(json.dumps(res,indent=1,ensure_ascii=False),'utf8')
