from render import *
from PySide6.QtWidgets import *
import uuid
class Canvas(QWidget):
    def __init__(self,win):
        super().__init__();self.win=win;self.setMouseTracking(True)
        self.setMinimumSize(340,290);self.setFocusPolicy(Qt.StrongFocus)
        self.reset();self.overlay=False;self.drag='';self.pending=None;self.hover=QPointF()
    def reset(self):
        self.zoom=1.;self.offset=QPointF();self.pending=None;self.drag='';self.update()
    def metrics(self):
        r=bounds(self.win.d)
        self.k=min((self.width()-78)/r.width(),(self.height()-85)/r.height())*self.zoom
        self.base=QPointF(self.width()/2,self.height()/2)-r.center()*self.k+self.offset
    def loc(self,e):
        self.metrics();return (e.position()-self.base)/self.k
    def paintEvent(self,event):
        self.metrics();w=self.win;r=bounds(w.d)
        g=QPainter(self);g.fillRect(self.rect(),QColor('#252e3a'));setup(g)
        g.translate(self.base);g.scale(self.k,self.k)
        g.fillRect(r.translated(4/self.k,5/self.k),QColor('#18202a'))
        if w.background and w.background[2]==w.d['panels'][0]['path'] and w.mode!='底图' and w.d['panels'][0]['z']==1:
            image,src,_=w.background;z=r.width()/src.width()
            g.setOpacity(.48);g.drawImage(QRectF(-src.topLeft()*z,QSizeF(image.size())*z),image);g.setOpacity(1)
        if w.mode=='底图':
            q=w.d['panels'][w.part];box=sections(w.d)[w.part]
            if q['path'] and Path(q['path']).exists():
                im=prepared(q);src=source_rect(im,box,q);z=box.width()/src.width()
                g.setOpacity(.37);g.drawImage(QRectF(box.topLeft()-src.topLeft()*z,QSizeF(im.size())*z),im.flipped(Qt.Horizontal) if q['flip'] else im);g.setOpacity(1.)
        g.save();g.setClipRect(r)
        try:draw_page(g,w.d,overlay=w.opacity if self.overlay else False)
        except Exception as ex:w.statusBar().showMessage(str(ex))
        g.restore()
        if not w.d['panels'][0]['path'] and not w.d['items']:
            g.resetTransform()
            center_text(g,QRectF(self.rect()).translated(0,-18),'拖入数模图，开始标注',21,'#37475c')
            center_text(g,QRectF(self.rect()).translated(0,20),'F1  截图      /      F2  导入      /      Ctrl + V  粘贴',13,'#63768e')
            g.translate(self.base);g.scale(self.k,self.k)
        g.setBrush(Qt.NoBrush);g.setPen(pen('#328cff',1.6/self.k))
        if w.grid:
            g.save();g.setPen(pen('#6596b9',.65/self.k));m=rule(w.d)['margin']*10
            g.drawRect(r.adjusted(m,m,-m,-m))
            for x in range(0,int(r.width()),50):
                g.drawLine(QPointF(x,0),QPointF(x,r.height()));center_text(g,QRectF(x-18/self.k,-20/self.k,36/self.k,18/self.k),str(x//10),max(1,11/self.k),'white')
            for y in range(0,int(r.height()),50):
                g.drawLine(QPointF(0,y),QPointF(r.width(),y));center_text(g,QRectF(-35/self.k,y-10/self.k,30/self.k,20/self.k),str(y//10),max(1,11/self.k),'white')
            g.restore()
        if self.drag=='marquee':g.drawRect(QRectF(self.start,self.hover).normalized())
        for t in w.chosen():
            if t!=w.selected():g.drawPolygon(transform(t).map(QPolygonF(rect(t))))
        o=w.selected()
        if o and o['visible']:
            b=rect(o);tf=transform(o);g.drawPolygon(tf.map(QPolygonF(b)));g.setBrush(Qt.white)
            handles=[tf.map(b.bottomRight())]
            if o['kind'] in ('编号','放大'):
                handles.append(QPointF(o['ax'],o['ay']))
            if o['kind']!='编号':
                t=b.center()-QPointF(0,b.height()/2+20/self.k)
                g.drawLine(tf.map(t),tf.map(QPointF(b.center().x(),b.top())));handles.append(tf.map(t))
            for p in handles:g.drawEllipse(p,5/self.k,5/self.k)
        if self.pending is not None:g.drawLine(self.pending,self.hover)
        g.end()
    def part(self,p):
        return int(self.win.d['split'] and p.y()>bounds(self.win.d).height()/2)
    def mousePressEvent(self,e):
        self.changed=False;w=self.win;self.setFocus();p=self.loc(e);self.start=p;self.last=e.position()
        if e.button()==Qt.MiddleButton:self.drag='pan';return
        if e.button()==Qt.RightButton:w.tool('选择');return
        if not bounds(w.d).contains(p) and (w.selected() is None or w.mode!='选择'):return
        w.part=self.part(p)
        if w.mode=='底图':self.drag='bg';w.refresh();return
        if w.mode!='选择':
            if w.mode in ('编号','放大','尺寸') and self.pending is None:
                self.pending=p;w.statusBar().showMessage('再点击一次确定标注位置，右键取消');return
            w.insert(p,self.pending);self.pending=None;return
        o=w.selected()
        if o and o['visible'] and not o['locked']:
            b=rect(o);lp=transform(o).inverted()[0].map(p)
            if (b.bottomRight()-lp).manhattanLength()<13/self.k:self.drag='size'
            elif o['kind'] in ('编号','放大'):
                if (QPointF(o['ax'],o['ay'])-p).manhattanLength()<13/self.k:self.drag='anchor'
            if not self.drag and o['kind']!='编号' and (b.center()-QPointF(0,b.height()/2+20/self.k)-lp).manhattanLength()<14/self.k:self.drag='rotate'
            if self.drag:return
        old={t["id"] for t in w.chosen()};w.idx=-1
        for j in reversed(range(len(w.d['items']))):
            t=w.d['items'][j]
            tr=QTransform();tr.translate(t['x'],t['y']);tr.rotate(-t['angle']);tr.translate(-t['x'],-t['y'])
            if t['visible'] and not t['locked'] and rect(t).contains(tr.map(p)):
                if not w.shown(t):continue
                if e.modifiers()&Qt.ControlModifier:
                    w.set_multi(old^{t['id']});return
                w.idx=j;w.multi=old if t['id'] in old else set()
                self.drag='move'
                if e.modifiers()&Qt.AltModifier and t['kind']=='放大'  :self.drag='detail'
                elif e.modifiers()&Qt.AltModifier:w.action('copy');self.changed=True
                break
        if w.idx<0:w.multi=set();self.drag='marquee';self.hover=p
        w.refresh()
    def mouseMoveEvent(self,e):
        p=self.loc(e);self.hover=p;w=self.win;o=w.selected()
        if self.drag=='pan':
            self.offset+=e.position()-self.last;self.last=e.position()
        elif self.drag and self.drag!='marquee':
            v=p-self.start;self.start=p
            if v.manhattanLength()<.001:return
            if not self.changed:w.checkpoint();self.changed=True
            old=copy.deepcopy(o)
            if self.drag in ('bg','detail'):
                q,r=(w.d['panels'][w.part],sections(w.d)[w.part]) if self.drag=='bg' else (o['src'],rect(o))
                prev=q.copy()
                if self.drag=='detail':v=QTransform().rotate(-o['angle']-o.get('rotation',0)).map(v)
                if q['path']:
                    im=load(q['path']);s=source_rect(im,r,q)
                    q['u']-=v.x()*s.width()/r.width()/im.width();q['v']-=v.y()*s.height()/r.height()/im.height()
                elif self.drag=='detail':o.update(du=o.get('du',0)-v.x(),dv=o.get('dv',0)-v.y())
                if self.drag=='bg' and w.track:anchor_update(w.d,w.part,prev)
            elif o:
                if self.drag=='move':
                    w.shift(v.x(),v.y())
                    if e.modifiers()&Qt.ShiftModifier and o['kind']=='编号':
                        key='x' if abs(o['x']-o['ax'])<abs(o['y']-o['ay']) else 'y';o[key]=o['a'+key]
                if self.drag=='anchor':o.update(ax=p.x(),ay=p.y())
                if self.drag=='size':
                    v=QTransform().rotate(-o['angle']).map(v);width=min(2000,max(14,o['w']+v.x()*2))
                    o['h']=o['h']*width/o['w'] if o['kind'] in ('编号','字母') or o.get('ratio') or o.get('shape')=='圆形' else min(2000,max(14,o['h']+v.y()*2));o['w']=width
                if self.drag=='rotate':
                    ang=math.degrees(math.atan2(p.y()-o['y'],p.x()-o['x']))+90
                    o['angle']=round(ang/w.step_angle)*w.step_angle if e.modifiers()&Qt.ShiftModifier else ang
                if self.drag in ('size','rotate'):resize_children(w.d,o,old)
        self.update()
    def mouseReleaseEvent(self,e):
        w=self.win
        if self.drag=='marquee':
            box=QRectF(self.start,self.loc(e)).normalized()
            w.set_multi({t['id'] for t in w.d['items'] if w.shown(t) and not t['locked'] and box.contains(visual(t))})
        if self.drag=='move' and self.changed and w.magnet:w.snap_align()
        if self.drag:w.refresh()
        self.drag=''
    def mouseDoubleClickEvent(self,e):
        o=self.win.selected()
        if o and o['kind']=='放大':self.win.detail_edit()
    def wheelEvent(self,e):
        w=self.win;p=self.loc(e);o=w.selected();f=1.1**(e.angleDelta().y()/120)
        if w.mode=='底图' or (o and not o['locked'] and o['kind']=='放大' and rect(o).contains(p) and e.modifiers()&Qt.AltModifier):
            w.checkpoint()
            if w.mode=='底图':w.part=self.part(p);q=w.d['panels'][w.part]
            elif o['src']['path']:q=o['src']
            else:o['zoom']=max(.2,min(30,o['zoom']*f));q=None
            if q:
                before=q.copy();prev=q['z'];q['z']=max(.1,min(30,q['z']*f))
                if w.mode=='底图' and q['path']:
                    part=sections(w.d)[w.part];im=load(q['path']);s=source_rect(im,part,q)
                    q['u']+=(p.x()-part.center().x())*s.width()/part.width()/im.width()*(q['z']/prev-1)
                    q['v']+=(p.y()-part.center().y())*s.height()/part.height()/im.height()*(q['z']/prev-1)
                    if w.track:anchor_update(w.d,w.part,before)
                elif w.mode!='底图':o['zoom']=q['z']
        else:
            self.zoom=max(.2,min(12,self.zoom*f));self.metrics();self.offset+=e.position()-self.base-p*self.k
        w.refresh()

