from production import *
from functools import partial
def btn(name,fn):
    b=QPushButton(name);b.clicked.connect(lambda _:fn());return b
def gridrow(*xs):
    row=QHBoxLayout()
    for x in xs:row.addWidget(x)
    return row
def askform(w,title,fields):
    dlg=QDialog(w);dlg.setWindowTitle(title);dlg.setMinimumWidth(410)
    body=QVBoxLayout(dlg);sc=QScrollArea();sc.setWidgetResizable(True);body.addWidget(sc)
    pane=QWidget();sc.setWidget(pane);form=QFormLayout(pane);values={}
    for name,data in fields.items():
        if type(data)==bool:
            f=QCheckBox();f.setChecked(data);values[name]=f.isChecked
        elif type(data)==tuple:
            v,lo,hi=data
            f=QDoubleSpinBox();f.setDecimals(2);f.setRange(lo,hi);f.setValue(v);values[name]=f.value
        elif type(data)==list:
            f=QComboBox();f.addItems(list(dict.fromkeys(data)));values[name]=f.currentText
        else:
            f=QLineEdit(str(data));values[name]=f.text
            if str(data).startswith('#') or name in ['输出目录','ICC','监听目录']:
                def choose(field,key):
                    if key=='ICC':s=QFileDialog.getOpenFileName(dlg,'CMYK 配置',field.text(),'ICC (*.icc *.icm)')[0]
                    elif '目录' in key:s=QFileDialog.getExistingDirectory(dlg,key,field.text())
                    else:
                        c=QColorDialog.getColor(QColor(field.text()),dlg);s=c.name() if c.isValid() else ''
                    if s:field.setText(s)
                f=gridrow(f,btn('选择',partial(choose,f,name)))
        form.addRow(name,f)
    body.addLayout(gridrow(btn('取消',dlg.reject),btn('确定',dlg.accept)))
    dlg.resize(465,min(680,112+len(fields)*42))
    if dlg.exec():return {name:fn() for name,fn in values.items()}
