"""maps/catalog.json(메뉴용 가벼운 목록)과 썸네일(thumb.svg)을 만들어요.
지도를 추가·수정한 뒤 이 파일을 한 번 실행하세요:  python3 tools/build-catalog.py"""
import json,os,re,hashlib
R=os.path.join(os.path.dirname(__file__),'..','maps')
HEAVY={'names','labels','regionOf','seats','presets','seatNotes','partyNotes'}
def thumb(svgpath,out,w):
    s=open(svgpath).read()
    tol=max(1.5,w/320)
    def simp(d):
        out=[];
        for part in re.split(r'(?=[Mm])',d):
            nums=re.findall(r'-?\d+\.?\d*',part)
            if not part.strip(): continue
            if part[0]!='M' or not re.fullmatch(r'[MLZ\d\s.,\-]*',part): return None
            pts=list(zip(map(float,nums[0::2]),map(float,nums[1::2])))
            if len(pts)<3: continue
            from shapely.geometry import LineString
            ring=LineString(pts+[pts[0]]).simplify(tol,preserve_topology=False)
            keep=list(ring.coords)[:-1]
            if len(keep)>=3 and LineString(keep+[keep[0]]).length>tol*2: out.append('M'+' '.join(f'{x:.0f} {y:.0f}' for x,y in keep)+'Z')
        return ''.join(out)
    head=s[:s.index('<path')] if '<path' in s else None
    if head is None: return False
    paths=re.findall(r'<path\b[^>]*?\bd="([^"]+)"[^>]*/?>',s)
    ds=[simp(d) for d in paths]
    if any(x is None for x in ds): return False
    m=re.search(r'viewBox="([^"]+)"',s); vb=m.group(1) if m else f'0 0 {w} {w}'
    g=re.search(r'<g\b[^>]*>',s); gopen=g.group(0) if g else '<g fill="#1a3a40" stroke="#d86a78" stroke-width="1">'
    open(out,'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{gopen}<path d="'+''.join(ds)+'"/></g></svg>')
    return True
idx=json.load(open(os.path.join(R,'index.json')))
cat=[];done={};thash={};spack={};tpack={};bund={}
for e in idx['maps']:
    f=e['folder']; mp=os.path.join(R,f,'map.json'); m=json.load(open(mp))
    if m.get('id')!=e['id']: raise SystemExit(f"{mp}: id가 '{e['id']}'이어야 해요 (메뉴에서 안 열려요)")
    svgrel=m.get('svg','map.svg'); svgp=os.path.normpath(os.path.join(R,f,svgrel))
    h=hashlib.md5(open(mp,'rb').read()+open(svgp,'rb').read()).hexdigest()[:8]
    light={k:v for k,v in m.items() if k not in HEAVY}
    # 메뉴의 '선거구 n · n석' 계산값
    seats=m.get('seats',{}); ds=m.get('defaultSeats',1); hid=set(m.get('hideIds',[]))
    vs={}
    for v in m.get('views',[]):
        n=t=0
        for i in m.get('names',{}):
            if i in hid: continue
            r=(m.get('regionOf') or {}).get(i)
            if r and r not in v['regions']: continue
            n+=1; t+=(seats[i] if i in seats else (ds or 1))
        vs[v['key']]=[n,t]
    light['vstat']=vs
    tp=svgp[:-len('map.svg')]+'thumb.svg' if svgp.endswith('map.svg') else None
    if tp and os.path.exists(os.path.join(os.path.dirname(svgp),'.nothumb')): tp=None
    if tp:
        if tp not in done:
            done[tp]=thumb(svgp,tp,m.get('width',1000))
            if done[tp]:  # 똑같은 썸네일은 하나만 두고 같이 써요 (파일 수 아끼기)
                hx=hashlib.md5(open(tp,'rb').read()).hexdigest()
                if hx in thash: os.remove(tp); done[tp]=thash[hx]
                else: thash[hx]=tp; done[tp]=tp
        if done[tp]: light['thumb']=os.path.relpath(done[tp],os.path.join(R,f)).replace(os.sep,'/')
    bk=re.sub(r'[^0-9A-Za-z]+','-',m.get('menuCountry') and ('c'+hashlib.md5(m['menuCountry'].encode()).hexdigest()[:8]) or m.get('id',e['id']))
    bund.setdefault(bk,{})[m.get('id',e['id'])]=m
    ce={'id':m.get('id',e['id']),'folder':f,'v':h,'b':bk,'meta':light}
    sk=os.path.relpath(svgp,os.path.dirname(R)).replace(os.sep,'/'); ce['sk']=sk
    if sk not in spack: spack[sk]=bk
    if light.get('thumb'):
        tk=os.path.relpath(os.path.normpath(os.path.join(R,f,light['thumb'])),os.path.dirname(R)).replace(os.sep,'/'); light['tk']=tk
        if tk not in tpack: tpack[tk]=bk
    cat.append(ce)
os.makedirs(os.path.join(R,'bundles'),exist_ok=True)
for fn in os.listdir(os.path.join(R,'bundles')): os.remove(os.path.join(R,'bundles',fn))
bh={}
for bk,d in bund.items():
    t=json.dumps(d,ensure_ascii=False,separators=(',',':')); open(os.path.join(R,'bundles',bk+'.json'),'w').write(t); bh[bk]=hashlib.md5(t.encode()).hexdigest()[:8]
for c in cat: c['bv']=bh[c['b']]
# 지도 모양(svg)과 썸네일을 나라별 묶음 파일(packs/)에 모아요. 아티팩트에는 이 묶음만 올리면 돼서 파일 수가 크게 줄어요.
PK=os.path.join(R,'packs'); os.makedirs(PK,exist_ok=True)
for fn in os.listdir(PK): os.remove(os.path.join(PK,fn))
LIM=int(2.5*1024*1024); loc={}
def writepacks(src,pre):
    grp={}
    for k,bk in src.items(): grp.setdefault(bk,[]).append(k)
    for bk,ks in grp.items():
        part=0; cur={}; size=0
        def flush():
            if not cur: return
            name=f'{pre}-{bk}-{part}'; t=json.dumps(cur,ensure_ascii=False,separators=(',',':'))
            open(os.path.join(PK,name+'.json'),'w').write(t); hv=hashlib.md5(t.encode()).hexdigest()[:8]
            for k in cur: loc[k]=(name,hv)
        for k in ks:
            txt=open(os.path.join(os.path.dirname(R),k)).read()
            if cur and size+len(txt)>LIM: flush(); part+=1; cur={}; size=0
            cur[k]=txt; size+=len(txt)
        flush()
writepacks(spack,'s'); writepacks(tpack,'t')
for c in cat:
    c['sp'],c['spv']=loc[c['sk']]
    if c['meta'].get('tk'): c['meta']['tp'],c['meta']['tpv']=loc[c['meta']['tk']]
json.dump({'maps':cat},open(os.path.join(R,'catalog.json'),'w'),ensure_ascii=False,separators=(',',':'))
print(len(os.listdir(PK)),'packs',len(cat),'maps',len(bund),'bundles', sum(1 for c in cat if 'thumb' in c['meta']),'thumbs', os.path.getsize(os.path.join(R,'catalog.json'))//1024,'KB')
