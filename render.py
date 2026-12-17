from model import *
from graphics import *
from collections import OrderedDict
from PySide6.QtSvg import QSvgRenderer
QImageReader.setAllocationLimit(768)
cache=OrderedDict()
def load(path,full=False):
    if not path:return QImage()
    key=(path,full,Path(path).stat().st_mtime_ns)
    if key not in cache:
        rd=QImageReader(path);rd.setAutoTransform(True)
        if not full and max(rd.size().width(),rd.size().height())>2300:
            rd.setScaledSize(rd.size().scaled(2300,2300,Qt.KeepAspectRatio))
        img=rd.read()
        if img.isNull():raise ValueError('图片读取失败 '+path+' '+rd.errorString())
        if full:return img
        if len(cache)>=9:cache.popitem(last=False)
        cache[key]=img
    return cache[key]
@lru_cache(4)
def filtered(path,stamp,fx):
    return effects(load(path),json.loads(fx))
def prepared(p,full=False):
    img=base_image(p,full)
    return img.flipped(Qt.Vertical) if p.get('vertical') else img
def base_image(p,full=False):
    if not p['path'] or not p.get('fx'):return load(p['path'],full)
    if full:return effects(load(p['path'],True),p)
    return filtered(p['path'],Path(p['path']).stat().st_mtime_ns,json.dumps(dict(fx=p['fx'])))
def pen(color,w):
    return QPen(QColor(color),w,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)
def center_text(g,r,msg,size,color,font='Arial'):
    f=QFont(font);f.setPixelSize(round(size));g.setFont(f);g.setPen(QColor(color))
    g.drawText(r,Qt.AlignCenter,str(msg))
def setup(g):
    g.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform|QPainter.TextAntialiasing)
