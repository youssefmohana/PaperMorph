"""Added after part B: hide ONE small change in a finished paper (the results of plain Claude) and see whether PaperMorph's checkers report it.
Seeded; caught = the checkers print a line that they do not print for the unchanged result."""
import json,random,re,shutil,subprocess,sys,pathlib,tempfile,concurrent.futures as cf
sys.stdout.reconfigure(encoding='utf8')
R=pathlib.Path(__file__).resolve().parents[2]/'scripts';S=json.load(open('set-final.json',encoding='utf8'))
WORD=r'(?<=[a-z] )([a-z]{5,12})(?= [a-z])'
def pick(r,s,p,f=0): 
    m=[x for x in re.finditer(p,s,f)]; return r.choice(m) if m else None
def put(s,m,new): return s[:m.start(1)]+new+s[m.end(1):]
KINDS={
 'a digit in a number':lambda r,s:(m:=pick(r,s,r'(?<=[ (])(\d+\.\d+)(?=[ ,.)%]| \$)')) and put(s,m,m[1][:-1]+str((int(m[1][-1])+1)%10)),
 'a word replaced':lambda r,s:(m:=pick(r,s,WORD)) and put(s,m,'various'),
 'a word removed':lambda r,s:(m:=pick(r,s,WORD+r'')) and put(s,m,''),
 '"not" added':lambda r,s:(m:=pick(r,s,r'(?<=[a-z] )(is|are|can)(?= [a-z])')) and put(s,m,m[1]+' not'),
 'a sentence removed':lambda r,s:(m:=pick(r,s,r'(?<=[a-z]\. )([A-Z][A-Za-z ,]{40,160}\.)(?= [A-Z])')) and put(s,m,''),
 'a "better" word order':lambda r,s:(m:=pick(r,s,r'(?<=[a-z] )([a-z]{4,10} [a-z]{4,10})(?= [a-z])')) and put(s,m,' '.join(reversed(m[1].split()))),
 'a citation swapped':lambda r,s:(m:=pick(r,s,r'\\cite\{([^{},]+)\}')) and put(s,m,r.choice([k for k in set(re.findall(r'\\cite\{([^{},]+)\}',s)) if k!=m[1]])),
 'a sign in a formula':lambda r,s:(m:=pick(r,s,r'(?<=[a-zA-Z0-9}] )([+-])(?= [a-zA-Z0-9\\])')) and put(s,m,{'+':'-','-':'+'}[m[1]]),
}
def lines(src,main):
    out=set()
    for a in (['check_text.py',src,main,'--with-refs'],['check_parts.py',src,main]):
        p=subprocess.run([sys.executable,R/a[0],*map(str,a[1:])],capture_output=True,text=True,encoding='utf8',errors='replace');out|=set(p.stdout.splitlines())
    return out
def one(job):
    a,kind,n=job;src=(pathlib.Path('docx/21982869.docx') if a=='word' else pathlib.Path('set')/a/S[a]['main']).resolve()
    t=pathlib.Path(tempfile.mkdtemp())/'x';shutil.copytree(f'B/runs/{a}-p/result',t);f=t/'main.tex';s=f.read_text('utf8');i=s.find('\\section')
    if kind is None: return job,lines(src,f),''
    new=KINDS[kind](random.Random(f'{a}{kind}{n}'),s[i:])
    if not new or new==s[i:]: return job,None,''
    f.write_text(s[:i]+new,'utf8');return job,lines(src,f),''
P=['2403.01207','2403.01223','2403.01226','2403.01227','word']
with cf.ThreadPoolExecutor(4) as ex:
    base={j[0]:l for j,l,_ in ex.map(one,[(a,None,0) for a in P])};res={}
    for (a,k,n),l,_ in ex.map(one,[(a,k,n) for a in P for k in KINDS for n in (1,2)]):
        if l is None: continue
        ok=bool({x for x in l-base[a] if not x.startswith('blocks compared')});res.setdefault(k,[]).append(ok);ok or print('MISSED',a,k,n,flush=True)
for k,v in res.items(): print(f'{k}: {sum(v)}/{len(v)}')
print('ALL',sum(map(sum,res.values())),'/',sum(map(len,res.values())));json.dump(res,open('B/hidden.json','w'),indent=1)
