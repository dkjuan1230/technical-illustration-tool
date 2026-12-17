from canvas import *
import traceback,shutil
from functools import partial
DATA=ROOT.parent/'维修数模图'
IMAGES='图像 (*.jpg *.jpeg *.png *.bmp *.webp)'
STYLE="""
QWidget{font:13px 'Microsoft YaHei UI';color:#253651;background:#f4f6fa}
QMainWindow,QStatusBar,QMenuBar{background:#fff}
QPushButton,QLineEdit,QComboBox,QListWidget{background:white;border:1px solid #d6dfeb;border-radius:5px;padding:5px 7px;min-height:18px}
QPushButton:hover,QComboBox:hover{background:#eaf3ff;border-color:#669de5}
QPushButton:checked{background:#e0efff;color:#1261be;border:1px solid #3c89ed}
QPushButton#primary{background:#1765d8;color:white;border:none;font-weight:bold;padding:6px 12px}
QPushButton#primary:hover{background:#0c50bc}
QLabel#head{font-weight:bold;color:#49617d;padding:5px 0px}
QLabel#brand{font-size:16px;font-weight:bold;color:#155ac2}
QListWidget::item{padding:5px}
QListWidget::item:selected{background:#dcebff;color:#1356ae}
QScrollArea{border:none} QToolTip{background:white;color:#263750}
QSplitter::handle{background:#d7dfeb}
"""
def button(text,fn,primary=False):
    b=QPushButton(text);b.clicked.connect(lambda checked=False:fn())
    if primary:b.setObjectName('primary')
    return b
def head(text):
    a=QLabel(text);a.setObjectName('head');return a
def row(*widgets):
    h=QHBoxLayout();h.setSpacing(5)
    for b in widgets:
        if b is None:h.addStretch()
        else:h.addWidget(b if not isinstance(b,str) else QLabel(b))
    return h
def side(split,size):
    area=QScrollArea();area.setWidgetResizable(True);area.setMinimumWidth(size)
    inner=QWidget();area.setWidget(inner);split.addWidget(area)
    v=QVBoxLayout(inner);v.setSpacing(6);v.setContentsMargins(11,8,11,10);return v
