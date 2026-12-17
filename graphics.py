from model import *
from PIL import Image,ImageEnhance,ImageOps,ImageChops,ImageDraw,ImageCms
from PIL.ImageQt import ImageQt
from functools import lru_cache

def pil(img):
    a=img.convertToFormat(QImage.Format_RGBA8888)
    return Image.frombytes('RGBA',(a.width(),a.height()),bytes(a.constBits())).convert('RGB')
def effects(img,p):
    fx=p.get('fx',{})
    if not fx or img.isNull():return img
    im=pil(img)
    if fx.get('亮度',100)!=100:im=ImageEnhance.Brightness(im).enhance(fx['亮度']/100)
    if fx.get('对比度',100)!=100:im=ImageEnhance.Contrast(im).enhance(fx['对比度']/100)
    mode=fx.get('处理','原色')
    if mode!='原色':
        diff=ImageChops.difference(im,Image.new('RGB',im.size,fx['选色']))
        a,b,c=diff.split();del diff
        mask=ImageChops.lighter(ImageChops.lighter(a,b),c).point(lambda v:255 if v<=fx['容差'] else 0)
        del a,b,c
        draw=ImageDraw.Draw(mask)
        for u,v,s,on in fx.get('paint',[]):
            x=u*im.width;y=v*im.height;r=s*im.width
            draw.ellipse((x-r,y-r,x+r,y+r),255 if on else 0)
        gray=ImageOps.grayscale(im).convert('RGB')
        solid=Image.new('RGB',im.size,fx['目标色'])
        if mode=='保留选色':im=Image.composite(im,gray,mask)
        elif mode=='局部灰度':im=Image.composite(gray,im,mask)
        elif mode=='局部高亮':im=Image.composite(Image.blend(im,solid,.5),im,mask)
        elif mode=='淡化背景':im=Image.composite(im,Image.blend(gray,Image.new('RGB',im.size,'white'),.58),mask)
        else:im=Image.composite(solid,im,mask)
    if fx.get('不透明度',100)<100:im=Image.blend(Image.new('RGB',im.size,'white'),im,fx['不透明度']/100)
    return QImage(ImageQt(im)).copy()
def gallery():
    out={}
    for name,k in [('指示','箭头'),('分段','运动'),('双向','双向'),('弯曲','弯箭头'),('旋转','旋转'),('折线','折线')]:
        for i,angle in enumerate(range(0,360,45)):
            out[f'{name} / {angle}°']=dict(kind=k,angle=angle)
        for i in range(4):
            out[f'{name} / 变体 {i+1}']=dict(kind=k,h=[25,60,35,48][i],w=[85,66,108,92][i],shaft=[8,20,13,11][i],head=[16,34,31,24][i],mirror=i%2==1,bend=[90,135,200,300][i])
    for i in range(2,11):out['数量 / ×'+str(i)]=dict(kind='数量',label='×'+str(i))
    for k in 'ABCDEF':out['字母 / '+k]=dict(kind='字母',label=k)
    for k in ['圆角','直角','圆形','椭圆','空框']:out['放大 / '+k]=dict(kind='放大',shape=k)
    return out
