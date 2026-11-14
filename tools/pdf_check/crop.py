import sys,re,subprocess,csv,difflib,unicodedata,io
from PIL import Image
R={}
for g,c in [('بتثنیپيىئ','ب'),('جحخچ','ح'),('دذ','د'),('رزژ','ر'),('سش','س'),('صض','ص'),('طظ','ط'),('عغ','ع'),('فق','ف'),('کگك','ک'),('اأإآ','ا'),('وؤ','و'),('هةۀ','ه')]:
    for ch in g: R[ord(ch)]=c
def rasm(s): return re.sub(r'[^ء-يکی]','',unicodedata.normalize('NFC',s).translate(R)).replace('ء','').replace('ا','')
def crop(doc,page,query,out,pad=170):
    img=f'/tmp/pdf/{doc}/p{page:03d}.png'
    tsv=subprocess.run(['tesseract',img,'-','-l','ara','--psm','4','tsv'],capture_output=True,text=True).stdout
    lines={}
    for r in csv.DictReader(io.StringIO(tsv),delimiter='\t',quoting=csv.QUOTE_NONE):
        if r['level']!='5' or not r['text'].strip(): continue
        k=(r['block_num'],r['par_num'],r['line_num']); t,top,bot=lines.get(k,('',10**9,0))
        lines[k]=(t+' '+r['text'],min(top,int(r['top'])),max(bot,int(r['top'])+int(r['height'])))
    q=rasm(query); best=None
    for t,top,bot in lines.values():
        a=rasm(t)
        if len(a)<8: continue
        m=difflib.SequenceMatcher(None,q,a,autojunk=False).find_longest_match(0,len(q),0,len(a)).size
        if best is None or m>best[0]: best=(m,top,bot,t)
    im=Image.open(img); m,top,bot,t=best
    y0=max(0,top-pad); y1=min(im.height,bot+pad)
    c=im.crop((0,y0,im.width,y1)); 
    if c.width>1300: c=c.resize((1300,int(c.height*1300/c.width)))
    c.save(out); print(out,'page',page,'match',m,'y',y0,y1)
if __name__=='__main__':
    crop(sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4],int(sys.argv[5]) if len(sys.argv)>5 else 170)
