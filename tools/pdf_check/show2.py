import json,sys,re,unicodedata
R={}
for g,c in [('بتثنیپيىئ','ب'),('جحخچ','ح'),('دذ','د'),('رزژ','ر'),('سش','س'),('صض','ص'),('طظ','ط'),('عغ','ع'),('فق','ف'),('کگك','ک'),('اأإآ','ا'),('وؤ','و'),('هةۀ','ه')]:
    for ch in g: R[ord(ch)]=c
def rasm(s): return re.sub(r'[^ء-يکی]','',unicodedata.normalize('NFC',s).translate(R)).replace('ء','')
NOISE=re.compile('ميدان|ونك|برزيل|دكتر|قائم|امنا|تلفن|تلقن|نشانى|وزار|مركز|نشست|يستى|نمابر|تماير|تمابر|مميز|هيات|[A-Za-z]|حرفه')
r=json.load(open(sys.argv[1])); mode=sys.argv[2]
n=0
for x in r:
    if mode=='rep' and x['tag']=='replace':
        a,b=rasm(x['md']),rasm(x['ocr'])
        if a==b or not a: continue
        if NOISE.search(x['ocr']) or x['lb']>3*x['la']+6: continue
        import difflib
        rr=difflib.SequenceMatcher(None,a,b).ratio()
        if rr>=0.86 and len(a)>=6: continue     # one-letter OCR slip in a long word
        n+=1; print(f"L{x['line']} p{x['page']} {rr:.2f}{' T' if x['table'] else ''} | {x['ctx'][-30:]} [[{x['md'][:120]}]] <> {x['ocr'][:120]}")
    if mode=='ins' and x['tag']=='insert' and x['lb']>=int(sys.argv[3]):
        t=x['ocr']
        if len(NOISE.findall(t))>=2 and x['lb']<400: continue
        n+=1; print(f"L{x['line']} p{x['page']} +{x['lb']} | after: {x['ctx'][-40:]} || {t[:300]}")
    if mode=='del' and x['tag']=='delete' and x['la']>=3:
        n+=1; print(f"L{x['line']} p{x['page']} | {x['ctx'][-40:]} [[{x['md'][:150]}]]")
print(n)