class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.d=fresh();self.idx=-1;self.part=0;self.undo=[];self.redo=[];self.mode='选择'
        self.file=None;self.dirty=False;self.block=True;self.setAcceptDrops(True)
        self.folder=DATA if DATA.exists() else ROOT;self.seq=[];self.num=1;self.buttons={}
        self.auto=ROOT/'恢复'/'最近.json'
        self.resize(1390,885);self.setWindowTitle('数模标注工具   /   UP MODEL   1.0')
        host=QWidget();self.setCentralWidget(host);layout=QVBoxLayout(host);layout.setSpacing(8)
        top=QLabel('UP  数模标注');top.setObjectName('brand')
        self.frame=QComboBox();self.frame.setMinimumWidth(245)
        for brand,name,x,y,*_ in FRAMES:self.frame.addItem(f'{brand}   {name}   {x} × {y} mm')
        self.frame.activated.connect(self.frame_change)
        self.dpi=QComboBox();self.dpi.setMinimumWidth(62);self.dpi.addItems(['300','500','600']);self.dpi.activated.connect(self.resolution)
        self.title=QLineEdit();self.title.setPlaceholderText('输入图号');self.title.editingFinished.connect(self.edit_title)
        layout.addLayout(row(top,self.frame,self.dpi,'DPI',self.title,button('新建',self.new),button('打开工程',self.open_doc),button('保存',self.save),button('导出成品',self.output,True)))
        self.info=QLabel();self.compare=button('草图对照',self.compare_ref);self.compare.setCheckable(True)
        self.split=QCheckBox('上下双图');self.split.clicked.connect(self.toggle_split)
        self.showTitle=QCheckBox('图号');self.showTitle.clicked.connect(self.toggle_title)
        layout.addLayout(row(button('截图  F1',self.snap),button('导入  F2',self.import_file),button('粘贴',self.paste),button('参考图',partial(self.import_file,'ref')),self.compare,self.split,self.showTitle,None,self.info,button('撤销',self.back),button('重做',partial(self.back,True)),button('适应窗口',self.fit)))
        sp=QSplitter();layout.addWidget(sp,1);left=side(sp,198);self.leftarea=sp.widget(0);self.c=Canvas(self);sp.addWidget(self.c);right=side(sp,234)
        sp.setSizes([205,920,245]);sp.setStretchFactor(1,1)
        for title,tools in [('常用工具',['选择','底图','编号','放大','字母','文字','高亮','矩形']),('指示与运动',['箭头','数量','运动','双向','弯箭头','尺寸'])]:
            left.addWidget(head(title));grid=QGridLayout();left.addLayout(grid)
            for j,k in enumerate(tools):
                b=button(k,partial(self.tool,k));b.setCheckable(True);self.buttons[k]=b;b.setFixedHeight(48)
                if k not in ('选择','底图','放大','文字','尺寸','矩形'):
                    pix=QPixmap(78,64);pix.fill(Qt.transparent);g=QPainter(pix);setup(g)
                    obj=item(k,39,32,{'编号':'1','字母':'A','数量':'×2'}.get(k,''))
                    obj.update(ax=1,ay=59,color='#ef9d28' if k=='高亮' else '#1f3149')
                    draw_item(g,self.d,obj,0);g.end();b.setIcon(QIcon(pix));b.setIconSize(QSize(30,26))
                else:b.setText({'矩形':'框选区','选择':'↖ 选择','底图':'调底图','放大':'⊕ 放大','文字':'T  文字','尺寸':'尺寸线'}[k])
                grid.addWidget(b,j//2,j%2)
        left.addWidget(button('＋  导入 SVG 素材',self.asset))
        left.addWidget(head('底图队列'));left.addWidget(button('打开文件夹',self.queue))
        self.files=QListWidget();self.files.setMinimumHeight(75);self.files.itemDoubleClicked.connect(self.next_image);left.addWidget(self.files,1)
        left.addLayout(row(button('上一张',partial(self.step,-1)),button('下一张',partial(self.step,1))))
        right.addWidget(head('画面与裁剪'));self.panel=QComboBox();self.panel.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.panel.setMinimumContentsLength(14);self.panel.activated.connect(self.change_part);right.addWidget(self.panel)
        right.addLayout(row(button('换底图',self.import_file),button('水平翻转',self.flip),button('重置',self.reset_bg)))
        right.addLayout(row(button('细节图',partial(self.import_file,'detail')),button('截取细节 F4',partial(self.snap,True))))
        self.name=head('对象属性');right.addWidget(self.name)
        self.fields={};grid=QGridLayout();right.addLayout(grid)
        for j,(key,label) in enumerate(zip(('x','y','w','h','angle','zoom','stroke','label'),('X','Y','宽','高','角度','倍率','白边','内容'))):
            inp=QLineEdit();inp.setMinimumWidth(40);inp.setMaximumWidth(73)
            inp.editingFinished.connect(partial(self.prop,key));self.fields[key]=inp
            grid.addWidget(QLabel(label),j//2,j%2*2);grid.addWidget(inp,j//2,j%2*2+1)
        self.color=button('颜色',self.pick)
        right.addLayout(row(self.color,button('镜像',partial(self.action,'mirror')),button('复制',partial(self.action,'copy'))))
        right.addLayout(row(button('编号靠上',partial(self.align,True)),button('编号靠下',partial(self.align,False))))
        right.addWidget(head('图层   ·   从上到下'));self.layers=QListWidget();self.layers.setMinimumHeight(85);right.addWidget(self.layers,1)
        self.layers.currentRowChanged.connect(self.select)
        for keys in [('上移','下移','置顶','置底'),('显隐','锁定','删除')]:
            right.addLayout(row(*(button(k,partial(self.action,k)) for k in keys)))
        self.keys=[]
        for key,fn in [('F1',self.snap),('F2',self.import_file),('F4',partial(self.snap,True)),('Ctrl+S',self.save),('Ctrl+Shift+S',partial(self.save,True)),('Ctrl+O',self.open_doc),('Ctrl+E',self.output),('Ctrl+Z',self.back),('Ctrl+Y',partial(self.back,True)),('Ctrl+D',partial(self.action,'copy')),('Esc',partial(self.tool,'选择')),('Ctrl+0',self.fit)]:
            s=QShortcut(QKeySequence(key),self);s.activated.connect(fn);self.keys.append(s)
        self.timer=QTimer(self);self.timer.timeout.connect(self.autosave);self.timer.start(30000)
        self.tool('选择');self.refresh()
        self.info.setMinimumWidth(205);self.info.setSizePolicy(QSizePolicy.Minimum,QSizePolicy.Preferred)
        if type(self)==Studio and '--check' not in sys.argv and self.auto.exists() and self.ask('发现自动保存的编辑记录，恢复上次工作？'):self.read(self.auto)
    def ask(self,msg):return QMessageBox.question(self,'数模标注工具',msg)==QMessageBox.Yes
    def warn(self,msg):QMessageBox.information(self,'数模标注工具',msg)
    def selected(self):return self.d['items'][self.idx] if 0<=self.idx<len(self.d['items']) else None
    def checkpoint(self):
        self.undo.append(copy.deepcopy(self.d));self.undo=self.undo[-70:];self.redo.clear();self.dirty=True
    def back(self,reverse=False):
        a,b=(self.redo,self.undo) if reverse else (self.undo,self.redo)
        if a:
            b.append(self.d);self.d=a.pop();self.dirty=True;self.idx=-1;self.part=0;self.tool('选择');self.refresh()
    def fit(self):self.c.reset();self.refresh()
    def tool(self,k):
        self.mode=k;self.c.pending=None;self.c.update()
        for name,b in self.buttons.items():b.setChecked(name==k)
        self.c.setFocus();self.c.setCursor(Qt.ArrowCursor if k=='选择' else Qt.OpenHandCursor if k=='底图' else Qt.CrossCursor)
        self.statusBar().showMessage({'选择':'拖动对象移动   ·   滚轮缩放视图   ·   中键平移   ·   双击放大框换图   ·   Ctrl + E 导出','底图':'拖动平移底图，滚轮缩放底图，Esc 退出','放大':'先点零件，再点放大框中心','编号':'先点零件，再点编号中心','尺寸':'点击尺寸线的两个端点'}.get(k,'点击画布放置'+k+'，Esc 返回选择'))
    def refresh(self):
        self.block=True;d=self.d;sz=pixels(d)
        self.frame.setCurrentIndex(d['frame']);self.dpi.setCurrentText(str(d['dpi']));self.title.setText(d['title'])
        self.showTitle.setChecked(d['showTitle']);self.split.setChecked(d['split'])
        self.info.setText(f"{sz.width()} × {sz.height()} px   ·   {self.c.zoom:.0%}   "+('● 未保存' if self.dirty else ''))
        self.panel.clear()
        for i,r in enumerate(sections(d)):
            p=d['panels'][i];self.panel.addItem((['上图','下图'][i] if d['split'] else '底图')+f"  {p['z']:.0%}   "+Path(p['path']).name)
        self.panel.setCurrentIndex(self.part)
        self.layers.clear()
        for t in reversed(d['items']):self.layers.addItem(('○ ' if not t['visible'] else '● ')+t['kind']+'  '+t['label']+('  [锁]' if t['locked'] else ''))
        self.layers.setCurrentRow(len(d['items'])-1-self.idx if self.idx>=0 else -1)
        o=self.selected();self.name.setText((o['kind'] if o else '对象属性')+'   /   mm')
        for k,f in self.fields.items():
            active=bool(o and not o['locked'] and (k!='zoom' or o['kind']=='放大') and (k!='angle' or o['kind']!='编号'))
            f.setEnabled(active)
            f.setText('' if not active else str(o[k]) if k=='label' else str(round(o[k]/(10 if k in ('x','y','w','h','stroke') else 1),2)))
        self.color.setStyleSheet('background:'+o['color']+';color:white' if o else '')
        self.c.update();self.block=False
    def select(self,j):
        if not self.block and j>=0:
            self.idx=len(self.d['items'])-1-j;self.tool('选择');self.refresh()
    def change_part(self,i):self.part=i
    def resolution(self,*_):self.checkpoint();self.d['dpi']=int(self.dpi.currentText());self.refresh()
    def toggle_title(self,v):self.checkpoint();self.d['showTitle']=v;self.refresh()
    def toggle_split(self,v):self.checkpoint();self.d['split']=v;self.part=0;self.refresh()
    def edit_title(self):
        if not self.block and self.title.text()!=self.d['title']:
            self.checkpoint();self.d['title']=self.title.text();self.refresh()
    def frame_change(self,i):
        self.checkpoint();old=bounds(self.d);spec=preset(i);self.d.update(frame=i,spec=spec,dpi=spec['dpi'],showTitle=spec['show'],split=i in (1,6));self.part=0
        r=bounds(self.d)
        for o in self.d['items']:
            for k in ('x','ax'):o[k]*=r.width()/old.width()
            for k in ('y','ay'):o[k]*=r.height()/old.height()
        self.fit()

    def insert(self,p,a):
        self.checkpoint();k=self.mode
        label={'编号':str(self.num),'字母':'A','文字':'说明','数量':'×2','尺寸':'mm'}.get(k,'')
        if k=='编号':self.num=max([int(u['label']) for u in self.d['items'] if u['kind']=='编号' and u['label'].isdigit()]+[0])+1;label=str(self.num)
        t=item(k,p.x(),p.y(),label);t['id']=uuid.uuid4().hex
        if a is not None:
            t.update(ax=a.x(),ay=a.y())
            if k=='尺寸':t.update(x=(a.x()+p.x())/2,y=(a.y()+p.y())/2,w=max(15,math.hypot(a.x()-p.x(),a.y()-p.y())),angle=math.degrees(math.atan2(p.y()-a.y(),p.x()-a.x())))
        if k=='高亮':t['color']='#ffbd00'
        if k=='素材':t['svg']=self.svg
        if k!='放大':
            for parent in reversed(self.d['items']):
                if parent['kind']=='放大' and parent['visible'] and rect(parent).contains(p):
                    t['parent']=parent['id'];break
        if k=='编号' and FRAMES[self.d['frame']][2]>=160:t.update(w=43,h=43)
        self.d['items'].append(t);self.idx=len(self.d['items'])-1;self.tool('选择');self.refresh()
    def asset(self):
        path=QFileDialog.getOpenFileName(self,'选择 SVG 素材',str(self.folder),'SVG (*.svg)')[0]
        if path:
            self.svg=Path(path).read_text(encoding='utf-8-sig')
            if QSvgRenderer(self.svg.encode()).isValid():self.tool('素材')
            else:self.warn('无法读取 SVG')
    def prop(self,k):
        o=self.selected()
        if not o or self.block or o['locked']:return
        v=self.fields[k].text()
        if k!='label':
            try:v=float(v)*(10 if k in ('x','y','w','h','stroke') else 1)
            except ValueError:return self.refresh()
            if not math.isfinite(v) or abs(v)>8000:return self.refresh()
            if k in ('w','h'):v=max(10,min(2000,v))
            if k=='zoom':v=max(.1,min(v,30))
            if k=='stroke':v=max(0,min(v,30))
        if v!=o[k]:
            self.checkpoint()
            if k in ('x','y'):move(o,v-o[k] if k=='x' else 0,v-o[k] if k=='y' else 0,self.d['items'])
            else:o[k]=v
            if k in ('w','h') and o['kind']=='编号':o.update(w=v,h=v)
            if k=='zoom' and o['src']['path']:o['src']['z']=v
            self.refresh()
    def align(self,top):
        o=self.selected()
        if not o or o['kind']!='编号' or o['locked']:return self.warn('请选择一个未锁定的编号')
        self.checkpoint();o['x']=o['ax'];o['y']=o['h']/2+55 if top else bounds(self.d).height()-o['h']/2-30
        self.refresh()
    def pick(self):
        o=self.selected()
        if o and not o['locked']:
            c=QColorDialog.getColor(QColor(o['color']),self)
            if c.isValid():self.checkpoint();o['color']=c.name();self.refresh()
    def action(self,k):
        o=self.selected();lst=self.d['items']
        if not o or (o['locked'] and k not in ('锁定','显隐')):return
        self.checkpoint()
        if k=='copy':
            t=copy.deepcopy(o);t.update(id=uuid.uuid4().hex,x=o['x']+18,y=o['y']+18);lst.append(t);self.idx=len(lst)-1
        elif k=='删除':
            lst.pop(self.idx);self.idx=-1
            for t in lst:
                if t['parent']==o['id']:t['parent']=''
        elif k in ('上移','下移','置顶','置底'):
            lst.pop(self.idx);self.idx=max(0,min(len(lst),{'上移':self.idx+1,'下移':self.idx-1,'置顶':len(lst),'置底':0}[k]));lst.insert(self.idx,o)
        else:
            key={'显隐':'visible','锁定':'locked','mirror':'mirror'}[k];o[key]=not o[key]
        self.refresh()
    def flip(self):
        self.checkpoint();p=self.d['panels'][self.part];p.update(flip=not p['flip'],u=1-p['u']);self.refresh()
    def reset_bg(self):
        self.checkpoint();self.d['panels'][self.part].update(z=1.,u=.5,v=.5,flip=False);self.refresh()
    def import_file(self,kind='base'):
        f=QFileDialog.getOpenFileName(self,'选择图像',str(self.folder),IMAGES)[0]
        if f:self.assign(f,kind)
    def assign(self,f,kind='base'):
        load(f);self.folder=Path(f).parent;p=self.d['panels'][self.part];o=self.selected()
        if kind=='detail' and (not o or o['kind']!='放大' or o['locked']):
            self.warn('请先选中未锁定的放大框');return
        self.checkpoint()
        if kind=='detail':o.update(src=panel(f),zoom=1)
        elif kind=='ref':p['ref']=f;self.compare.setChecked(True);self.c.overlay=True
        else:
            if not self.d['title'] or self.d['title']==title_for(p['path']):self.d['title']=title_for(f)
            self.d['panels'][self.part]=panel(f);self.d['panels'][self.part]['ref']=paired(f)
            if '副本' in Path(f).stem:self.warn('当前选择了副本，请检查是否含有红色批注。若有，请改用干净底图。')
            self.compare.setChecked(False);self.c.overlay=False
        self.tool('选择');self.refresh()
    def compare_ref(self):
        if self.compare.isChecked() and not any(p['ref'] for p in self.d['panels']):
            self.compare.setChecked(False);self.import_file('ref')
        self.c.overlay=self.compare.isChecked();self.c.update()
    def snap(self,detail=False):
        raise NotImplementedError('使用专业工作台截图')
    def take(self,img,detail=False):
        if img.isNull():return self.warn('没有可用的图像')
        path=ROOT/'底图'/('shot_'+uuid.uuid4().hex[:12]+'.png');path.parent.mkdir(exist_ok=True)
        if not img.save(str(path)):return self.warn('截图未能保存')
        self.assign(str(path),'detail' if detail else 'base')
    def paste(self):self.take(QApplication.clipboard().image())
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        f=e.mimeData().urls()[0].toLocalFile()
        if f.lower().endswith('.json'):self.read(Path(f))
        elif Path(f).is_dir():self.queue(f)
        else:self.assign(f)
    def keyPressEvent(self,e):
        if e.matches(QKeySequence.Paste):self.paste()
        elif e.key()==Qt.Key_Delete:self.action('删除')
        else:super().keyPressEvent(e)
    def queue(self,f=None):
        f=f or QFileDialog.getExistingDirectory(self,'选择草图文件夹',str(self.folder))
        if not f:return
        self.folder=Path(f);self.seq=sorted(p for p in self.folder.rglob('*') if p.suffix.lower() in ('.jpg','.png','.jpeg','.webp') and '标注输出' not in p.parts)
        self.files.clear()
        for p in self.seq:
            entry=QListWidgetItem(p.stem);entry.setToolTip(str(p));self.files.addItem(entry)
        if self.seq:self.files.setCurrentRow(0);self.next_image()
    def step(self,n):
        i=self.files.currentRow()+n
        if 0<=i<len(self.seq):self.files.setCurrentRow(i);self.next_image()
    def next_image(self,*_):
        if self.files.currentRow()>=0 and self.confirm():
            f=self.seq[self.files.currentRow()];self.replace(fresh(self.d['frame']));self.assign(str(f))
    def confirm(self):
        if not self.dirty:return True
        choice=QMessageBox.question(self,'未保存的编辑','是否保存当前工程？',QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel)
        return choice==QMessageBox.Discard or (choice==QMessageBox.Save and self.save())
    def closeEvent(self,e):
        if self.confirm():self.auto.unlink(missing_ok=True);e.accept()
        else:e.ignore()
    def replace(self,d,file=None):
        self.auto.unlink(missing_ok=True);self.d=d;self.idx=-1;self.part=0;self.file=file;self.dirty=False
        self.undo.clear();self.redo.clear();self.compare.setChecked(False);self.c.overlay=False
        self.num=max([int(t['label']) for t in d['items'] if t['kind']=='编号' and t['label'].isdigit()]+[0])+1
        self.tool('选择');self.fit()
    def new(self):
        if self.confirm():self.replace(fresh(self.d['frame']))
    def autosave(self):
        if self.dirty:
            self.auto.parent.mkdir(exist_ok=True);write_json(self.auto,self.d)
    def safe_title(self):
        return re.sub(r'[\\/:*?"<>|]','_',self.d['title']).strip('. ') or '未命名'
    def save(self,as_new=False):
        path=None if as_new else self.file
        if not path:
            folder=ROOT/'工程';folder.mkdir(exist_ok=True)
            f=QFileDialog.getSaveFileName(self,'保存工程',str(folder/(self.safe_title()+'.json')),'工程 (*.json)')[0]
            if not f:return False
            path=Path(f)
        doc=copy.deepcopy(self.d)
        for p in doc['panels']+[t['src'] for t in doc['items']]:
            for k in ('path','ref'):
                if p[k]:
                    try:p[k]=os.path.relpath(p[k],path.parent)
                    except ValueError:pass
        write_json(path,doc);self.file=path;self.dirty=False;self.auto.unlink(missing_ok=True);self.refresh()
        self.statusBar().showMessage('已保存  '+str(path));return True
    def open_doc(self):
        f=QFileDialog.getOpenFileName(self,'打开工程',str(ROOT),'工程 (*.json)')[0]
        if f:self.read(Path(f))
    def read(self,path):
        if path!=self.auto and not self.confirm():return
        def find(s):
            if not s:return ''
            name=Path(s).name
            for p in [path.parent/Path(s),path.parent/name,path.parent.parent/name]:
                if p.is_file():return str(p.resolve())
            hits=list(DATA.rglob(name)) if DATA.exists() else []
            if len(hits)==1:return str(hits[0])
            f=QFileDialog.getOpenFileName(self,'重新关联 '+name,str(self.folder),IMAGES)[0]
            if not f:raise ValueError('取消关联，未打开工程')
            return f
        d=json.loads(path.read_text(encoding='utf-8-sig'));old=d.get('version')==1
        if old:d=legacy(d,find)
        elif d.get('version')==2:
            for p in d['panels']+[t['src'] for t in d['items']]:
                for k in ('path','ref'):p[k]=find(p[k])
        else:raise ValueError('无法识别工程格式')
        for o in d['items']:o.setdefault('id',uuid.uuid4().hex)
        bounds(d);pixels(d)
        self.replace(d,None if old or path==self.auto else path)
        if old or path==self.auto:self.dirty=True;self.refresh()
    def output(self):
        if not self.d['panels'][0]['path']:return self.warn('请先导入底图')
        if self.d['split'] and not self.d['panels'][1]['path'] and not self.ask('下图仍为空白，继续导出？'):return
        folder=ROOT/'成品';folder.mkdir(exist_ok=True)
        f=QFileDialog.getExistingDirectory(self,'选择导出目录 · PNG + SVG + PDF',str(folder))
        if not f:return
        paths=[Path(f)/(self.safe_title()+e) for e in ('.png','.svg','.pdf')]
        if any(p.exists() for p in paths) and not self.ask('存在同名成品，覆盖这组文件？'):return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for p in paths:export(self.d,p)
        finally:QApplication.restoreOverrideCursor()
        self.statusBar().showMessage('已导出 PNG、SVG、PDF   '+str(paths[0].parent))
        if self.ask('已导出 PNG、SVG、PDF。打开输出文件夹？'):QDesktopServices.openUrl(QUrl.fromLocalFile(f))

def errors(t,v,tb):
    (ROOT/'error.log').write_text(''.join(traceback.format_exception(t,v,tb)),encoding='utf8')
    QMessageBox.warning(None,'操作未完成',str(v))
