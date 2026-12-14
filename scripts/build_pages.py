"""生成颜值排行榜的两个 HTML 页面：名单确认页和分档结果页。

用法：
    python build_pages.py <data.json>

输出（与 data.json 同目录）：
    confirm.html  可手动编辑的名单确认页（始终生成）
    rank.html     可手动编辑的分档排名页（只有角色带有 tier 字段时才生成）

两个页面都支持：改角色名和演员名、点剧照后按 Ctrl+V 用剪贴板图片替换该剧照、
点“换图”从文件选择图片、在空白处按 Ctrl+V 新增人物、删除人物、保存网页（自包含 HTML）、
导出 data.json。用户保存后的 HTML 里内嵌了最新数据。

confirm.html 另有“进入排名”勾选框。
rank.html 另有档位下拉、档内上移/下移（手动调整排名）、分数与理由展示、复制分档结果；
导出的 data.json 按“夯→顶级→人上人→NPC”分组、组内按页面显示顺序排列，
可直接交给 scripts/render_pyramid.py 出图。

data.json 结构：
{
  "title": "剧名",
  "year": "年代",
  "characters": [
    {
      "role": "剧中角色名",
      "actor": "演员名",
      "still": "stills/角色名.jpg",      # 相对路径、file:// 或 data: 图片
      "selected": true,                   # 是否进入排名
      "handdrawn": "handdrawn/角色名.png", # 可选，手绘图路径
      "scores": {"五官": 5, "骨相": 5, "造型": 4, "镜头": 5, "气质": 4},  # 可选
      "total": 23,                        # 可选
      "tier": "夯",                       # 可选：夯 / 顶级 / 人上人 / NPC
      "note": "一句话理由"                 # 可选
    }
  ]
}
"""

import base64
import html
import json
import mimetypes
import sys
from pathlib import Path

TIERS = ["夯", "顶级", "人上人", "NPC", "拉完了"]

CSS = """
body{margin:0;background:#f6f1e7;color:#2b2b2b;font-family:"Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif}
.wrap{max-width:1200px;margin:0 auto;padding:32px 20px 80px}
h1{font-size:28px;margin:0 0 6px}
.sub{color:#6e685e;margin:0 0 20px}
.tip{background:#fff;border:1px dashed #b9b0a1;border-radius:10px;padding:12px 16px;margin:0 0 24px;line-height:1.7}
button{background:#2b2b2b;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:15px;cursor:pointer;margin-bottom:24px}
textarea{width:100%;height:120px;box-sizing:border-box;font-size:14px;margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:20px}
.card{background:#fff;border-radius:14px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.08)}
.card img,.thumb{width:100%;aspect-ratio:3/4;object-fit:cover;object-position:top;display:block;background:#e8e2d6}
.thumb{display:flex;align-items:center;justify-content:center;color:#6e685e;cursor:pointer}
.card.pending{outline:4px solid #d9822b;outline-offset:-4px}
.card.pending .role-input{background:#fff3df}
.paste-hint{background:#fff3df;color:#9a5b00;font-size:13px;padding:8px 10px;text-align:center;border-bottom:1px solid #f0d9b5}
.card.off{opacity:.45}
.meta{padding:12px 14px}
.meta input[type=text]{width:100%;box-sizing:border-box;border:1px solid #ddd;border-radius:6px;padding:6px 8px;font-size:15px;margin-bottom:6px}
.role-input{font-weight:700}
.card button{margin:0 6px 0 0;padding:6px 10px;font-size:13px}
label{display:flex;align-items:center;gap:8px;font-size:15px;margin-top:8px;cursor:pointer}
input[type=checkbox]{width:18px;height:18px}
.tier-row{display:flex;align-items:center;justify-content:center;margin:0 0 36px}
.chip{color:#fff;border-radius:14px;padding:16px 8px;font-size:20px;font-weight:700;width:130px;flex-shrink:0;text-align:center;margin-right:30px}
.tier-grid{display:grid;gap:22px}
.score{font-size:13px;color:#6e685e;margin-top:4px}
.note{font-size:13px;margin-top:4px;line-height:1.5}
.crit{background:#fff;border-radius:12px;padding:14px 18px;margin:0 0 28px;font-size:14px;line-height:1.8;white-space:pre-wrap}
.rank-card .meta input[type=text],.rank-card .meta select{width:100%;box-sizing:border-box;border:1px solid #ddd;border-radius:6px;padding:6px 8px;font-size:15px;margin-bottom:6px}
.rank-card .meta select{background:#faf7f0;cursor:pointer}
.rank-btns{display:flex;gap:6px;margin-top:6px;flex-wrap:wrap}
.mini-btn{margin:0;padding:5px 10px;font-size:13px}
.score-detail{font-size:12px;color:#6e685e;margin-top:2px}
.score .total-input{width:56px;padding:2px 6px;font-size:14px}
.tier-head{display:flex;align-items:center;gap:16px;grid-column:1/-1;margin:8px 0 0}
.tier-head .chip{margin:0;white-space:nowrap}
.tier-line{flex:1;height:1px;background:#d8cfbf}
.field{display:inline-flex;align-items:center;gap:8px;font-size:15px;margin:0 16px 16px 0}
.field input{border:1px solid #ddd;border-radius:6px;padding:6px 8px;font-size:15px}
"""