def raster(g,r,img,s,scale,rounded=0,flip=False):
    if img.isNull():return
    if flip:img=img.flipped(Qt.Horizontal)
    if scale or rounded:
        k=scale or min(4,max(1,g.combinedTransform().m11()))
        out=QImage(max(1,round(r.width()*k)),max(1,round(r.height()*k)),QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        a=QPainter(out);setup(a);a.scale(out.width()/r.width(),out.height()/r.height())
        box=QRectF(0,0,r.width(),r.height())
        path=QPainterPath();path.addRoundedRect(box,rounded,rounded);a.setClipPath(path)
        a.fillRect(box,Qt.white);a.drawImage(box,img,s);a.end()
        g.drawImage(r,out)
    else:g.drawImage(r,img,s)
def draw_page(g,d,scale=0,overlay=False):
    setup(g);page=bounds(d);g.fillRect(page,Qt.white)
    parts=sections(d)
    for i,r in enumerate(parts):
        p=d['panels'][i];img=prepared(p,bool(scale))
        if not img.isNull():
            raster(g,r,img,source_rect(img,r,p),scale,flip=p['flip'])
            del img
        if overlay and p['ref']:
            img=load(p['ref']);g.save();g.setOpacity(float(overlay) if type(overlay)==float else .65)
            ref=p.copy();ref['u']+=p.get('alignX',0);ref['v']+=p.get('alignY',0)
            if p.get('vertical'):img=img.flipped(Qt.Vertical)
            raster(g,r,img,source_rect(img,r,ref),0,flip=p['flip']);g.restore()
    if len(parts)>1 and d['frame']!=6:
        g.setPen(pen('#cccccc',1.76));g.drawLine(parts[1].topLeft(),parts[1].topRight())
    hidden={t.get('id') for t in d['items'] if t['kind']=='放大' and not t['visible']}
    for o in d['items']:
        if not o['visible'] or o.get('parent') in hidden:continue
        g.save()
        try:draw_item(g,d,o,scale)
        finally:g.restore()
    if d['title'] and d['showTitle']:
        size=round(rule(d)['title']*254/72);f=QFont(rule(d)['font']);f.setPixelSize(size);g.setFont(f)
        box=QRectF(0,0,max(230 if d['frame']>=5 else 140,QFontMetricsF(f).horizontalAdvance(d['title'])+12),max(35,size*1.45))
        g.fillRect(box,QColor('#eceef0'));center_text(g,box,d['title'],size,'#161616',rule(d)['font'])
    g.setBrush(Qt.NoBrush);g.setPen(pen(['#d1d3d4','#dddddd','#dddddd','#020202','#241916','#d1d3d4','#d1d3d4','#dddddd'][d['frame']],3.52));g.drawRect(page)
def draw_item(g,d,o,scale):
    k=o['kind'];r=rect(o);a=QPointF(o['ax'],o['ay']);b=r.center()
    color=o['color'];white='#ffffff';w=o['stroke'];msg=o['label']
    if k=='放大':return magnify(g,d,o,scale)
    spec=rule(d)
    if k=='编号':
        big=FRAMES[d['frame']][2]>=160
        if not big:g.setPen(pen(white,spec['halo']*254/72));g.drawLine(a,b)
        if big and color=='#111111':color='#808080'
        g.setPen(pen(color,spec['line']*254/72));g.drawLine(a,b)
        g.setBrush(Qt.white)
        if not big:g.setPen(pen(white,6));g.drawEllipse(r)
        g.setPen(pen(color,spec['line']*254/72));g.drawEllipse(r)
        center_text(g,r,msg,min(spec['number']*254/72,r.width()*1.25/max(1,len(msg))),'#111111',spec['font']);return
    g.translate(b);g.rotate(o['angle'])
    if o['mirror']:g.scale(-1,1)
    if k in ('箭头','运动','旋转','双向','弯箭头','数量','折线'):return arrow(g,o)
    g.scale(r.width()/100,r.height()/60)
    box=QRectF(-50,-30,100,60)
    if k=='素材':
        QSvgRenderer(o['svg'].encode()).render(g,box);return
    if k=='文字':
        g.scale(100/r.width(),60/r.height());box=QRectF(-r.width()/2,-r.height()/2,r.width(),r.height())
        g.fillRect(box,QColor(255,255,255,225));center_text(g,box,msg,min(r.height()*.8,r.width()*.96/max(1,len(msg))),color);return
    if k=='字母':
        if k=='字母':g.setBrush(Qt.white);g.setPen(Qt.NoPen);g.drawEllipse(box)
        else:g.fillRect(box,QColor(255,255,255,225))
        center_text(g,box,msg,min(50,155/max(1,len(msg))) if k=='字母' else min(45,90/max(1,len(msg))),color);return
    if k in ('高亮','矩形'):
        g.setPen(pen(color,2));g.setBrush(Qt.NoBrush)
        if k=='高亮':
            c=QColor(color);c.setAlpha(105);g.setBrush(c);g.drawEllipse(box)
        else:g.drawRect(box)
        return
    if k=='尺寸':
        g.setPen(pen(color,1));g.drawLine(-50,0,50,0)
        for x in [-49,49]:
            g.drawLine(x,-19,x,19);g.drawLine(x,0,x*.8,8);g.drawLine(x,0,x*.8,-8)
        center_text(g,QRectF(-45,-31,90,28),msg,19,color);return
def export(d,path):
    r=bounds(d);sz=pixels(d);dpi=d['dpi'];ext=path.suffix.lower()
    if ext=='.png':
        out=QImage(sz,QImage.Format_RGB32);out.fill(Qt.white)
        out.setDotsPerMeterX(round(dpi/.0254));out.setDotsPerMeterY(round(dpi/.0254))
    elif ext=='.svg':
        out=QSvgGenerator();out.setFileName(str(path));out.setResolution(254)
        out.setViewBox(r);out.setSize(r.size().toSize())
    else:
        out=QPdfWriter(str(path));out.setResolution(dpi)
        out.setPageSize(QPageSize(r.size()/10,QPageSize.Millimeter,'Frame',QPageSize.ExactMatch))
        out.setPageMargins(QMarginsF(0,0,0,0),QPageLayout.Millimeter)
    g=QPainter(out)
    if not g.isActive():raise OSError(str(path))
    try:
        if ext!='.svg':g.scale(out.width()/r.width(),out.height()/r.height())
        draw_page(g,d,dpi/254)
    finally:g.end()
    if ext=='.png' and not out.save(str(path)):raise OSError(str(path))
    del out


    if ext=='.pdf':
        from pypdf import PdfReader,PdfWriter
        from io import BytesIO
        pdf=PdfReader(BytesIO(path.read_bytes()))
        writer=PdfWriter();page=writer.add_page(pdf.pages[0]);page.scale_to(r.width()*72/254,r.height()*72/254)

        with path.open('wb') as f:writer.write(f)
