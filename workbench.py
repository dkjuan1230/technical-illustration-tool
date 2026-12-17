from dialogs import *
import ctypes
from ctypes import wintypes
class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self,win):
        super().__init__();self.win=win;self.map={}
        QApplication.instance().installNativeEventFilter(self)
    def switch(self,on):
        for i in self.map:ctypes.windll.user32.UnregisterHotKey(None,i)
        self.map={}
        if on:
            for i,fn in enumerate((self.win.snap,self.win.import_file,self.win.repeat,partial(self.win.snap,True))):
                if ctypes.windll.user32.RegisterHotKey(None,1401+i,0x4000,112+i):self.map[1401+i]=fn
            if len(self.map)!=4:self.win.statusBar().showMessage('部分 F1–F4 快捷键已被其他程序占用')
    def nativeEventFilter(self,event,msg):
        if bytes(event)==b'windows_generic_MSG':
            m=wintypes.MSG.from_address(int(msg))
            if m.message==0x312 and m.wParam in self.map:
                if not QApplication.activeModalWidget() and not self.win.capturing:
                    QTimer.singleShot(0,self.map[m.wParam])
                return True,0
        return False,0
class Region(QWidget):
    def __init__(self,w,detail,repeat=False):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.w=w;self.detail=detail;self.start=None;self.drag=False
        self.s=QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        self.pix=self.s.grabWindow(0);geo=self.s.geometry();self.setGeometry(geo);self.setCursor(Qt.CrossCursor)
        box=rect(w.selected()) if detail else sections(w.d)[w.part]
        self.ratio=box.width()/box.height();self.lock=True
        self.key='区域'+self.s.name()+str(round(self.ratio,4))
        self.r=QRectF(*w.cfg.get(self.key,[0,0,0,0]))
        if self.r.isEmpty() or not QRectF(self.rect()).contains(self.r):
            h=min(geo.height()*.72,geo.width()*.72/self.ratio);self.r=QRectF(0,0,h*self.ratio,h);self.r.moveCenter(QRectF(self.rect()).center())
        if repeat and self.key in w.cfg:QTimer.singleShot(0,self.finish)
        else:self.show();self.activateWindow();self.setFocus()
    def paintEvent(self,e):
        g=QPainter(self);g.drawPixmap(0,0,self.pix);g.fillRect(self.rect(),QColor(9,18,30,165))
        g.save();g.setClipRect(self.r);g.drawPixmap(0,0,self.pix);g.restore()
        g.setPen(pen('#36a7ff',2));g.drawRect(self.r);g.setBrush(Qt.white);g.drawEllipse(self.r.bottomRight(),6,6)
        g.fillRect(QRectF(12,10,720,38),QColor('#173052'));g.setPen(Qt.white)
        g.drawText(26,35,('锁定比例' if self.lock else '自由比例')+'   ·   框内拖动移动，框外拖动重画，滚轮缩放    P 切换比例    Enter / 双击确认    Esc 取消')
        g.end()
    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:self.close();return
        self.start=e.position();self.prev=QRectF(self.r);self.drag=self.r.contains(self.start)
        if (self.r.bottomRight()-self.start).manhattanLength()<17:self.start=self.r.topLeft();self.drag=False
    def clamp(self):
        self.r.moveLeft(max(0,min(self.r.x(),self.width()-self.r.width())));self.r.moveTop(max(0,min(self.r.y(),self.height()-self.r.height())));self.update()
    def mouseMoveEvent(self,e):
        if self.start is None:return
        v=e.position()-self.start
        if self.drag:self.r=self.prev.translated(v)
        else:
            x=min(abs(v.x()),self.width(),self.height()*self.ratio) if self.lock else abs(v.x())
            y=x/self.ratio if self.lock else abs(v.y())
            self.r=QRectF(self.start,self.start+QPointF(math.copysign(x,v.x()),math.copysign(y,v.y()))).normalized()
        self.clamp()
    def mouseReleaseEvent(self,e):self.start=None
    def wheelEvent(self,e):
        f=1.08**(e.angleDelta().y()/120);size=self.r.size()*f
        if size.width()<=self.width() and size.height()<=self.height() and min(size.width(),size.height())>=10:
            c=self.r.center();self.r.setSize(size);self.r.moveCenter(c);self.clamp()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:self.close()
        elif e.key() in (Qt.Key_Return,Qt.Key_Enter):self.finish()
        elif e.key()==Qt.Key_P:
            self.lock=not self.lock
            if self.lock:self.r.setWidth(min(self.width(),self.r.height()*self.ratio));self.r.setHeight(self.r.width()/self.ratio)
            self.clamp()
    def mouseDoubleClickEvent(self,e):self.finish()
    def closeEvent(self,e):self.w.capturing=False;self.w.restore()
    def finish(self):
        if min(self.r.width(),self.r.height())<9:self.close();return
        f=self.pix.devicePixelRatio();r=self.r
        self.w.cfg[self.key]=list(r.getRect());self.w.persist()
        image=self.pix.copy(QRectF(r.topLeft()*f,r.size()*f).toRect()).toImage()
        self.close();self.w.take(image,self.detail)
        if not self.detail and self.w.cfg.get('截图标注',True):
            if not self.w.d['split']:self.w.background=(self.pix.toImage(),QRectF(r.topLeft()*f,r.size()*f),self.w.d['panels'][0]['path'])
            self.w.direct(True)
class Desk(QDialog):
    def __init__(self,w):
        super().__init__(w,Qt.Window|Qt.WindowStaysOnTopHint);self.setWindowTitle('UP  /  截图工作台');self.w=w
        v=QVBoxLayout(self);self.frame=QComboBox()
        self.frame.addItems([w.frame.itemText(i) for i in range(len(FRAMES))]);self.frame.activated.connect(w.frame_change)
        self.tip=QLabel();v.addWidget(self.frame);v.addWidget(self.tip)
        b=btn('开始截图   F1',w.snap);b.setObjectName('primary');b.setMinimumHeight(42);v.addWidget(b)
        v.addLayout(gridrow(btn('导入图片  F2',w.import_file),btn('复用区域  F3',w.repeat)))
        v.addLayout(gridrow(btn('设置',w.settings),btn('返回编辑器',w.restore)))
        pin=QCheckBox('窗口置顶');pin.setChecked(True);pin.toggled.connect(self.pin);v.addWidget(pin)
    def pin(self,v):self.setWindowFlag(Qt.WindowStaysOnTopHint,v);self.show()
    def reject(self):self.w.restore()
    def closeEvent(self,e):self.w.restore()