def arrow(g,o):
    from render import pen,center_text
    k=o['kind'];w=o['w'];h=o['h'];msg=o['label']
    path=QPainterPath();a=w/2;b=h/2;end=min(w*.43,o.get('head',25));q=a-end
    y=min(b*.9,o.get('shaft',11));l=-a
    if k=='旋转':
        r=QRectF(-a*.79,-b*.76,w*.79,h*.76)
        path.arcMoveTo(r,90);path.arcTo(r,90,o.get('bend',255))
        stroke=QPainterPathStroker();stroke.setWidth(y);body=stroke.createStroke(path)
        t=path.currentPosition();tf=QTransform().translate(t.x(),t.y()).rotate(-path.angleAtPercent(1))
        tip=QPainterPath();tip.addPolygon(QPolygonF([QPointF(y*1.2,0),QPointF(-y*.55,-y),QPointF(-y*.55,y)]));tip.closeSubpath()
        path=body.united(tf.map(tip))
    elif k=='弯箭头':
        path.moveTo(-a,b);path.quadTo(-a,-b*.72,q,-b*.72);path.lineTo(q,-b);path.lineTo(a,-b*.25);path.lineTo(q,b*.55);path.lineTo(q,b*.1);path.quadTo(-a*.3,b*.1,-a,b)
    elif k=='折线':
        path.addPolygon(QPolygonF([QPointF(x,v) for x,v in [(l,b),(l,-y),(q,-y),(q,-b),(a,0),(q,b),(q,y),(l+2*y,y),(l+2*y,b)]]))
    else:
        if k=='运动':
            for j in range(2):path.addRect(l+j*w*.158,-y,w*.105,2*y)
            l+=w*.32
        pts=[(l,-y),(q,-y),(q,-b),(a,0),(q,b),(q,y),(l,y)]
        if k=='双向':pts=[(-a,0),(-q,-b),(-q,-y)]+pts[1:-1]+[(-q,y),(-q,b)]
        path.addPolygon(QPolygonF([QPointF(x,v) for x,v in pts]))
    path.closeSubpath();g.setBrush(QColor(o['color']));g.setPen(pen(o.get('edge','#ffffff'),o['stroke']*2) if o['stroke'] else Qt.NoPen);g.drawPath(path)
    g.setPen(Qt.NoPen);g.drawPath(path)
    if msg:
        if o['mirror']:g.scale(-1,1);g.translate(end,0)
        center_text(g,QRectF(-a,-y,w-end,2*y),msg,min(y*1.45,(w-end)*1.37/max(1,len(msg))),'#ffffff')
def magnify(g,d,o,scale):
    from render import pen,setup,prepared,center_text
    box=rect(o);c=box.center();a=QPointF(o['ax'],o['ay']);shape=o.get('shape','圆角')
    local=transform(o).inverted()[0].map(a)
    g.translate(c);g.rotate(o['angle']);g.translate(-c)
    delta=local-c;m=max(abs(delta.x())/box.width(),abs(delta.y())/box.height())*2
    edge=o.get('edge','#ffffff');lead=o.get('lead','三角')
    if m>1 and lead!='无':
        u=c+delta/m;v=o.get('tail',16);n=QPointF(0,v) if abs(delta.x())/box.width()>abs(delta.y())/box.height() else QPointF(v,0)
        g.setBrush(QColor(edge));g.setPen(pen(edge,2))
        if lead=='三角':g.drawPolygon(QPolygonF([local,u+n,u-n]))
        else:g.drawLine(local,u+n);g.drawLine(local,u-n)
    p=o['src'];own=bool(p['path'])
    if not own:
        i=int(d['split'] and a.y()>=sections(d)[0].bottom());part=sections(d)[i];p=d['panels'][i]
    img=prepared(p,bool(scale)) if shape!='空框' else QImage()
    clip=QPainterPath()
    if shape in ('圆形','椭圆'):clip.addEllipse(box)
    else:clip.addRoundedRect(box,0 if shape=='直角' else o.get('radius',22),0 if shape=='直角' else o.get('radius',22))
    if not img.isNull():
        if own:s=source_rect(img,box,p)
        else:
            src=source_rect(img,part,p);z=src.width()/part.width()
            s=QRectF(0,0,box.width()*z/o['zoom'],box.height()*z/o['zoom'])
            s.moveCenter(src.topLeft()+(a-part.topLeft())*z+QPointF(o.get('du',0),o.get('dv',0))*z/o['zoom'])
        factor=scale or min(4,max(1,abs(g.combinedTransform().m11())+abs(g.combinedTransform().m12())))
        out=QImage(max(1,round(box.width()*factor)),max(1,round(box.height()*factor)),QImage.Format_ARGB32_Premultiplied);out.fill(Qt.transparent)
        painter=QPainter(out);setup(painter);painter.scale(factor,factor);painter.translate(-box.topLeft());painter.setClipPath(clip);painter.fillPath(clip,Qt.white)
        painter.translate(c);painter.rotate(o.get('rotation',0));painter.scale(-1 if p['flip']^o['mirror'] else 1,1);painter.translate(-c)
        if p['flip']:s.moveLeft(img.width()-s.right())
        painter.drawImage(box,img,s);painter.end();g.drawImage(box,out)
    else:
        g.fillPath(clip,Qt.white)
        if not scale:center_text(g,box,'空框 · 双击填充',15,'#667c94')
    g.setBrush(Qt.NoBrush);g.setPen(pen(edge,o['stroke']+2));g.drawPath(clip)

