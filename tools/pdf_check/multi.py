import sys,re,json,difflib,glob,unicodedata
sys.argv=[sys.argv[0]]+sys.argv[1:]
exec(open('cmp.py').read().split("md=[(w,n,t,skel(w))")[0])
R={}
for g,c in [('بتثنیپيىئ','ب'),('جحخچ','ح'),('دذ','د'),('رزژ','ر'),('سش','س'),('صض','ص'),('طظ','ط'),('عغ','ع'),('فق','ف'),('کگك','ک'),('اأإآ','ا'),('وؤ','و'),('هةۀ','ه')]:
    for ch in g: R[ord(ch)]=c
def rasm(s): return re.sub(r'[^ء-يکی]','',unicodedata.normalize('NFC',s).translate(R)).replace('ء','').replace('ا','')   # alef is often dropped by this scan
mdpath=sys.argv[1]; dirs=sys.argv[2].split(','); thr=float(sys.argv[3])
md=[(w,n,t,rasm(w)) for w,n,t in md_words(mdpath)]; md=[x for x in md if x[3]]
flag=[0]*len(md); ev=[[] for _ in md]; page=[0]*len(md)
for d in dirs:
    oc=[(w,p,rasm(w)) for w,p in ocr_words(d)]; oc=[x for x in oc if x[2]]
    sm=difflib.SequenceMatcher(None,[x[3] for x in md],[x[2] for x in oc],autojunk=False)
    eq=0
    for tag,i1,i2,j1,j2 in sm.get_opcodes():
        if tag=='equal':
            eq+=i2-i1
            for k in range(i2-i1): page[i1+k]=oc[j1+k][1]
            continue
        if tag=='insert': continue
        a=''.join(x[3] for x in md[i1:i2]); b=''.join(x[2] for x in oc[j1:j2])
        # char-level: mark md words whose characters are mostly unmatched
        cm=difflib.SequenceMatcher(None,a,b,autojunk=False)
        matched=[False]*len(a)
        for blk in cm.get_matching_blocks():
            for k in range(blk.size): matched[blk.a+k]=True
        pos=0
        for i in range(i1,i2):
            L=len(md[i][3]); m=sum(matched[pos:pos+L])/L; pos+=L
            if m<thr:
                flag[i]+=1; ev[i].append(' '.join(x[0] for x in oc[j1:j2])[:140])
    print(d,'equal',eq,'of',len(md),file=sys.stderr)
n=len(dirs); i=0; out=[]
while i<len(md):
    if flag[i]==n:
        j=i
        while j<len(md) and (flag[j]==n or (j+1<len(md) and flag[j+1]==n and flag[j]>=n-1)): j+=1
        pg=next((page[k] for k in range(i,-1,-1) if page[k]),0)
        out.append(dict(line=md[i][1],page=pg,table=md[i][2],md=' '.join(x[0] for x in md[i:j]),ctx=' '.join(x[0] for x in md[max(0,i-5):i]),ocr=ev[i]))
        i=j
    else: i+=1
json.dump(out,open(sys.argv[4],'w'),ensure_ascii=False,indent=0)
print(len(out),'candidates;', sum(1 for o in out if not o['table']),'outside tables')