class Photo(QDialog):
    def __init__(self,w,p):
        super().__init__(w);self.setWindowTitle('底图调色  /  原图保持不变')
        self.source=load(p['path']).scaled(720,520,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.fx={'亮度':100,'对比度':100,'不透明度':100,'处理':'原色','选色':'#215977','目标色':'#ffffff','容差':32,'paint':[]}|copy.deepcopy(p.get('fx',{}))
        layout=QVBoxLayout(self);self.view=QLabel();self.view.setFixedSize(self.source.size());self.view.mousePressEvent=self.hit;self.view.mouseMoveEvent=self.hit
        layout.addWidget(self.view,0,Qt.AlignCenter)
        self.mode=QComboBox();self.mode.addItems(['原色','保留选色','局部灰度','局部高亮','淡化背景','颜色替换']);self.mode.setCurrentText(self.fx['处理'])
        self.mode.currentTextChanged.connect(partial(self.setval,'处理'))
        self.brush=QComboBox();self.brush.addItems(['吸取原图颜色','蒙版增加','蒙版擦除'])
        self.sample=btn('选色',partial(self.color,'选色'));self.target=btn('目标色',partial(self.color,'目标色'))
        layout.addLayout(gridrow(self.mode,self.brush,self.sample,self.target,btn('清空蒙版',lambda:self.setval('paint',[]))))
        for k,hi in [('亮度',200),('对比度',200),('不透明度',100),('容差',255)]:
            s=QSlider(Qt.Horizontal);s.setRange(0,hi);s.setValue(self.fx[k]);label=QLabel(str(s.value()))
            s.valueChanged.connect(partial(self.setval,k));s.valueChanged.connect(lambda v,l=label:l.setText(str(v)))
            layout.addLayout(gridrow(QLabel(k),s,label))
        layout.addLayout(gridrow(btn('取消',self.reject),btn('恢复原色',self.reset),btn('应用调色',self.accept)));self.paint()
    def reset(self):self.fx={};self.accept()
    def setval(self,k,v):self.fx[k]=v;self.paint()
    def color(self,k):
        c=QColorDialog.getColor(QColor(self.fx[k]),self)
        if c.isValid():self.setval(k,c.name())
    def hit(self,e):
        pt=e.position().toPoint()
        if not self.source.rect().contains(pt):return
        if self.brush.currentIndex()==0:self.setval('选色',self.source.pixelColor(pt).name())
        else:self.fx['paint'].append([pt.x()/self.source.width(),pt.y()/self.source.height(),.017,self.brush.currentIndex()==1]);self.paint()
    def paint(self):
        self.view.setPixmap(QPixmap.fromImage(effects(self.source,{'fx':self.fx})))
        for b,k in [(self.sample,'选色'),(self.target,'目标色')]:b.setText(k+' '+self.fx[k]);b.setStyleSheet('border-bottom:5px solid '+self.fx[k])
class Tiles(QListWidget):
    def startDrag(self,actions):
        if not self.currentItem():return
        md=QMimeData();md.setData('application/x-upmaterial',json.dumps(self.lib.bank[self.currentItem().text()]).encode())
        drag=QDrag(self);drag.setMimeData(md);drag.setPixmap(self.currentItem().icon().pixmap(66,48));drag.exec(Qt.CopyAction)
class Library(QDialog):
    def __init__(self,w):
        super().__init__(w);self.w=w;self.setWindowTitle('矢量素材库   /   双击放置');self.resize(755,570)
        self.bank=gallery();self.path=ROOT/'素材库'/FRAMES[w.d['frame']][0]
        self.fav=w.cfg.setdefault('收藏',[]);self.history=w.cfg.setdefault('最近',[])
        l=QVBoxLayout(self);self.search=QLineEdit();self.search.setPlaceholderText('搜索名称或角度')
        self.group=QComboBox();self.group.addItems(['全部','收藏','最近','自定义']+sorted({n.split(' / ')[0] for n in self.bank}))
        l.addLayout(gridrow(self.search,self.group,btn('导入 SVG 文件夹',self.add)))
        self.box=Tiles();self.box.lib=self;self.box.setViewMode(QListView.IconMode);self.box.setIconSize(QSize(85,55));self.box.setGridSize(QSize(131,95));self.box.setResizeMode(QListView.Adjust);self.box.setMovement(QListView.Static);self.box.setDragEnabled(True)
        self.search.textChanged.connect(self.draw);self.group.currentTextChanged.connect(self.draw);self.box.itemDoubleClicked.connect(self.apply)
        l.addWidget(self.box);l.addLayout(gridrow(btn('收藏 / 移除',self.star),btn('替换选中',lambda:self.apply(replace=True)),btn('放置素材',self.apply)))
        self.scan()
    def scan(self):
        for f in self.path.glob('*.svg'):
            data=f.read_text(encoding='utf-8-sig',errors='replace')
            if QSvgRenderer(data.encode()).isValid():self.bank['自定义 / '+f.stem]=dict(kind='素材',svg=data)
        self.draw()
    def add(self):
        folder=QFileDialog.getExistingDirectory(self,'导入 SVG 文件夹')
        if not folder:return
        self.path.mkdir(parents=True,exist_ok=True)
        for f in Path(folder).glob('*.svg'):
            if not (self.path/f.name).exists():shutil.copy2(f,self.path/f.name)
        self.scan();self.group.setCurrentText('自定义')
    def star(self):
        if self.box.currentItem():
            n=self.box.currentItem().text()
            if n in self.fav:self.fav.remove(n)
            else:self.fav.append(n)
            self.w.persist();self.draw()
    def draw(self,*args):
        self.box.clear();cat=self.group.currentText()
        for name in self.history if cat=='最近' else self.bank:
            if name not in self.bank or self.search.text().lower() not in name.lower():continue
            if cat not in ('全部','最近') and not (cat=='收藏' and name in self.fav or name.startswith(cat+' /')):continue
            v=self.bank[name];o=item(v['kind'],60,46)|v;pix=QPixmap(120,92);pix.fill(QColor('#eef2f8'));g=QPainter(pix);setup(g)
            if v['kind']=='放大':center_text(g,QRectF(0,0,120,92),v['shape'],22,'#245eae')
            else:draw_item(g,self.w.d,o,0)
            g.end();self.box.addItem(QListWidgetItem(QIcon(pix),name))
    def apply(self,*args,replace=False):
        if not self.box.currentItem():return
        name=self.box.currentItem().text();v=self.bank[name];w=self.w
        if replace:
            t=w.selected()
            if not t or t['locked'] or '放大' in (t['kind'],v['kind']):return w.warn('请先选中可替换的普通标注')
            w.checkpoint();t.update(v|{k:t[k] for k in ['angle','w','h']});t['label']=v.get('label','');w.refresh()
        else:
            w.tool(v['kind']);w.pending_style=v
            if 'svg' in v:w.svg=v['svg']
        if name in self.history:self.history.remove(name)
        self.history[:]=[name]+self.history[:19];w.persist();self.accept()