RANK_JS = r"""
const state = JSON.parse(document.getElementById('page-state').textContent);

function scoreTier(n){return n>90?'夯':n>80?'顶级':n>70?'人上人':(state.enable_lowest_tier===true&&n<60)?'拉完了':'NPC';}
function refreshRanks(){
 const tiers=['夯','顶级','人上人','NPC','拉完了'];
 state.characters.forEach(c=>{
  if(c.total!==undefined&&c.total!==null&&c.total!==''){
   let n=Number(c.total);if(!Number.isFinite(n))return;
   if(state.score_scale!==100)n*=4;
   c.total=Math.max(1,Math.min(100,Math.round(n)));c.tier=scoreTier(c.total);
  }else{delete c.tier;}
 });
 state.score_scale=100;
 state.characters.sort((a,b)=>(tiers.indexOf(a.tier)<0?5:tiers.indexOf(a.tier))-(tiers.indexOf(b.tier)<0?5:tiers.indexOf(b.tier))||(b.total||0)-(a.total||0));
 // 人数变化或跨档后旧分行配置可能失效；重新按通用两行规则排。
 if(state.row_counts)for(const [t,counts] of Object.entries(state.row_counts))if(counts.reduce((a,b)=>a+b,0)!==state.characters.filter(c=>c.selected!==false&&c.tier===t).length)delete state.row_counts[t];
}

const TIERS = state.enable_lowest_tier===true?['夯','顶级','人上人','NPC','拉完了']:['夯','顶级','人上人','NPC'];
const CHIP = {'夯':'#c8372d','顶级':'#e08a1e','人上人':'#3e8e5a','NPC':'#7a7a7a','拉完了':'#66506d'};
const grid = document.getElementById('grid');
const fileInput = document.getElementById('file-input');
const tip = document.getElementById('tip');
const tipDefault = tip.innerHTML;
let pending = -1;

function escHtml(s){return String(s==null?'':s).replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));}
function updateTip(){
  tip.innerHTML = pending<0 ? tipDefault :
    '<b>正在替换「'+escHtml(state.characters[pending]?state.characters[pending].role:'')+'」的剧照</b>：按 Ctrl+V 粘贴剪贴板图片；按 Esc 取消；也可点卡片里的“换图”。';
}
function normalizeOrder(){refreshRanks();}
function syncState(){
  state.title=document.getElementById('title-input').value;
  state.year=document.getElementById('year-input').value;
  state.criteria=document.getElementById('criteria-input').value;
  document.querySelectorAll('.card').forEach(card=>{
    const i=+card.dataset.index,c=state.characters[i];
    if(!c)return;
    c.role=card.querySelector('.role-input').value;
    c.actor=card.querySelector('.actor-input').value;
    c.tier=card.querySelector('.tier-select').value;
    const note=card.querySelector('.note-input');if(note)c.note=note.value;
    const tot=card.querySelector('.total-input');if(tot&&tot.value!==''&&!isNaN(+tot.value))c.total=+tot.value;
  });
  document.getElementById('page-state').textContent=JSON.stringify(state,null,2).replace(/<\//g,'<\\/');
}
function fmtScores(c){
  if(!c.scores)return '';
  return Object.keys(c.scores).map(k=>k+' '+c.scores[k]).join(' · ');
}
function render(){
  refreshRanks();
  grid.innerHTML='';
  let lastTier=null;
  state.characters.forEach((c,i)=>{
    if(c.selected===false)return;
    if(c.tier!==lastTier&&TIERS.indexOf(c.tier)>=0){
      lastTier=c.tier;
      const n=state.characters.filter(x=>x.selected!==false&&x.tier===c.tier).length;
      const head=document.createElement('div');head.className='tier-head';
      head.innerHTML='<span class="chip" style="background:'+CHIP[c.tier]+'">'+escHtml(c.tier)+' · '+n+' 人</span><span class="tier-line"></span>';
      grid.appendChild(head);
    }
    const card=document.createElement('div');
    card.className='card rank-card'+(pending===i?' pending':'');card.dataset.index=i;
    let pic;const src=c.handdrawn||c.still;
    if(src){pic=document.createElement('img');pic.src=src;pic.alt=c.role;}
    else{pic=document.createElement('div');pic.className='thumb';pic.textContent='点击后粘贴剧照';}
    pic.title='点击后按 Ctrl+V 用剪贴板图片替换';pic.onclick=()=>armPaste(i);
    const meta=document.createElement('div');meta.className='meta';
    const role=document.createElement('input');role.type='text';role.className='role-input';role.value=c.role||'';role.placeholder='角色名';
    const actor=document.createElement('input');actor.type='text';actor.className='actor-input';actor.value=c.actor||'';actor.placeholder='演员名';
    const sel=document.createElement('select');sel.className='tier-select';
    TIERS.forEach(t=>{const o=document.createElement('option');o.value=t;o.textContent=t;if(c.tier===t)o.selected=true;sel.appendChild(o);});
    sel.disabled=true;sel.title='档位由分数自动计算';
    const score=document.createElement('div');score.className='score';
    score.innerHTML='综合 <input type="number" class="total-input" value="'+(c.total==null?'':c.total)+'" min="1" max="100" step="1"> 分'+
      (c.scores?'<div class="score-detail">'+escHtml(fmtScores(c))+'</div>':'');
    score.querySelector('.total-input').onchange=()=>{syncState();pending=-1;render();};
    const note=document.createElement('input');note.type='text';note.className='note-input';note.value=c.note||'';note.placeholder='一句话理由';
    const btns=document.createElement('div');btns.className='rank-btns';
    const up=document.createElement('button');up.className='mini-btn';up.textContent='↑';up.title='档内上移';up.onclick=()=>move(i,-1);
    const down=document.createElement('button');down.className='mini-btn';down.textContent='↓';down.title='档内下移';down.onclick=()=>move(i,1);
    const chg=document.createElement('button');chg.className='mini-btn';chg.textContent='换图';chg.onclick=()=>replaceImage(i);
    const del=document.createElement('button');del.className='mini-btn';del.textContent='删除';del.onclick=()=>delPerson(i);
    btns.appendChild(chg);btns.appendChild(del);
    meta.appendChild(role);meta.appendChild(actor);meta.appendChild(sel);meta.appendChild(score);meta.appendChild(note);meta.appendChild(btns);
    if(pending===i){const hint=document.createElement('div');hint.className='paste-hint';hint.textContent='等待粘贴：按 Ctrl+V 替换这张剧照（Esc 取消）';card.appendChild(hint);}
    card.appendChild(pic);card.appendChild(meta);grid.appendChild(card);
  });
}
function armPaste(i){pending=pending===i?-1:i;updateTip();render();}
function setTier(i,t){syncState();state.characters[i].tier=t;normalizeOrder();pending=-1;updateTip();render();}
function move(i,dir){
  syncState();
  const c=state.characters[i],same=[];
  state.characters.forEach((x,idx)=>{if(x.tier===c.tier)same.push(idx);});
  const pos=same.indexOf(i),tgt=pos+dir;
  if(pos<0||tgt<0||tgt>=same.length)return;
  const j=same[tgt],tmp=state.characters[i];state.characters[i]=state.characters[j];state.characters[j]=tmp;
  normalizeOrder();render();
}
function delPerson(i){syncState();state.characters.splice(i,1);if(pending===i)pending=-1;else if(pending>i)pending--;updateTip();render();}
function addPerson(){
  syncState();
  state.characters.push({role:'新角色',actor:'演员',still:'',tier:'NPC',selected:true,
    scores:{'五官':3,'骨相':3,'造型':3,'镜头':3,'气质':3},total:60,note:''});
  normalizeOrder();render();
  const inputs=grid.querySelectorAll('.role-input');inputs[inputs.length-1].focus();inputs[inputs.length-1].select();
}
function replaceImage(i){pending=i;updateTip();fileInput.click();}
fileInput.onchange=e=>{
  const f=e.target.files[0];if(!f)return;const target=pending;const r=new FileReader();
  r.onload=()=>{syncState();if(state.characters[target]){state.characters[target].still=r.result;delete state.characters[target].handdrawn;}pending=-1;updateTip();render();};
  r.readAsDataURL(f);e.target.value='';
};
document.addEventListener('paste',e=>{
  const items=e.clipboardData&&e.clipboardData.items;if(!items)return;
  for(const it of items){if(it.type.startsWith('image/')){
    const f=it.getAsFile();if(!f)return;const target=pending;const r=new FileReader();
    if(target>=0&&state.characters[target]){
      r.onload=()=>{syncState();if(state.characters[target]){state.characters[target].still=r.result;delete state.characters[target].handdrawn;}pending=-1;updateTip();render();};
    }else{
      r.onload=()=>{syncState();state.characters.push({role:'新角色',actor:'演员',still:r.result,tier:'NPC',selected:true,scores:{'五官':3,'骨相':3,'造型':3,'镜头':3,'气质':3},total:60,note:''});normalizeOrder();render();};
    }
    r.readAsDataURL(f);e.preventDefault();return;
  }}
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&pending>=0){pending=-1;updateTip();render();}});
function download(text,name,type){
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function savePage(){syncState();refreshRanks();document.getElementById('page-state').textContent=JSON.stringify(state);download('<!DOCTYPE html>\n'+document.documentElement.outerHTML,state.title+'-排名-已编辑.html','text/html');}
function exportData(){
  syncState();normalizeOrder();
  document.getElementById('page-state').textContent=JSON.stringify(state,null,2).replace(/<\//g,'<\\/');
  download(JSON.stringify(state,null,2),'ranking-confirmed.json','application/json');
}
function copyResult(){
  syncState();const lines=[];
  for(const t of TIERS){const items=state.characters.filter(c=>c.tier===t);if(items.length)lines.push('【'+t+'】'+items.map(c=>c.role+'（'+c.actor+'）').join('、'));}
  const t=lines.join('\n'),out=document.getElementById('out');out.value=t;out.select();navigator.clipboard&&navigator.clipboard.writeText(t);
}
normalizeOrder();render();
"""

