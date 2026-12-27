"""Page sheets of both results of a paper under the names X and Y, in random order. The key stays outside the folder of the judge."""
import json,os,random,sys,subprocess,pathlib,shutil
from PIL import Image
B=pathlib.Path(os.environ.get('ROUND','B'));J=B/sys.argv[1];J.mkdir()  # sys.argv: folder of this judge, then the papers
key={};r=random.SystemRandom()
for a in sys.argv[2:]:
    s=['k','p'];r.shuffle(s);key[a]=dict(zip('XY',s))
    for n,k in key[a].items():
        d=J/f'{a}-{n}';d.mkdir();subprocess.run(['pdftoppm','-r','80','-png',str(B/f'runs/{a}-{k}/result/main.pdf'),str(d/'p')],check=True)
        P=[Image.open(p).convert('RGB') for p in sorted(d.glob('p*.png'))]
        for i in range(0,len(P),6):
            g=P[i:i+6];w,h=g[0].size;S=Image.new('RGB',(3*w+20,2*h+10),'gray')
            for q,im in enumerate(g): S.paste(im,((q%3)*(w+10),(q//3)*(h+10)))
            S.save(d/f'sheet-{i//6+1}.png')
        for p in d.glob('p-*.png'): p.unlink()
json.dump(key,open(B/f'key-{sys.argv[1]}.json','w'))
