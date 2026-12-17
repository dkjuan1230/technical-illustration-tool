"""Page and object coordinates are tenths of a millimetre."""
from pathlib import Path
import sys, json, math, copy, re, os
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgGenerator

ROOT=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
FRAMES=[
 ('方案 A','BC1 · 拆装',65,55,500,'b-bc1-65x55'),
 ('方案 A','BC2 · 中图',65,80,300,'b-bc2-65x80'),
 ('方案 A','BC3 · 位置',170,120,300,'b-bc3-170x120'),
 ('方案 B','S1 · 拆装',85,55,600,'hw-s1-85x55'),
 ('方案 B','F2 · 位置',178,117,300,'hw-f2-178x117'),
 ('方案 C','拆装步骤',65,55,500,'arc-s'),
 ('方案 C','组合中图',65,110,300,'arc-m'),
 ('方案 C','部件位置',170,120,300,'arc-l')]
def panel(path=''):
    return dict(path=str(path),z=1.,u=.5,v=.5,ref='',flip=False)
def fresh(i=0):
    s=preset(i)
    return dict(version=2,frame=i,spec=s,dpi=s['dpi'],title='',split=i in (1,6),panels=[panel(),panel()],items=[],showTitle=s['show'])
def bounds(d):
    return QRectF(0,0,rule(d)['width']*10,rule(d)['height']*10)
def sections(d):
    r=bounds(d)
    if not d['split']:return [r]
    return [QRectF(0,j*r.height()/2,r.width(),r.height()/2) for j in range(2)]
def pixels(d):
    r=bounds(d)
    return QSize(round(r.width()*d['dpi']/254),round(r.height()*d['dpi']/254))
def write_json(path,d):
    temp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    temp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
    temp.replace(path)
def title_for(path):
    return re.sub(r'\s*-\s*副本.*$','',Path(path).stem)
def paired(path):
    f=Path(path)
    return next((str(k) for k in f.parent.glob(title_for(f)+'*.jpg') if k!=f and title_for(k)==title_for(f)),'')
def item(kind,x,y,label=''):
    w,h={'编号':(48,48),'字母':(34,34),'文字':(90,36),'放大':(198,163),'尺寸':(150,38),'高亮':(55,55),'矩形':(105,65)}.get(kind,(69,43))
    return dict(kind=kind,x=x,y=y,w=w,h=h,angle=0,ax=x-70,ay=y+70,label=label,
                color='#111111',stroke=3,locked=False,visible=True,mirror=False,src=panel(),zoom=2,parent='')
def rect(o):
    return QRectF(o['x']-o['w']/2,o['y']-o['h']/2,o['w'],o['h'])
def move(o,dx,dy,items):
    o['x']+=dx;o['y']+=dy
    if o['kind']=='放大':
        for t in items:
            if o.get('id') and t.get('parent')==o['id']:
                for k in ('x','ax'):t[k]+=dx
                for k in ('y','ay'):t[k]+=dy
def source_rect(img,r,p):
    s=min(img.width()/r.width(),img.height()/r.height())/p['z']
    w,h=r.width()*s,r.height()*s
    return QRectF(p['u']*img.width()-w/2,p['v']*img.height()-h/2,w,h)
def legacy(data,find):
    i=next((i for i,f in enumerate(FRAMES) if f[-1]==data['frame']),0)
    d=fresh(i);d.update(split=False,title=data['title'],dpi=data['dpi'])
    x,y,w,h=data['crop'];iw,ih=data['image_size'];s=bounds(d).width()/w
    p=panel(find(data['source']))
    p.update(u=(x+w/2)/iw,v=(y+h/2)/ih,z=min(iw/w,ih/h))
    d['panels'][0]=p
    for a in data['annotations']:
        if a['type']=='balloon':
            ax,ay=a['anchor'];ax=(ax-x)*s;ay=(ay-y)*s
            t=item('编号',ax+a['dx']*10,ay+a['dy']*10,a['num'])
            t.update(ax=ax,ay=ay)
        elif a['type']=='mag':
            l,b,m,n=a['box'];u,v,c,e=a['src']
            t=item('放大',(l+m/2)*10,(b+n/2)*10)
            t.update(w=m*10,h=n*10,ax=(u+c/2-x)*s,ay=(v+e/2-y)*s,zoom=a['zoom'])
            if a.get('img_file'):t['src']=panel(find(a['img_file']))
        else:continue
        d['items'].append(t)
    return d


import uuid
def profile(i):
    f=FRAMES[i]
    return dict(name=f[0]+' '+f[1],width=f[2],height=f[3],dpi=f[4],font='Arial',number=8,title=6,
        diameter=4.3 if f[2]>160 else 4.8,line=.5,halo=2.,margin=1.5,corner=2.2,arrow='#111111',prefix='',show=i not in (3,4))
def preset(i):
    file=ROOT/'品牌规范'/f'{FRAMES[i][-1]}.json'
    return profile(i)|(json.loads(file.read_text(encoding='utf-8-sig')) if file.exists() else {})
def rule(d):return d.get('spec') or profile(d['frame'])
def sources(d):return d['panels']+[o['src'] for o in d['items']]
def transform(o):
    return QTransform().translate(o['x'],o['y']).rotate(o['angle']).translate(-o['x'],-o['y'])
def visual(o):return transform(o).mapRect(rect(o))
def resize_children(d,o,old):
    if o['kind']!='放大':return
    for t in d['items']:
        if t['parent']!=o['id']:continue
        for k,key in [('x','w'),('y','h')]:
            f=o[key]/old[key]
            for name in (k,'a'+k):t[name]=o[k]+(t[name]-old[k])*f
            t[key]*=f
        if t['kind']=='编号':t['h']=t['w']=min(t['h'],t['w'])
        if old['angle']!=o['angle']:
            rotate=QTransform().translate(o['x'],o['y']).rotate(o['angle']-old['angle']).translate(-o['x'],-o['y'])
            for prefix in ('','a'):
                pt=rotate.map(QPointF(t[prefix+'x'],t[prefix+'y']))
                t[prefix+'x']=pt.x();t[prefix+'y']=pt.y()
            if t['kind']!='编号':t['angle']+=o['angle']-old['angle']
def anchor_update(d,i,prev):
    p=d['panels'][i]
    if not p['path'] or p['path']!=prev['path'] or p==prev:return
    box=sections(d)[i];size=QImageReader(p['path']).size()
    if not size.isValid():return
    src=source_rect(size,box,prev);dst=source_rect(size,box,p)
    def point(x,y):
        u=src.x()+(x-box.x())/box.width()*src.width();v=src.y()+(y-box.y())/box.height()*src.height()
        if prev['flip']!=p['flip']:u=size.width()-u
        return box.x()+(u-dst.x())/dst.width()*box.width(),box.y()+(v-dst.y())/dst.height()*box.height()
    for t in d['items']:
        if t['parent']:continue
        if t['kind'] in ('放大','编号'):
            if box.contains(QPointF(t['ax'],t['ay'])):t['ax'],t['ay']=point(t['ax'],t['ay'])
        elif box.contains(rect(t).center()):
            t['x'],t['y']=point(t['x'],t['y'])
            if prev['flip']!=p['flip'] and t['kind'] not in ('字母','文字'):
                t['angle']=-t['angle'];t['mirror']=not t['mirror']

