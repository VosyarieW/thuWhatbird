"""Fetch iNaturalist JPEGs for missing atlas entries. Run from the project root."""
import csv, html, json, time, argparse
from pathlib import Path
import httpx

web = Path('web')
images = web/'images'
birds = json.loads(Path('birdid/knowledge/data/species.json').read_text('utf8'))
source = Path('docs/image_sources.csv')
client = httpx.Client(headers={'User-Agent':'THUWhatBird/0.5.1 (educational campus bird atlas; Python httpx)'},timeout=18)

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
gate=Lock()
def match(b):
    with gate:
        time.sleep(1.1)
    r=client.get('https://api.inaturalist.org/v1/taxa',params={'q':b['name_sci'],'per_page':100})
    r.raise_for_status()
    for taxon in r.json()['results']:
        if b['name_sci'] not in (taxon['name'],taxon.get('matched_term')) or taxon['rank'] not in ('species','subspecies','variety','form') or taxon['iconic_taxon_name']!='Aves':
            continue
        p=taxon.get('default_photo') or {}
        def eligible(p):
            return (p.get('license_code') in ('cc0','cc-by','cc-by-sa','cc-by-nc','cc-by-nc-sa')
                    and p.get('attribution') and p.get('medium_url','').startswith(
                        'https://inaturalist-open-data.s3.amazonaws.com/photos/'))
        if not eligible(p):
            with gate:
                time.sleep(1.1)
            detail=client.get('https://api.inaturalist.org/v1/taxa/'+str(taxon['id']))
            detail.raise_for_status()
            candidates=[item['photo'] for item in detail.json()['results'][0]['taxon_photos']
                        if eligible(item['photo'])]
            if candidates:
                p=min(candidates,key=lambda x:'nc' in x['license_code'])
        if not eligible(p):
            with gate:
                time.sleep(1.1)
            resp=client.get('https://api.inaturalist.org/v1/observations',params={
                'taxon_id':taxon['id'],'quality_grade':'research','photos':'true',
                'photo_license':'cc0,cc-by,cc-by-sa,cc-by-nc,cc-by-nc-sa',
                'order_by':'votes','per_page':15})
            resp.raise_for_status()
            candidates=[pic for obs in resp.json()['results']
                        if obs['taxon']['id']==taxon['id'] for pic in obs['photos']
                        if pic.get('url') and '/square.' in pic['url']
                        and eligible(dict(pic,medium_url=pic['url']))]
            if not candidates:
                continue
            p=candidates[0]
            p['medium_url']=p['url'].replace('/square.','/medium.')

        lic=p['license_code']
        return dict(author=p.get('attribution_name') or p['attribution'],credit=p['attribution'],license=lic,
            license_url='https://www.inaturalist.org/photos/'+str(p['id']),
            source='https://www.inaturalist.org/photos/'+str(p['id']),
            url=p['medium_url'],review='pending: '+taxon['name'])

def fetch(b):
    k=b['id']
    try:
        a=match(b)
        if not a:
            missing[k]['reason']='No exact match or eligible photo'
            return
        if not a['url'].startswith('https://inaturalist-open-data.s3.amazonaws.com/photos/'):
            raise ValueError('Unexpected host')
        r=client.get(a['url'])
        r.raise_for_status()
        if not r.content.startswith(b'\xff\xd8') or not r.content.rstrip().endswith(b'\xff\xd9'):
            raise ValueError('Invalid JPEG')
        (images/(k+'.jpg')).write_bytes(r.content)
        rows[k]=a
        del missing[k]
    except Exception as e:
        missing[k]['reason']=str(e)[:150]

def save():
    for path,fields,data in [(source,['id','name_cn','name_sci','author','credit','license','license_url','source','url','review'],rows),
        (Path('docs/image_missing.csv'),['id','name_cn','name_sci','reason'],missing)]:
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fields,extrasaction='ignore')
            writer.writeheader()
            for b in birds:
                if b['id'] in data:
                    writer.writerow({**b,**data[b['id']]})
    def link(url,label):
        return '<a href="'+html.escape(url)+'">'+html.escape(label)+'</a>' if url.startswith('https://') else html.escape(label)
    lines=['<meta charset="utf-8"><title>图鉴照片来源</title><h1>图鉴照片来源</h1>iNaturalist · 含非商业许可照片，仅供非商业课程使用 · 缩略图，未逐张核验物种']
    for b in birds:
        key=b['id']
        a=rows.get(b['id'])
        if a:
            lines.append(f'<p><img loading=lazy width=128 alt="" src="images/{key}.jpg"> '+link(a['source'],b['name_cn'])+' · '+html.escape(a['author']+' · '+a['credit'])+' · '+link(a['license_url'],a['license'])+'</p>')
    (web/'credits.html').write_text('\n'.join(lines),'utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--limit',type=int,default=len(birds))
    args=parser.parse_args()
    rows={}
    if source.exists():
        with source.open(encoding='utf-8-sig') as f:
            rows={r['id']:r for r in csv.DictReader(f)}
    missing={b['id']:dict(reason='pending') for b in birds if not (images/(b['id']+'.jpg')).exists()}
    todo=sorted([b for b in birds if b['id'] in missing],key=lambda b:b['name_cn'] not in ['八哥','白鹡鸰','北红尾鸲','大斑啄木鸟'])[:args.limit]
    for i in range(0,len(todo),20):
        batch=todo[i:i+20]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch,batch))
        save()
        print(len(rows),'credited,',len(missing),'missing',flush=True)






