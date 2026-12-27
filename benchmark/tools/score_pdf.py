"""Independent text score: is the printed text of the original PDF also printed in the result PDF, and the other way round?
Shares no code with PaperMorph. usage: python score_pdf.py ORIGINAL.pdf RESULT.pdf [--show N]
Six words in a row must stand in the other PDF, letters only: hyphens, spaces, digits, capitals and line breaks do not count.
Text near a page break, float or formula can miss by chance, so runs of missing words are printed for a person to judge."""
import argparse,re,subprocess,unicodedata
W=6
def words(pdf):
    t=subprocess.run(['pdftotext','-enc','UTF-8',pdf,'-'],capture_output=True).stdout.decode('utf8','ignore')
    t=re.sub(r'[-\u00ad\u2010\u2011]\s*\n\s*','',unicodedata.normalize('NFKC',t))
    t=re.split(r'\n\s*(?:R\s?EFERENCES|References|Bibliography|Literature cited|R\s?eferences)\s*\n',t)   # the style of the list changes by design; check_parts compares it
    t=max(t,key=len) if len(t)>2 else ' '.join(t)
    return [w for w in (re.sub(r'[^a-z]','',x) for x in unicodedata.normalize('NFKD',t.lower()).split()) if len(w)>1]
def score(a,b):
    A,B=words(a),words(b); S=''.join(B); ok=[False]*len(A)
    for i in range(len(A)-W+1):
        if ''.join(A[i:i+W]) in S: ok[i:i+W]=[True]*W
    runs,cur=[],[]
    for w,k in zip(A+[''],ok+[True]):
        if k:
            if len(cur)>=W: runs.append(' '.join(cur))
            cur=[]
        else: cur.append(w)
    return len(A),sum(ok),runs
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('a');p.add_argument('b');p.add_argument('--show',type=int,default=10);x=p.parse_args()
    for name,(n,k,runs) in (('original text found in result',score(x.a,x.b)),('result text found in original',score(x.b,x.a))):
        print(f'{name}: {100*k/max(n,1):.1f}% of {n} words; {len(runs)} runs not found')
        for r in runs[:x.show]: print('   ',r[:220])
