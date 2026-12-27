"""Take papers in list order until N pass the rule. Downloads one at a time; builds three at a time."""
import json,re,sys,time,tarfile,io,shutil,subprocess,urllib.request,pathlib,hashlib,concurrent.futures as cf
sys.stdout.reconfigure(encoding='utf8')
N=int(sys.argv[1]);B=pathlib.Path('.').resolve();ids=list(json.load(open('list.json')))
def nocom(s): return re.sub(r'(?<!\\)%.*','',s)
def judge(a,d):
    src=B/'set'/a
    if d[:2]!=b'\x1f\x8b': return 'skip: no LaTeX archive'
    try:
        t=tarfile.open(fileobj=io.BytesIO(d)); src.mkdir(parents=True,exist_ok=True); t.extractall(src,filter='data')
    except Exception as e: return f'skip: single file or bad archive'
    tex={p:nocom(p.read_text('utf8','ignore')) for p in src.rglob('*.tex')}
    main=[p for p,s in tex.items() if re.search(r'\\documentclass',s) and '\\begin{document}' in s]
    if len(main)!=1: return f'skip: {len(main)} main files'
    if re.search(r'\\documentclass(\[[^]]*\])?\s*\{IEEEtran',tex[main[0]]): return 'skip: already IEEE'
    b=B/'orig'/a; shutil.copytree(src,b,dirs_exist_ok=True); rel=main[0].relative_to(src); cwd=(b/rel).parent
    try: subprocess.run(['latexmk','-pdf','-interaction=nonstopmode','-f',rel.name],cwd=cwd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=150)
    except subprocess.TimeoutExpired: return 'skip: build too slow'
    log=(cwd/rel.stem).with_suffix('.log') if '.' not in rel.stem else cwd/(rel.stem+'.log')
    pdf=cwd/(rel.stem+'.pdf')
    if not pdf.exists(): return 'skip: does not build here'
    err=re.findall(r'(?m)^!.*',log.read_text('latin1'))
    if err: return 'skip: build errors: '+err[0][:60]
    pages=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',str(pdf)],capture_output=True,text=True,errors='replace').stdout)[1])
    if not 6<=pages<=30: return f'skip: {pages} pages'
    refs=max([len(re.findall(r'\\bibitem|\\entry\{',p.read_text('utf8','ignore'))) for p in [*cwd.glob('*.bbl'),main[0]]]+[0])
    if refs<15: return f'skip: {refs} references'
    return {'main':rel.as_posix(),'pages':pages,'refs':refs}
state={};f=B/'set.json'
if f.exists(): state=json.loads(f.read_text('utf8'))
with cf.ThreadPoolExecutor(3) as ex:
    fut={}
    for a in ids:
        if a in state: continue
        for k in [k for k in fut if fut[k].done()]:
            state[k]=fut.pop(k).result(); print(k,state[k],flush=True); f.write_text(json.dumps(dict(sorted(state.items())),indent=1),'utf8')
        if sum(isinstance(v,dict) for v in state.values())>=N: break
        while len(fut)>=5: time.sleep(1); [state.__setitem__(k,fut.pop(k).result()) or print(k,state[k],flush=True) for k in list(fut) if fut[k].done()]
        try: d=urllib.request.urlopen(urllib.request.Request('https://arxiv.org/e-print/'+a,headers={'User-Agent':'paper-format-benchmark/1.0'}),timeout=60).read()
        except Exception as e: state[a]='skip: download '+str(e)[:40]; continue
        fut[a]=ex.submit(judge,a,d); time.sleep(3)
    for k in list(fut): state[k]=fut[k].result(); print(k,state[k],flush=True)
f.write_text(json.dumps(dict(sorted(state.items())),indent=1),'utf8')
print('TAKEN',sum(isinstance(v,dict) for v in state.values()),'of',len(state))
