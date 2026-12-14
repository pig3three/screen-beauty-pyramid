"""Import saved confirmation/ranking HTML or compatible JSON without losing user order."""
import argparse, base64, json, re, shutil
from pathlib import Path
from urllib.parse import unquote, urlparse

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('output');a=p.parse_args()
 src=Path(a.source).resolve();out=Path(a.output).resolve();text=src.read_text(encoding='utf-8-sig')
 if src.suffix.lower() in ('.html','.htm'):
  match=re.search(r'<script\b(?=[^>]*\bid=["\']page-state["\'])[^>]*>(.*?)</script>',text,re.S|re.I)
  if not match:raise ValueError('HTML缺少page-state；请提供导出的JSON，不能猜测页面编辑状态')
  text=match.group(1)
 data=json.loads(text);assert isinstance(data.get('characters'),list),'需要characters数组'
 assert data.get('title'),'需要作品title';data.setdefault('year','')
 out.parent.mkdir(parents=True,exist_ok=True);assets=out.parent/'stills';assets.mkdir(exist_ok=True)
 for i,c in enumerate(data['characters']):
  assert c.get('role') and c.get('actor'),f'第{i+1}项缺少role/actor，请先映射字段'
  c.setdefault('selected',True)
  for key in ('still','handdrawn'):
   value=c.get(key)
   if not value:continue
   if value.startswith('data:'):
    header,body=value.split(',',1);ext={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp'}.get(header[5:].split(';')[0],'.img')
    target=assets/f'{i:03}-{key}{ext}';target.write_bytes(base64.b64decode(body) if ';base64' in header else unquote(body).encode())
   else:
    if value.startswith(('https://','http://')):raise ValueError('请先下载远程图片到本地：'+value)
    path=unquote(urlparse(value).path) if value.startswith('file:') else value
    if re.match(r'^/[A-Za-z]:',path):path=path[1:]
    origin=(src.parent/Path(path)).resolve();assert origin.is_file(),f'图片不存在：{origin}'
    target=assets/f'{i:03}-{key}{origin.suffix}'
    if origin!=target.resolve():shutil.copy2(origin,target)
   c[key]=target.relative_to(out.parent).as_posix()
 out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');print(out)
if __name__=='__main__':main()
