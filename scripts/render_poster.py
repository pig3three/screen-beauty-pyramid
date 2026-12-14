"""Fixed 3:4 retro pyramid. python render_poster.py ranking-confirmed.json [output.png]"""
import json,sys,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps,ImageFilter
from render_pyramid import load_image,font

def main():
 p=Path(sys.argv[1]).resolve();data=json.loads(p.read_text(encoding='utf-8-sig'));out=Path(sys.argv[2]) if len(sys.argv)>2 else p.parent/'pyramid-vertical.png'
 tiers=['夯','顶级','人上人','NPC']+(['拉完了'] if data.get('enable_lowest_tier') is True else []);chars=[c for c in data['characters'] if c.get('selected',True)]
 for c in chars:
  n=c.get('total');assert isinstance(n,(int,float)) and 1<=n<=100,'需要1—100分，旧25分制请先转换'
  c['tier']='夯' if n>90 else '顶级' if n>80 else '人上人' if n>70 else '拉完了' if data.get('enable_lowest_tier') is True and n<60 else 'NPC'
 chars.sort(key=lambda c:(tiers.index(c['tier']),-c['total']))
 assert chars and all(c.get('tier') in tiers for c in chars),'请先确认所有入选角色档位'
 W,H=2400,3200;bg='#fbf2df';gold='#a47734';ink='#10223a'
 im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
 for inset in (18,30):d.rectangle((inset,inset,W-inset-1,H-inset-1),outline=gold,width=4)
 title=data.get('poster_title') or f"《{data['title']}》女神谱"
 def textfit(text,width,size):
  while d.textbbox((0,0),text,font=font(size,True))[2]>width and size>24:size-=2
  return font(size,True)
 d.text((W/2,120),data.get('poster_title') or '《'+data['title']+'》女神谱',font=textfit(data.get('poster_title') or '《'+data['title']+'》女神谱',W-180,145),fill=ink,anchor='mm')
 d.text((W/2,235),'你最想替谁改档？',font=font(58,True),fill=gold,anchor='mm')
 d.line((120,285,W-120,285),fill=gold,width=4)
 groups=[]
 for k,t in enumerate(tiers):
  items=[c for c in chars if c['tier']==t]
  if not items:continue
  counts=data.get('row_counts',{}).get(t)
  if counts and sum(counts)!=len(items):counts=None
  if counts is None:
   n=len(items);first=n//2 if n%2 else n//2-1
   counts=[n] if n<=6 else [first,n-first]
  assert sum(counts)==len(items) and all(n>0 for n in counts),f'{t}分行人数与名单不一致'
  lines=[];offset=0
  for count in counts:
   lines.append(items[offset:offset+count]);offset+=count
  columns=max(counts)
  groups.append((k,t,columns,lines))
 total_rows=sum(len(g[3]) for g in groups);unit=(H-450-25*len(groups))/total_rows
 assert unit>=180,'人数过多，无法清楚排在一页；请分图或精简，不能漏人'
 y=330;colors=['#af8434','#923b2d','#25516b','#4c684d','#66506d']
 for k,t,cols,lines in groups:
  band=len(lines)*unit;left=80;labelw=150;start=left+labelw+30;right=W-80
  d.rounded_rectangle((left,y,start-20,y+band-12),radius=16,fill=colors[k],outline=gold,width=4)
  for j,ch in enumerate(t):d.text((left+labelw/2,y+band/2+(j-(len(t)-1)/2)*90),ch,font=font(76,True),fill=bg,anchor='mm')
  cw=min((right-start)/cols,[440,435,400,340,320][k])
  for line in lines:
   x=start+((right-start)-len(line)*cw)/2
   for c in line:
    value=c.get('handdrawn') if data.get('portrait_mode')=='handdrawn' else c.get('still')
    src=load_image(p.parent,value or c.get('still',''));assert src is not None,f"缺少剧照：{c['role']}"
    src=ImageOps.exif_transpose(src).convert('RGB');box=(int(cw-12),int(unit-118))
    back=ImageOps.fit(src,box).filter(ImageFilter.GaussianBlur(18));face=ImageOps.contain(src,box,Image.Resampling.LANCZOS);back.paste(face,((box[0]-face.width)//2,(box[1]-face.height)//2));im.paste(back,(int(x),int(y)))
    d.rectangle((x,y,x+box[0],y+unit-18),outline=gold,width=3)
    d.rectangle((x,y+box[1],x+box[0],y+unit-18),fill=bg,outline=gold,width=3)
    d.text((x+box[0]/2,y+unit-86),c['role'],font=textfit(c['role'],box[0]-16,46),fill=ink,anchor='mm')
    d.text((x+box[0]/2,y+unit-43),c['actor']+' · '+str(c['total'])+'分',font=textfit(c['actor']+' · '+str(c['total'])+'分',box[0]-16,32),fill='#66563f',anchor='mm');x+=cw
   y+=unit
  y+=25
 d.text((W/2,H-70),'个人审美排名 · 你最想替谁改档？',font=font(40),fill=ink,anchor='mm')
 im.save(out);print(f'{out} 2400x3200; {len(chars)}人')
if __name__=='__main__':main()