CHIP_COLORS = {"夯": "#c8372d", "顶级": "#e08a1e", "人上人": "#3e8e5a", "NPC": "#7a7a7a"}
# 分档结果页里每档的列数，形成上窄下宽的金字塔
TIER_COLS = {"夯": 3, "顶级": 4, "人上人": 5, "NPC": 6}


def img_src(base: Path, value: str) -> str:
    """把本地图片内嵌成 data URL，避免预览环境拦截 file:// 路径。"""
    if not value or value.startswith(("data:", "http://", "https://")):
        return value
    if value.startswith("file://"):
        path = Path(value.removeprefix("file:///"))
    else:
        path = base / value
    if not path.is_file():
        return value
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def uri(base: Path, rel: str) -> str:
    return (base / rel).resolve().as_uri() if rel else ""


def esc(s) -> str:
    return html.escape(str(s))


def summary_text(data: dict) -> str:
    lines = []
    for t in TIERS:
        items = [c for c in data["characters"] if c.get("tier") == t]
        if items:
            lines.append(f"【{t}】" + "、".join(f"{c['role']}（{c['actor']}）" for c in items))
    return "\n".join(lines)


CONFIRM_JS = r"""
const state = JSON.parse(document.getElementById('page-state').textContent);

function scoreTier(n){return n>90?'夯':n>80?'顶级':n>70?'人上人':(state.enable_lowest_tier===true&&n<60)?'拉完了':'NPC';}
function refreshRanks(){
 const tiers=['夯','顶级','人上人','NPC','拉完了'];
 state.characters.forEach(c=>{
  if(c.total!==undefined&&c.total!==null&&c.total!==''){
   let n=Number(c.total);if(!Number.isFinite(n))return;
   if(state.score_scale!==100)n*=4;
   c.total=Math.max(1,Math.min(100,Math.round(n)));c.tier=scoreTier(c.total);
  }else{delete c.tier;}
 });
 state.score_scale=100;
 state.characters.sort((a,b)=>(tiers.indexOf(a.tier)<0?5:tiers.indexOf(a.tier))-(tiers.indexOf(b.tier)<0?5:tiers.indexOf(b.tier))||(b.total||0)-(a.total||0));
 // 人数变化或跨档后旧分行配置可能失效；重新按通用两行规则排。
 if(state.row_counts)for(const [t,counts] of Object.entries(state.row_counts))if(counts.reduce((a,b)=>a+b,0)!==state.characters.filter(c=>c.selected!==false&&c.tier===t).length)delete state.row_counts[t];
}

const grid = document.getElementById('grid');
const fileInput = document.getElementById('file-input');
const tip = document.getElementById('tip');
const tipDefault = tip.innerHTML;
let pending = -1;

function escHtml(s){return String(s==null?'':s).replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));}
function updateTip(){
  tip.innerHTML = pending < 0 ? tipDefault :
    '<b>正在替换「'+escHtml(state.characters[pending] ? state.characters[pending].role : '')+'」的剧照</b>：按 Ctrl+V 粘贴剪贴板图片；按 Esc 取消；也可以点卡片里的“换图”从文件选择。';
}
function armPaste(i){pending = pending===i ? -1 : i;updateTip();render();}

function syncState(){
  document.querySelectorAll('.card').forEach((card,i)=>{
    const c=state.characters[i];
    c.role=card.querySelector('.role-input').value;
    c.actor=card.querySelector('.actor-input').value;
    c.selected=card.querySelector('.sel').checked;
    const total=card.querySelector('.total-input');if(total)c.total=total.value===''?null:Number(total.value);
  });
  document.getElementById('page-state').textContent=JSON.stringify(state,null,2).replace(/<\//g,'<\\/');
}
function render(){
  refreshRanks();
  grid.innerHTML='';
  state.characters.forEach((c,i)=>{
    const card=document.createElement('div');
    card.className='card'+(c.selected===false?' off':'')+(pending===i?' pending':'');
    let pic;
    if(c.still){
      pic=document.createElement('img');pic.src=c.still;pic.alt=c.role;
    }else{
      pic=document.createElement('div');pic.className='thumb';pic.textContent='点击后粘贴剧照';
    }
    pic.title='点击后按 Ctrl+V 用剪贴板图片替换';pic.onclick=()=>armPaste(i);
    const meta=document.createElement('div');meta.className='meta';
    const role=document.createElement('input');role.type='text';role.className='role-input';role.value=c.role||'';role.placeholder='角色名';
    const actor=document.createElement('input');actor.type='text';actor.className='actor-input';actor.value=c.actor||'';actor.placeholder='演员名';
    const lab=document.createElement('label');
    const sel=document.createElement('input');sel.type='checkbox';sel.className='sel';sel.checked=c.selected!==false;
    lab.appendChild(sel);lab.appendChild(document.createTextNode(' 进入排名'));
    const btns=document.createElement('div');
    const chg=document.createElement('button');chg.textContent='换图';chg.onclick=()=>replaceImage(i);
    const del=document.createElement('button');del.textContent='删除';del.onclick=()=>{syncState();state.characters.splice(i,1);if(pending===i)pending=-1;else if(pending>i)pending--;updateTip();render();};
    btns.appendChild(chg);btns.appendChild(del);
    const total=document.createElement('input');total.type='number';total.min=1;total.max=100;total.step=1;total.className='total-input';total.value=c.total==null?'':c.total;total.placeholder='1—100分（未评可留空）';total.onchange=()=>{syncState();pending=-1;render();};
    meta.appendChild(role);meta.appendChild(actor);meta.appendChild(total);meta.appendChild(lab);meta.appendChild(btns);
    if(pending===i){
      const hint=document.createElement('div');hint.className='paste-hint';
      hint.textContent='等待粘贴：按 Ctrl+V 替换这张剧照（Esc 取消）';
      card.appendChild(hint);
    }
    card.appendChild(pic);card.appendChild(meta);grid.appendChild(card);
  });
  document.getElementById('count').textContent=state.characters.length;
}
function replaceImage(i){pending=i;updateTip();fileInput.click();}
fileInput.onchange=e=>{
  const f=e.target.files[0];if(!f)return;
  const target=pending;
  const r=new FileReader();
  r.onload=()=>{syncState();if(state.characters[target])state.characters[target].still=r.result;pending=-1;updateTip();render();};
  r.readAsDataURL(f);e.target.value='';
};
function addPerson(){
  syncState();
  state.characters.push({role:'新角色',actor:'演员',still:'',selected:true});
  render();
  const inputs=grid.querySelectorAll('.role-input');
  inputs[inputs.length-1].focus();inputs[inputs.length-1].select();
}
document.addEventListener('paste',e=>{
  const items=e.clipboardData&&e.clipboardData.items;if(!items)return;
  for(const it of items){
    if(it.type.startsWith('image/')){
      const f=it.getAsFile();if(!f)return;
      const target=pending;
      const r=new FileReader();
      if(target>=0&&state.characters[target]){
        r.onload=()=>{syncState();if(state.characters[target])state.characters[target].still=r.result;pending=-1;updateTip();render();};
      }else{
        r.onload=()=>{syncState();state.characters.push({role:'新角色',actor:'演员',still:r.result,selected:true});render();const inputs=grid.querySelectorAll('.role-input');inputs[inputs.length-1].focus();inputs[inputs.length-1].select();};
      }
      r.readAsDataURL(f);e.preventDefault();return;
    }
  }
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&pending>=0){pending=-1;updateTip();render();}
});
function download(text,name,type){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function savePage(){
  syncState();refreshRanks();document.getElementById('page-state').textContent=JSON.stringify(state);
  download('<!DOCTYPE html>\n'+document.documentElement.outerHTML,state.title+'-名单确认-已编辑.html','text/html');
}
function exportData(){syncState();download(JSON.stringify(state,null,2),'roster-confirmed.json','application/json');}
function copyResult(){
  syncState();
  const on=state.characters.filter(c=>c.selected!==false).map(c=>c.role+'（'+c.actor+'）');
  const off=state.characters.filter(c=>c.selected===false).map(c=>c.role+'（'+c.actor+'）');
  const t='进入排名：'+(on.join('、')||'无')+'\n不进入排名：'+(off.join('、')||'无');
  const out=document.getElementById('out');out.value=t;out.select();
  navigator.clipboard&&navigator.clipboard.writeText(t);
}
render();
"""


