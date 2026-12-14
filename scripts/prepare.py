"""One entry: python prepare.py SOURCE --out TASK_DIR [--lowest-tier] [--render] [--title TITLE]."""
import argparse,json,subprocess,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('--out',required=True);p.add_argument('--lowest-tier',action='store_true',default=None);p.add_argument('--render',action='store_true');p.add_argument('--title');a=p.parse_args()
 scripts=Path(__file__).parent;out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
 source=Path(a.source).resolve();target=out/'imported.json'
 if source==target:raise ValueError('输入不可与临时导入文件同名')
 subprocess.run([sys.executable,str(scripts/'import_data.py'),str(source),str(target)],check=True)
 data=json.loads(target.read_text(encoding='utf-8'))
 if a.lowest_tier is not None:data['enable_lowest_tier']=a.lowest_tier
 data.setdefault('enable_lowest_tier',False)
 legacy=data.get('score_scale',25)!=100
 for c in data['characters']:
  n=c.get('total')
  if n is None:continue
  if not isinstance(n,(int,float)):raise ValueError('total必须为数字')
  n=round(n*4 if legacy else n)
  if not 1<=n<=100:raise ValueError('总分范围为1—100')
  c['total']=n;c['tier']='夯' if n>90 else '顶级' if n>80 else '人上人' if n>70 else '拉完了' if data['enable_lowest_tier'] and n<60 else 'NPC'
 data['score_scale']=100;tiers=['夯','顶级','人上人','NPC','拉完了']
 data['characters'].sort(key=lambda c:(tiers.index(c['tier']) if c.get('tier') in tiers else 5,-c.get('total',0)))
 if a.title:data['poster_title']=a.title
 if a.render:
  assert all(c.get('total') is not None for c in data['characters'] if c.get('selected',True)),'仍有人物未评分，请先评测'
  data.setdefault('poster_title','《'+data['title']+'》群芳谱')
 name='final.json' if a.render else 'ranking-draft.json' if any(c.get('total') is not None for c in data['characters']) else 'roster-confirmed.json'
 file=out/name;file.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 subprocess.run([sys.executable,str(scripts/'build_pages.py'),str(file)],check=True)
 if a.render:subprocess.run([sys.executable,str(scripts/'render_poster.py'),str(file)],check=True)
 print(file)
if __name__=='__main__':main()
