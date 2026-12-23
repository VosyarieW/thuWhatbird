const atlas = document.getElementById('atlas');
const zoom = document.getElementById('zoom');
const annotation = {11:'雄鸟',10:'雌鸟',2:'成鸟',8:'幼鸟'};
let albums = {};
const readyAlbums = fetch('gallery.json').then(r=>r.json()).then(data=>albums=data).catch(()=>null);
const fields = {size:'体型',colors:'主色',marks:'辨识特征',behavior:'行为',habitat:'栖息地'};
function similarScore(a,b) {
  const f=a.features||{}, g=b.features||{};
  if ((a.similar_species||[]).some(x=>x===b.id||x===b.name_cn)) return 100;
  let total=a.name_sci.split(' ')[0]===b.name_sci.split(' ')[0]?4:0;
  for(const [k,w] of Object.entries({colors:4,size:3,marks:3,behavior:1,habitat:1})) {
    const x=[].concat(f[k]||[]), y=[].concat(g[k]||[]);
    if(x.length && y.length) total+=w*x.filter(v=>y.includes(v)).length/new Set([...x,...y]).size;
  }
  return total;
}
function hasPhotos(id,mode) {
  const tags=(albums[id]||[]).flatMap(p=>p.tags);
  if(mode==='multi') return !!albums[id]?.length;
  return (mode==='sex'?[10,11]:[2,8]).every(t=>tags.includes(t));
}
function attachGallery(el,s) {
  const bar=document.createElement('div');
  bar.className='atlasActions';
  bar.innerHTML='<button>图册与对比</button><button>比鸟种</button>';
  el.appendChild(bar);
  bar.firstElementChild.textContent='图册与对比 · '+(1+(albums[s.id]||[]).length)+' 张';
  const thumb=el.querySelector('.thumb');
  thumb.onclick=e=>{e.stopPropagation(); openAtlas(s,0)};
  bar.onclick=e=>{
    e.stopPropagation();
    if(e.target.tagName==='BUTTON') openAtlas(s,e.target===bar.lastElementChild?3:0);
  };
}
function openAtlas(s,tab) {
  const ordered=speciesList.filter(x=>x.id!==s.id).map(x=>[x,similarScore(s,x)])
    .sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
  let other=ordered[0], index=0;
  const esc=escapeHtml;
  atlas.innerHTML='<header><strong>'+esc(s.name_cn)+'</strong><button aria-label="关闭">关闭 ×</button></header><nav></nav><article></article>';
  atlas.querySelector('header button').onclick=()=>atlas.close();
  const body=atlas.querySelector('article'), nav=atlas.querySelector('nav');
  nav.innerHTML=['照片','雌雄对比','幼鸟与成鸟','相似鸟种'].map(t=>'<button>'+t+'</button>').join('');
  [...nav.children].forEach((b,i)=>b.onclick=()=>{tab=i;draw()});
  function figure(b,p,title) {
    const src='images/'+(p?'gallery/'+p.photo:b.id)+'.jpg';
    const credit=p?'<a target="_blank" rel="noopener" href="https://www.inaturalist.org/observations/'+p.observation+'">'+esc(p.credit)+'</a>':'<a target="_blank" rel="noopener" href="credits.html">封面署名</a>';
    return '<figure><b>'+esc(title)+'</b><button class="photo" title="点击放大"><img alt="'+esc(b.name_cn+' '+title)+'" src="'+esc(src)+'"></button><figcaption>'+credit+'</figcaption></figure>';
  }
  function draw() {
    [...nav.children].forEach((b,i)=>b.setAttribute('aria-pressed',i===tab));
    const photos=albums[s.id]||[];
    if(tab===0){
      const p=[null,...photos][index];
      body.innerHTML=figure(s,p,p?p.tags.map(t=>annotation[t]).join(' · '):'图鉴封面')+
        '<div class="pager">'+[null,...photos].map((v,i)=>'<button aria-pressed="'+(index===i)+'">'+(i+1)+'</button>').join('')+'</div>';
      body.querySelectorAll('.pager button').forEach((b,i)=>b.onclick=()=>{index=i;draw()});
    }else if(tab<3){
      const pair=tab===1?[11,10]:[8,2];
      body.innerHTML='<div class="duo">'+pair.map(t=>{
        const p=photos.find(x=>x.tags.includes(t));
        return p?figure(s,p,annotation[t]):'<figure><b>'+annotation[t]+'</b><p>暂无带此标注的照片</p></figure>';
      }).join('')+'</div>';
    }else{
      body.innerHTML='<label>对比对象 <select>'+ordered.map(x=>'<option value="'+esc(x.id)+'">'+esc(x.name_cn)+'</option>').join('')+'</select></label><p>按属名、外形和习性推荐，可手动切换。绿色标出各自独有的记录。</p><div class="duo">'+[s,other].map(x=>figure(x,null,x.name_cn)).join('')+'</div>'+
      Object.entries(fields).map(([k,label])=>{
        const vals=[s,other].map(x=>[].concat(x.features?.[k]||[]));
        return '<h4>'+label+'</h4><div class="duo">'+vals.map((v,i)=>'<div>'+(v.map(t=>vals[1-i].includes(t)?esc(t):'<mark>'+esc(t)+'</mark>').join('、')||'暂无记录')+'</div>').join('')+'</div>';
      }).join('');
      const select=body.querySelector('select');
      select.value=other.id;
      select.onchange=()=>{other=speciesMap[select.value];draw()};
    }
    if(tab!==3) body.insertAdjacentHTML('beforeend','<p>性别和年龄来自 iNaturalist 观测标注，未经逐张核验。点击照片放大，点击署名查看来源。</p>');
    body.querySelectorAll('.photo').forEach(b=>b.onclick=()=>enlarge(b.firstElementChild));
  }
  draw();
  atlas.showModal();
  readyAlbums.then(()=>{if(atlas.open && atlas.contains(body)) draw()});
}