def confirm_html(data: dict, base: Path) -> str:
    state = dict(data)
    state["characters"] = [dict(c, still=img_src(base, c.get("still", ""))) for c in data["characters"]]
    state_json = json.dumps(state, ensure_ascii=False).replace("</", "<\\/")
    title = f"《{esc(data['title'])}》（{esc(data['year'])}）女性角色名单确认"
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{CSS}</style></head><body><div class="wrap">
<h1>{title}</h1>
<p class="sub">当前 <span id="count"></span> 位女性角色。勾选的进入颜值排名。</p>
<div class="tip" id="tip">
1. 直接改角色名、演员名；取消勾选表示不进排名。<br>
2. <b>点某个人物的剧照</b>，这张卡片会高亮，再按 Ctrl+V 就把剪贴板里的图片替换成这张剧照；按 Esc 取消。<br>
3. 在页面空白处按 Ctrl+V 可以把剪贴板里的图片添加为新人物；“换图”按钮仍可从文件选择图片。<br>
4. 改完后点“保存网页”下载自包含的 HTML，把保存后的文件路径告诉 WorkBuddy；也可以点“导出 roster-confirmed.json”。<br>
5. 点“复制确认结果”可以把名单文字贴回对话。
</div>
<button onclick="savePage()">保存网页</button>
<button onclick="exportData()">导出 roster-confirmed.json</button>
<button onclick="copyResult()">复制确认结果</button>
<button onclick="addPerson()">＋ 添加人物</button>
<input type="file" id="file-input" accept="image/*" hidden>
<textarea id="out" readonly placeholder="点击“复制确认结果”后，这里会出现名单文字"></textarea>
<div class="grid" id="grid"></div>
<script id="page-state" type="application/json">{state_json}</script>
<script>{CONFIRM_JS}</script>
</div></body></html>"""


def rank_html(data: dict, base: Path) -> str:
    # 可编辑排名页的状态：保留全部字段，图片内嵌为 data URL 便于保存后继续编辑
    keep = ["role", "actor", "still", "handdrawn", "selected", "scores",
            "total", "tier", "note"]
    state = {
        "enable_lowest_tier": data.get("enable_lowest_tier", False),
        "score_scale": data.get("score_scale", 25),
        "row_counts": data.get("row_counts", {}),
        "poster_title": data.get("poster_title", ""),
        "portrait_mode": data.get("portrait_mode", "photo"),
        "title": data.get("title", ""),
        "year": data.get("year", ""),
        "criteria": data.get("criteria", ""),
        "characters": [
            {k: img_src(base, c[k]) if k in ("still", "handdrawn") else c[k]
             for k in keep if k in c}
            for c in data["characters"]
        ],
    }
    state_json = json.dumps(state, ensure_ascii=False).replace("</", "<\\/")
    title = f"《{esc(data['title'])}》（{esc(data['year'])}）女性角色颜值金字塔"
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{CSS}</style></head><body><div class="wrap">
<h1>{title}</h1>
<p class="sub">从上到下：夯 → 顶级 → 人上人 → NPC → 拉完了。排名以剧中扮相为准，可在此页手动调整。</p>
<div class="tip" id="tip">
1. <b>改档位</b>：修改1—100分，档位自动重算；同档按分数降序从左到右排列。<br>
2. 改角色名、演员名、综合分、一句话理由，直接编辑输入框。<br>
3. <b>点某张剧照</b>卡片会高亮，再按 Ctrl+V 用剪贴板图片替换；“换图”可从文件选图；空白处 Ctrl+V 新增人物。<br>
4. 改完点<b>导出 ranking-confirmed.json</b> 下载最终数据（文件名 ranking-confirmed.json），把它交回给 WorkBuddy / Codex 即可据此重新生成金字塔 PNG；“保存网页”留存可编辑副本。<br>
5. 点“复制分档结果”把名单文字贴到对话里。
</div>
<button onclick="savePage()">保存网页</button>
<button onclick="exportData()">导出 ranking-confirmed.json</button>
<button onclick="copyResult()">复制分档结果</button>
<button onclick="addPerson()">＋ 添加人物</button>
<input type="file" id="file-input" accept="image/*" hidden>
<div class="field">剧名 <input type="text" id="title-input" value="{esc(data.get('title',''))}"></div>
<div class="field">年代 <input type="text" id="year-input" value="{esc(data.get('year',''))}"></div>
<div class="crit"><b>评分标准（可编辑）：</b></div>
<textarea id="criteria-input" style="display:block;height:90px;margin:-18px 0 24px">{esc(data.get('criteria', ''))}</textarea>
<textarea id="out" readonly placeholder="点击“复制分档结果”后，这里会出现分档结果文字"></textarea>
<div class="grid" id="grid"></div>
<script id="page-state" type="application/json">{state_json}</script>
<script>{RANK_JS}</script>
</div></body></html>"""


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data_path = Path(sys.argv[1]).resolve()
    base = data_path.parent
    data = json.loads(data_path.read_text(encoding="utf-8"))

    unknown = {c.get("tier") for c in data["characters"] if c.get("tier")} - set(TIERS)
    if unknown:
        sys.exit(f"data.json 中有未知档位：{unknown}，只允许 {TIERS}")

    (base / "confirm.html").write_text(confirm_html(data, base), encoding="utf-8")
    print(f"已生成 {base / 'confirm.html'}")
    if any(c.get("total") is not None for c in data["characters"]):
        (base / "rank.html").write_text(rank_html(data, base), encoding="utf-8")
        print(f"已生成 {base / 'rank.html'}")


if __name__ == "__main__":
    main()
