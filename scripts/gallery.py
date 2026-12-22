"""Run from project root. Optional arguments: Chinese names to fill missing annotated views."""
import csv,json,sys,time,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx

dest=Path('web/images/gallery')
dest.mkdir(exist_ok=True)
manifest=Path('web/gallery.json')
data=json.loads(manifest.read_text('utf8')) if manifest.exists() else {}
birds=list(csv.DictReader(open('docs/image_sources.csv',encoding='utf-8-sig')))
client=httpx.Client(timeout=25,headers={'User-Agent':'THUWhatBird/0.5.2 educational bird atlas'})
gate=threading.Lock()
labels={11:'雄鸟',10:'雌鸟',2:'成鸟',8:'幼鸟'}

def collect(b):
    key=b['id']
    name=b['review'].split(': ')[-1] if ': ' in b['review'] else b['name_sci']
    photos=list(data.get(key,[]))
    used={p['photo'] for p in photos}|{b['source'].split('/')[-1]}
    wanted=set(labels)-{v for p in photos for v in p['tags']}
    targets=list(wanted) if sys.argv[1:] else [None]
    query=dict(taxon_name=name)
    if len(set(name.lower().split()))==1:
        with gate: time.sleep(1.15)
        taxa=client.get('https://api.inaturalist.org/v1/taxa',params=dict(q=name,per_page=100)).json()['results']
        query=dict(taxon_id=next(t['id'] for t in taxa if t['name']==name))
    for target in targets:
        if target and target not in wanted: continue
        params=dict(**query,quality_grade='research',term_id='1,9',
                    photo_license='cc0,cc-by,cc-by-sa,cc-by-nc,cc-by-nc-sa',per_page=24)
        if target:
            params.update(term_id=9 if target>9 else 1,term_value_id=target)
        with gate: time.sleep(1.15)
        try:
            r=client.get('https://api.inaturalist.org/v1/observations',params=params)
            r.raise_for_status()
            for obs in r.json()['results']:
                if obs['taxon']['name']!=name: continue
                tags={a['controlled_value_id'] for a in obs['annotations'] if not a.get('votes_down')} & set(labels)
                if {10,11}<=tags or {2,8}<=tags or not tags & wanted: continue
                if target and target not in tags: continue
                for p in obs['photos']:
                    pid=str(p['id'])
                    if pid in used or p['license_code'] not in ('cc0','cc-by','cc-by-sa','cc-by-nc','cc-by-nc-sa'): continue
                    url=p['url'].replace('/square.','/large.')
                    if not url.startswith('https://inaturalist-open-data.s3.amazonaws.com/photos/') or not p.get('attribution'): continue
                    img=client.get(url)
                    if not img.content.startswith(b'\xff\xd8') or not img.content.rstrip().endswith(b'\xff\xd9'): continue
                    (dest/(pid+'.jpg')).write_bytes(img.content)
                    photos.append(dict(photo=pid,observation=obs['id'],credit=p['attribution'],license=p['license_code'],tags=sorted(tags)))
                    used.add(pid)
                    wanted-=tags
                    break
                if not wanted or (target and target not in wanted): break
        except Exception as e: print(key,str(e)[:90],flush=True)
    return key,photos

if __name__=='__main__':
    focus=sys.argv[1:] or ['绿头鸭','北红尾鸲','大斑啄木鸟','鸳鸯','白鹡鸰','八哥','麻雀']
    work=[b for b in birds if b['name_cn'] in focus or (not sys.argv[1:] and not data.get(b['id']))]
    work.sort(key=lambda b:b['name_cn'] not in focus)
    with ThreadPoolExecutor(6) as pool:
        for key,photos in pool.map(collect,work):
            data[key]=photos
            tmp=manifest.with_suffix('.tmp')
            tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
            tmp.replace(manifest)
            print(key,len(photos),flush=True)
