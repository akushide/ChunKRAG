import sys, re, json, difflib, glob, unicodedata
MAP = {ord(a): b for a, b in {'گ':'ک','پ':'ب','چ':'ج','ژ':'ز','ي':'ی','ى':'ی','ئ':'ی','أ':'ا','إ':'ا','آ':'ا','ٱ':'ا','ؤ':'و','ة':'ه','ۀ':'ه','ك':'ک'}.items()}
def skel(w):
    w = unicodedata.normalize('NFC', w).translate(MAP)
    return re.sub(r'[^ء-يکی]', '', w).replace('ء','')
def md_words(path):
    out=[]; in_code=False; buf=[]; start=0
    for no,l in enumerate(open(path,encoding='utf-8').read().replace('\r','').split('\n'),1):
        s=l.strip()
        if s.startswith('```'):
            if in_code:
                try:
                    j=json.loads('\n'.join(buf))
                    def leaves(o):
                        if isinstance(o,dict):
                            for k,v in o.items():
                                if k not in('table_id','type','chapter','article'): yield from leaves(v)
                        elif isinstance(o,list):
                            for x in o: yield from leaves(x)
                        elif isinstance(o,str): yield o
                    for cell in leaves(j):
                        for w in cell.split(): out.append((w,start,True))
                except Exception as e: print('badjson',start)
            in_code=not in_code; buf=[]; start=no; continue
        if in_code: buf.append(l); continue
        if s.startswith('<!--') or re.match(r'^\s*-\s*\[.*\]\(#',s): continue
        s=re.sub(r'^#+\s*','',s).replace('**','')
        if s.startswith('|'): s=s.replace('|',' ')
        for w in s.split(): out.append((w,no,s.startswith('|')))
    return out
def ocr_words(d):
    out=[]
    for f in sorted(glob.glob(d+'/p*.txt')):
        p=int(re.search(r'p(\d+)',f).group(1))
        for w in open(f,encoding='utf-8').read().split(): out.append((w,p))
    return out
md=[(w,n,t,skel(w)) for w,n,t in md_words(sys.argv[1])]; md=[x for x in md if len(x[3])>=1]
oc=[(w,p,skel(w)) for w,p in ocr_words(sys.argv[2])]; oc=[x for x in oc if len(x[2])>=1]
print('md words',len(md),'ocr words',len(oc),file=sys.stderr)
sm=difflib.SequenceMatcher(None,[x[3] for x in md],[x[2] for x in oc],autojunk=False)
res=[]
for tag,i1,i2,j1,j2 in sm.get_opcodes():
    if tag=='equal': continue
    a=''.join(x[3] for x in md[i1:i2]); b=''.join(x[2] for x in oc[j1:j2])
    r=difflib.SequenceMatcher(None,a,b,autojunk=False).ratio() if a and b else 0.0
    line=md[i1][1] if i1<len(md) else md[-1][1]; page=oc[j1][1] if j1<len(oc) else oc[-1][1]
    res.append(dict(tag=tag,line=line,page=page,ratio=round(r,2),la=len(a),lb=len(b),table=any(x[2] for x in md[i1:i2]),
        md=' '.join(x[0] for x in md[i1:i2]),ocr=' '.join(x[0] for x in oc[j1:j2]),
        ctx=' '.join(x[0] for x in md[max(0,i1-4):i1])))
json.dump(res,open(sys.argv[3],'w'),ensure_ascii=False,indent=0)
eq=sum(i2-i1 for t,i1,i2,j1,j2 in sm.get_opcodes() if t=='equal'); print('equal md words',eq,'of',len(md),file=sys.stderr)
# line->page map
lp={}
for t,i1,i2,j1,j2 in sm.get_opcodes():
    if t=='equal':
        for k in range(i2-i1): lp.setdefault(md[i1+k][1],oc[j1+k][1])
json.dump(lp,open(sys.argv[3]+'.lp','w'))