function enlarge(img) {
  zoom.replaceChildren(img.cloneNode());
  const close=document.createElement('button');
  close.textContent='关闭 ×';
  zoom.appendChild(close);
  zoom.onclick=()=>zoom.close();
  zoom.showModal();
}

async function legacyCompareResults(top) {
  atlas.innerHTML='<header><strong>候选对比</strong><button>关闭 ×</button></header><article>正在加载图鉴…</article>';
  atlas.querySelector('button').onclick=()=>atlas.close();
  const body=atlas.querySelector('article');
  atlas.showModal();
  await loadGuide();
  const row=values=>'<div class="result-row">'+values.map(v=>'<div>'+v+'</div>').join('')+'</div>';
  body.style.setProperty('--count',top.length);
  body.innerHTML=row(top.map(c=>resultPhoto(c)+'<b>'+escapeHtml(c.name_cn)+'</b><br>相对匹配 '+Math.round(c.probability*100)+'%'))+
    '<h4>匹配理由</h4>'+row(top.map(c=>escapeHtml((c.reasons||[]).join('；')||'暂无说明')))+
    Object.entries(fields).map(([key,label])=>{
      const values=top.map(c=>[].concat(speciesMap[c.id]?.features?.[key]||[]));
      return '<h4>'+label+'</h4>'+row(values.map(list=>list.map(v=>values.every(x=>x.includes(v))?
        escapeHtml(v):'<mark>'+escapeHtml(v)+'</mark>').join('、')||'暂无记录'));
    }).join('')+'<p>绿色表示并非所有候选都具备该项记录。点击照片可放大。</p>';
  body.querySelectorAll('.result-photo').forEach(b=>b.onclick=()=>enlarge(b.querySelector('img')));
}

function compareResults(top, tips = []) {
  if (!top.every(c => c.evidence?.length)) return legacyCompareResults(top);
  const e = escapeHtml;
  const rows = new Map();
  top.forEach((c, i) => c.evidence.forEach(item => {
    if (!rows.has(item.label)) rows.set(item.label, {seen:item.observed, cells:[]});
    rows.get(item.label).cells[i] = item;
  }));
  const kinds = {"相符":"yes","部分相符":"some","矛盾":"no","未观察":"missing","资料不足":"unknown"};
  const profiles = [...rows].sort((a,b)=>Number(!!b[1].seen)-Number(!!a[1].seen));
  const table = profiles.map(([label, row]) => {
    const cells = top.map((c,i) => {
      const item = row.cells[i], status = item?.status || "资料不足";
      return '<td><span class="badge-'+kinds[status]+'">'+e(status)+'</span><br>'+
        e(item?.reference || '图鉴未记录')+'</td>';
    });
    return '<tr><th scope="row">'+e(label)+'<small>'+e(row.seen || '待观察')+'</small></th>'+cells.join('')+'</tr>';
  }).join('');
  atlas.innerHTML = '<header><strong>候选对比</strong><button>关闭 ×</button></header><article class="compare-body">'+
    (tips.length ? '<aside><b>下次重点观察</b><ol>'+tips.map(t=>'<li>'+e(t)+'</li>').join('')+'</ol></aside>' : '')+
    '<p>相对匹配分数仅用于候选排序，不代表真实识别概率。点击照片可放大。</p>'+
    '<div class="matrix" tabindex="0" aria-label="候选特征对照"><table><thead><tr><th>特征<small>你的观察</small></th>'+
    top.map(c=>'<th scope="col">'+resultPhoto(c)+e(c.name_cn)+'<small>相对匹配 '+Math.round(c.probability*100)+'%</small></th>').join('')+
    '</tr></thead><tbody>'+table+'<tr><th scope="row">匹配理由</th>'+
    top.map(c=>'<td>'+e(c.reasons.join('、')||'暂无说明')+'</td>').join('')+
    '</tr></tbody></table></div><p>未观察表示你还没提供这项线索。资料不足表示图鉴或当前线索不足以判断。矛盾表示与图鉴所列特征不一致。</p></article>';
  atlas.querySelector('header button').onclick=()=>atlas.close();
  atlas.querySelectorAll('.result-photo').forEach(b=>b.onclick=()=>enlarge(b.querySelector('img')));
  atlas.showModal();
}
