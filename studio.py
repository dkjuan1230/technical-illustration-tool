from workbench import *
from base import Studio,DATA,IMAGES,STYLE
import traceback
DEFAULT=dict(全局快捷键=False,截图标注=True,导出返回=False,监听目录='',输出目录='',分类=True,自动命名=False,前缀='B60VS-101-',序号=1,位数=4,步长=1,跳过重名=True,ICC=r'C:\Windows\System32\spool\drivers\color\RSWOP.icm',png=True,svg=True,pdf=True,jpg=False,tif=False,json=True,thumb=True,original=False,csv=True)
class Pro(Studio):
    def __init__(self):
        self.cfgfile=ROOT/'工作台设置.json';self.cfg=DEFAULT.copy()
        if self.cfgfile.exists():self.cfg.update(json.loads(self.cfgfile.read_text(encoding='utf8')))
        self.multi=set();self.grid=False;self.magnet=True;self.track=True;self.opacity=.65;self.step_angle=45
        self.background=None;self.capturing=False;self.running=False;self.direct_mode=False;self.pending_style={};self.keep=False;self.clip=[];self.clean=None;self.ready=False
        super().__init__()
        QApplication.clipboard().dataChanged.connect(lambda:self.clip.clear())
        self.setWindowTitle('UP MODEL   /   数模标注工具  2.0')
        self.clean=copy.deepcopy(self.d);self.auto=ROOT/'恢复'/f'记录-{os.getpid()}-{uuid.uuid4().hex[:6]}.json'
        self.desk=Desk(self);self.hotkeys=Hotkeys(self);self.watched={};self.fileCheck=QTimer(self);self.fileCheck.timeout.connect(self.receive)
        self.make_menu()
        self.tray=QSystemTrayIcon(self.style().standardIcon(QStyle.SP_ComputerIcon),self)
        traymenu=QMenu(self);traymenu.addAction('返回编辑器',self.restore);traymenu.addAction('工作台',self.mini);traymenu.addAction('退出',self.close)
        self.tray.setContextMenu(traymenu);self.tray.activated.connect(lambda r:self.restore() if r==QSystemTrayIcon.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        self.specs=[preset(i) for i in range(8)];self.ready=True
        if '--check' not in sys.argv:
            self.hotkeys.switch(self.cfg['全局快捷键']);self.init_watch()
            self.replace(fresh(self.cfg.get('模板',0)))
            if self.cfg.get('精度'):self.d['dpi']=self.cfg['精度'];self.clean=copy.deepcopy(self.d)
        self.refresh()
    def persist(self):
        self.cfg.update(模板=self.d['frame'],精度=self.d['dpi']);write_json(self.cfgfile,self.cfg)
    def make_menu(self):
        bar=self.menuBar()
        def menu(title,actions):
            m=bar.addMenu(title)
            for label,fn in actions:
                a=m.addAction(label);a.triggered.connect(lambda _,func=fn:func())
            return m
        menu('文件',[('工作台',self.mini),('另存工程   Ctrl+Shift+S',partial(self.save,True)),('打包工程与图片',self.package),('恢复未保存工程',self.recover),('打开输出目录',self.open_out),('最小化至托盘',self.to_tray),('退出',self.close)])
        menu('截图',[('选择区域  F1',self.snap),('复用上次区域  F3',self.repeat),('放大图  F4',partial(self.snap,True)),('切换全屏标注  F11',lambda:self.direct(not self.direct_mode)),('VisView 导出目录接收',self.settings)])
        menu('编辑',[(k,partial(self.command,k)) for k in ['全选','组合','取消组合','复制选区','粘贴选区','锁定','解锁全部','取样样式','应用样式']])
        menu('排版',[(k,partial(self.arrange,k)) for k in ['左对齐','右对齐','水平居中','顶部对齐','底部对齐','垂直居中','水平等距','垂直等距','统一角度','统一尺寸','编号自动排布','放大框避让']])
        view=menu('视图',[('草图并排与差异',self.compare_dialog),('参考图平移配准',self.auto_register),('成品预览',self.preview),('吸附角度',self.angle_dialog)])
        for label,key in [('标尺和网格','grid'),('对齐吸附','magnet'),('底图调整时跟随零件','track'),('连续放置','keep')]:
            a=view.addAction(label);a.setCheckable(True);a.setChecked(getattr(self,key));a.toggled.connect(lambda v,k=key:self.toggle_option(k,v))
        menu('图像',[('调色、吸管与蒙版',self.photo),('垂直翻转',self.vertical),('粘贴至放大框',lambda:self.take(QApplication.clipboard().image(),True)),('同组细节图',self.related)])
        menu('素材',[('矢量素材库',self.library),('浮动拖放素材库',self.move_library),('高级属性',self.advanced),('放大框内容',self.detail_edit)])
        menu('生产',[('出图检查',self.check),('批量处理工程',self.batch),('品牌规范',self.brand),('命名与输出设置',self.settings)])
        menu('帮助',[('查看使用说明',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/'使用说明.md'))))])
        for key,fn in [('F3',self.repeat),('F11',lambda:self.direct(not self.direct_mode)),('Ctrl+G',partial(self.command,'组合')),('Ctrl+Shift+G',partial(self.command,'取消组合')),('Ctrl+L',partial(self.command,'锁定')),('Ctrl+M',self.library),('Ctrl+P',self.preview)]:
            q=QShortcut(QKeySequence(key),self);q.activated.connect(fn);self.keys.append(q)
        lay=self.centralWidget().layout()
        self.tip=QLabel();self.tip.setStyleSheet('color:#1463b8;font-weight:bold')
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,100);self.slider.setValue(65);self.slider.setFixedWidth(80);self.slider.valueChanged.connect(self.fade)
        lay.insertLayout(2,gridrow(btn('工作台',self.mini),btn('固定截图 F3',self.repeat),btn('素材库  Ctrl+M',self.library),btn('调色与蒙版',self.photo),btn('高级属性',self.advanced),btn('出图检查',self.check),btn('批量生产',self.batch),btn('设置',self.settings),QLabel('参考'),self.slider,self.tip))
    def fade(self,v):self.opacity=v/100;self.c.update()
    def toggle_option(self,k,v):setattr(self,k,v);self.c.update()
    def angle_dialog(self):
        a,ok=QInputDialog.getItem(self,'旋转吸附','Shift 旋转时吸附角度',['15','30','45','90'],2,False)
        if ok:self.step_angle=int(a)
    def ask(self,msg):
        box=QMessageBox(self);box.setWindowTitle('数模标注工具');box.setText(msg);yes=box.addButton('确定',QMessageBox.AcceptRole);box.addButton('取消',QMessageBox.RejectRole);box.exec();return box.clickedButton()==yes
    def warn(self,msg):
        box=QMessageBox(self);box.setWindowTitle('数模标注工具');box.setText(msg);box.addButton('知道了',QMessageBox.AcceptRole);box.exec()
    def confirm(self):
        if self.d==self.clean:return True
        b=QMessageBox(self);b.setWindowTitle('保存修改');b.setText('是否保存对「'+self.safe_title()+'」的修改？')
        yes=b.addButton('保存',QMessageBox.AcceptRole);no=b.addButton('不保存',QMessageBox.DestructiveRole);cancel=b.addButton('取消',QMessageBox.RejectRole)
        b.setDefaultButton(yes);b.setEscapeButton(cancel);b.exec()
        return b.clickedButton()==no or (b.clickedButton()==yes and self.save())
    def replace(self,d,file=None):
        self.background=None;self.multi.clear();self.clean=copy.deepcopy(d);super().replace(d,file)
    def save(self,as_new=False):
        if super().save(as_new):
            self.clean=copy.deepcopy(self.d);self.refresh();return True
        return False
    def read(self,path):
        before=self.d;super().read(path)
        if before is not self.d:
            if self.dirty:self.clean=None
            self.refresh()
    def recover(self):
        f=QFileDialog.getOpenFileName(self,'选择要恢复的记录',str(self.auto.parent),'记录 (*.json)')[0]
        if f:
            prev=self.d;self.read(Path(f))
            if prev is not self.d:self.file=None;self.clean=None;self.refresh()
    def closeEvent(self,e):
        if self.running:e.ignore();self.warn('正在生成文件，请等待当前任务完成或先停止队列。');return
        if not self.confirm():e.ignore();return
        self.auto.unlink(missing_ok=True);self.hotkeys.switch(False);self.persist();self.tray.hide();self.desk.hide();e.accept();QApplication.quit()
    def refresh(self):
        if self.ready:
            self.dirty=self.d!=self.clean
            if self.undo and self.undo[-1]==self.d:self.undo.pop()
            n=len(self.chosen());self.tip.setText(f'选中 {n} 项' if n>1 else ('下张 '+self.nextname() if self.cfg['自动命名'] else ''))
            self.desk.tip.setText('当前  '+self.safe_title()+'    /    '+str(self.d['dpi'])+' DPI\n下一张  '+self.nextname());self.desk.frame.setCurrentIndex(self.d['frame'])
        super().refresh()
        if self.ready:
            for i,f in enumerate(FRAMES):
                spec=rule(self.d) if i==self.d['frame'] else self.specs[i]
                self.frame.setItemText(i,f"{f[0]}   {f[1]}   {spec['width']:g} × {spec['height']:g} mm")
                self.desk.frame.setItemText(i,self.frame.itemText(i))
    def tool(self,k):
        self.pending_style={}
        if k!='选择':self.multi.clear()
        super().tool(k)
    def select(self,j):
        if not self.block:self.multi.clear()
        super().select(j)
    def back(self,reverse=False):self.multi.clear();super().back(reverse)
    def insert(self,p,a):
        preset_style=self.pending_style;kind=self.mode;self.multi.clear();super().insert(p,a);t=self.selected();spec=rule(self.d)
        if t['kind']=='编号':t.update(w=spec['diameter']*10,h=spec['diameter']*10)
        if t['kind']=='放大':t['radius']=spec['corner']*10
        elif t['kind']!='高亮':t['color']=spec['arrow']
        t.update(preset_style)
        if t.get('shape')=='圆形':t['h']=t['w']
        if self.keep:self.tool(kind);self.pending_style=preset_style
        self.refresh()
    def prop(self,k):
        o=self.selected();old=copy.deepcopy(o);super().prop(k)
        if o and old!=o:
            if k in ['w','h'] and (o.get('shape')=='圆形' or o.get('ratio')):
                other='h' if k=='w' else 'w';o[other]=old[other]*o[k]/old[k]
            if k in ['w','h','angle']:resize_children(self.d,o,old)
            self.refresh()
    def shown(self,t):
        return t['visible'] and not any(p['id']==t['parent'] and not p['visible'] for p in self.d['items'])
    def chosen(self,children=False):
        o=self.selected();ids=self.multi|({o['id']} if o else set());lst=self.d['items']
        groups={t.get('group') for t in lst if t['id'] in ids and t.get('group')}
        roots={t['id'] for t in lst if t['id'] in ids or t.get('group') in groups}
        return [t for t in lst if (t['id'] in roots or children and t['parent'] in roots) and (children or t['parent'] not in roots)]
    def set_multi(self,ids):
        self.multi=ids;self.idx=next((i for i,t in enumerate(self.d['items']) if t['id'] in ids),-1);self.refresh()
    def shift(self,x,y):
        for t in self.chosen():
            if not t['locked']:move(t,x,y,self.d['items'])
    def snap_align(self):
        t=self.selected()
        if not t or len(self.chosen())!=1:return
        b=bounds(self.d);v=[]
        for k,size in [('x','w'),('y','h')]:
            edge=b.width() if k=='x' else b.height();gaps=[edge/2-t[k]]
            for u in self.d['items']:
                if u!=t and self.shown(u):
                    gaps.extend(u[k]-t[k]+side*(u[size]-t[size])/2 for side in [-1,0,1])
            best=min(gaps,key=abs);v.append(best if abs(best)*self.c.k<5 else 0)
        self.shift(*v)
    def duplicate(self,items):
        if not items:return
        self.checkpoint();ids={t['id']:uuid.uuid4().hex for t in items};groups={}
        for o in items:
            t=copy.deepcopy(o);t.update(id=ids[o['id']],parent=ids.get(o['parent'],''),locked=False)
            if t.get('group'):t['group']=groups.setdefault(t['group'],uuid.uuid4().hex)
            for k in ['x','y','ax','ay']:t[k]+=18
            self.d['items'].append(t)
        self.set_multi(set(ids.values()))
    def action(self,key):
        items=self.chosen(True)
        if not items:return
        if key=='copy':return self.duplicate(items)
        if key not in ['锁定','显隐'] and any(t['locked'] for t in items):return self.warn('选区含锁定对象，请先解锁。')
        self.checkpoint();lst=self.d['items'];ids={t['id'] for t in items};other=[t for t in lst if t['id'] not in ids]
        if key=='删除':self.d['items']=other;self.idx=-1;self.multi.clear()
        elif key in ['上移','下移','置顶','置底']:
            j=lst.index(items[0]);i=max(0,min(len(other),{'置顶':len(other),'置底':0,'上移':j+1,'下移':j-1}[key]))
            current=self.selected();self.d['items']=other[:i]+items+other[i:];self.idx=self.d['items'].index(current)
        else:
            k={'锁定':'locked','显隐':'visible','mirror':'mirror'}[key];val=not self.selected()[k]
            for t in items if key=='锁定' else self.chosen():t[k]=val
        self.refresh()
    def command(self,k):
        lst=self.d['items'];ts=self.chosen()
        if k=='全选':return self.set_multi({t['id'] for t in lst if self.shown(t) and not t['locked']})
        if k=='粘贴选区':return self.duplicate(self.clip)
        if k=='复制选区':self.clip=copy.deepcopy(self.chosen(True));return
        if k=='锁定':return self.action('锁定')
        if k=='取样样式' and ts:self.sample={n:v for n,v in ts[0].items() if n in ('color','stroke','edge','shaft','head','angle')};return
        self.checkpoint();group=uuid.uuid4().hex if k=='组合' else ''
        if k=='解锁全部':
            for t in lst:t['locked']=False
        for t in ts:
            if t['locked']:continue
            if k in ('组合','取消组合'):t['group']=group
            if k=='应用样式':t.update(getattr(self,'sample',{}))
        self.refresh()
    def keyPressEvent(self,e):
        if e.matches(QKeySequence.SelectAll):self.command('全选')
        elif e.matches(QKeySequence.Copy):self.command('复制选区')
        elif e.matches(QKeySequence.Paste) and self.clip:self.duplicate(self.clip)
        elif e.key() in (Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down):
            n=10 if e.modifiers()&Qt.ShiftModifier else 1;self.checkpoint()
            self.shift(*{Qt.Key_Left:(-n,0),Qt.Key_Right:(n,0),Qt.Key_Up:(0,-n),Qt.Key_Down:(0,n)}[e.key()]);self.refresh()
        elif e.key()==Qt.Key_Space:self.c.overlay=True;self.c.update()
        else:super().keyPressEvent(e)
    def keyReleaseEvent(self,e):
        if e.key()==Qt.Key_Space:self.c.overlay=self.compare.isChecked();self.c.update()
        else:super().keyReleaseEvent(e)

    def arrange(self,k):
        ts=[t for t in self.chosen() if not t['locked']];page=bounds(self.d)
        if k=='编号自动排布':
            self.checkpoint()
            for top in [True,False]:
                ns=sorted([t for t in self.d['items'] if t['kind']=='编号' and not t['parent'] and not t['locked'] and self.shown(t) and (t['ay']<=page.height()/2)==top],key=lambda t:t['ax'])
                for j,t in enumerate(ns):t.update(x=(j+1)*page.width()/(len(ns)+1),y=69 if top else page.height()-47)
        elif k=='放大框避让':
            self.checkpoint()
            for t in self.d['items']:
                if t['kind']!='放大' or t['locked']:continue
                boxes=[visual(u) for u in self.d['items'] if u!=t and self.shown(u) and u['parent']!=t['id']]
                boxes.append(QRectF(0,0,230,35))
                candidates=[]
                for i in range(6):
                    for j in range(6):
                        b=QRectF(12+(page.width()-24-t['w'])*i/5,12+(page.height()-24-t['h'])*j/5,t['w'],t['h'])
                        score=sum(max(0,r.intersected(b).width())*max(0,r.intersected(b).height()) for r in boxes)
                        delta=b.center()-QPointF(t['ax'],t['ay'])
                        candidates.append((score+delta.manhattanLength()+100000*b.contains(QPointF(t['ax'],t['ay'])),b))
                best=min(candidates,key=lambda a:a[0])[1];v=best.center()-rect(t).center();move(t,v.x(),v.y(),self.d['items'])
        elif len(ts)<2:return self.warn('请框选或 Ctrl 点选至少两个对象')
        else:
            self.checkpoint();key='x' if k in ('左对齐','右对齐','水平居中','水平等距') else 'y'
            size='w' if key=='x' else 'h'
            low=min(t[key]-t[size]/2 for t in ts);hi=max(t[key]+t[size]/2 for t in ts)
            oldpos={t["id"]:t[key] for t in ts}
            for j,t in enumerate(sorted(ts,key=lambda t:t[key])):
                old=t.copy()
                if k=='统一角度':t['angle']=ts[0]['angle']
                elif k=='统一尺寸':t.update(w=ts[0]['w'],h=ts[0]['h'])
                else:
                    target=(low+hi)/2
                    if k in ['左对齐','顶部对齐']:target=low+t[size]/2
                    if k in ['右对齐','底部对齐']:target=hi-t[size]/2
                    if '等距' in k:
                        space=(hi-low-sum(a[size] for a in ts))/(len(ts)-1)
                        target=low+sum(a[size] for a in sorted(ts,key=lambda a:oldpos[a['id']])[:j])+space*j+t[size]/2
                    move(t,target-t[key] if key=='x' else 0,target-t[key] if key=='y' else 0,self.d['items'])
                resize_children(self.d,t,old)
        self.refresh()
    def library(self):Library(self).exec()
    def advanced(self):
        o=self.selected()
        if not o or o['locked']:return self.warn('请选中未锁定的对象')
        mag=o['kind']=='放大'
        fields={'锁定比例':o.get('ratio',False),'描边色':o.get('edge','#ffffff')}
        if mag:
            fields.update(形状=[o.get('shape','圆角'),'圆角','直角','圆形','椭圆','空框'],引线=[o.get('lead','三角'),'三角','双线','无'],圆角毫米=(o.get('radius',22)/10,0,50),指向宽度毫米=(o.get('tail',16)/5,.1,50),内容旋转=(o.get('rotation',0),-360,360))
        else:fields.update(杆宽毫米=(o.get('shaft',11)/5,.1,20),头长毫米=(o.get('head',25)/10,.1,20),圆弧角度=(o.get('bend',255),30,345))
        v=askform(self,'高级属性 · '+o['kind'],fields)
        if not v:return
        self.checkpoint();old=o.copy();o.update(ratio=v['锁定比例'],edge=v['描边色'])
        if mag:
            o.update(shape=v['形状'],lead=v['引线'],radius=v['圆角毫米']*10,tail=v['指向宽度毫米']*5,rotation=v['内容旋转'])
            if o['shape']=='圆形':o['h']=o['w']
            resize_children(self.d,o,old)
        else:o.update(shaft=v['杆宽毫米']*5,head=v['头长毫米']*10,bend=v['圆弧角度'])
        self.refresh()
    def detail_edit(self):
        o=self.selected()
        if not o or o['locked'] or o['kind']!='放大':return self.warn('请选中放大框')
        dlg=QDialog(self);dlg.setWindowTitle('放大图内容');v=QVBoxLayout(dlg)
        def original():
            self.checkpoint();o.update(src=panel(),zoom=2,rotation=0,du=0,dv=0,shape='圆角');self.refresh()
        for k,fn in [('原图取景并复位',original),('导入细节图',partial(self.import_file,'detail')),('选用同组图片',self.related),('重新截图 F4',partial(self.snap,True)),('粘贴图片',lambda:self.take(QApplication.clipboard().image(),True)),('边框、旋转与指向',self.advanced)]:
            v.addWidget(btn(k,lambda f=fn:(dlg.accept(),QTimer.singleShot(0,f))))
        v.addWidget(QLabel('Alt + 滚轮调倍率，Alt + 拖动平移内容'));dlg.exec()
    def related(self):
        p=Path(self.d['panels'][self.part]['path'])
        files=[q for q in p.parent.glob('*') if q.suffix.lower() in ('.jpg','.png','.jpeg') and q!=p]
        if not files:return self.import_file('detail')
        name,ok=QInputDialog.getItem(self,'选择同组细节图','图片',[q.name for q in files],0,False)
        if ok:self.assign(str(p.parent/name),'detail')
    def photo(self):
        p=self.d['panels'][self.part]
        if not p['path']:return self.warn('请先导入底图')
        dlg=Photo(self,p)
        if dlg.exec():self.checkpoint();p['fx']=dlg.fx;self.refresh()
    def vertical(self):
        p=self.d['panels'][self.part];self.checkpoint();p['vertical']=not p.get('vertical',False);p['v']=1-p['v']
        if self.track:
            r=sections(self.d)[self.part]
            for t in self.d['items']:
                k='ay' if t['kind'] in ('编号','放大') else 'y'
                if not t['parent'] and r.top()<=t[k]<=r.bottom():
                    t[k]=2*r.center().y()-t[k]
                    if k=='y' and t['kind'] not in ('文字','字母'):t.update(angle=180-t['angle'],mirror=not t['mirror'])
        self.refresh()
    def flip(self):
        old=self.d['panels'][self.part].copy();super().flip()
        if self.track:anchor_update(self.d,self.part,old)
        self.refresh()
    def reset_bg(self):
        old=self.d['panels'][self.part].copy();super().reset_bg()
        if self.track:anchor_update(self.d,self.part,old)
        self.refresh()
    def compare_dialog(self):
        p=self.d['panels'][self.part]
        if not p['path'] or not p['ref']:return self.warn('先导入底图和参考图')
        a=pil(load(p['path']));a.thumbnail((1600,1200));b=pil(load(p['ref'])).resize(a.size)
        dlg=QDialog(self);dlg.setWindowTitle('参考比对');dlg.resize(1050,710)
        lay=QVBoxLayout(dlg);mode=QComboBox();mode.addItems(['左右','上下','差异','叠加']);zoom=QSlider(Qt.Horizontal);zoom.setRange(10,200);zoom.setValue(30)
        sc=QScrollArea();label=QLabel();sc.setWidget(label);lay.addLayout(gridrow(mode,zoom));lay.addWidget(sc)
        def redraw(*_):
            k=mode.currentIndex();x,y=a.size
            if k<2:
                im=Image.new('RGB',(x*(2-k),y*(1+k)));im.paste(a);im.paste(b,((1-k)*x,k*y))
            else:im=ImageChops.difference(a,b) if k==2 else Image.blend(a,b,self.opacity)
            label.setPixmap(QPixmap.fromImage(ImageQt(im)).scaledToWidth(int(im.width*zoom.value()/100),Qt.SmoothTransformation));label.adjustSize()
        mode.currentIndexChanged.connect(redraw);zoom.valueChanged.connect(redraw);redraw();dlg.exec()
    def preview(self):
        dlg=QDialog(self);dlg.setWindowTitle('成品预览 · 不含参考图及辅助线')
        rect0=bounds(self.d);size=rect0.size().scaled(950,650,Qt.KeepAspectRatio).toSize()
        pix=QPixmap(size);g=QPainter(pix);g.scale(size.width()/rect0.width(),size.height()/rect0.height())
        try:draw_page(g,self.d)
        finally:g.end()
        lab=QLabel();lab.setPixmap(pix);QVBoxLayout(dlg).addWidget(lab);dlg.exec()
    def package(self):
        folder=QFileDialog.getExistingDirectory(self,'选择完整工程的存放位置',str(ROOT))
        if folder:
            path=Path(folder)/(self.safe_title()+'_工程_'+uuid.uuid4().hex[:5]);bundle(self.d,path);self.warn('已打包至 '+str(path))
    def brand(self):
        i=self.d['frame'];s=rule(self.d)
        keys=dict(width='宽 mm',height='高 mm',dpi='推荐 DPI',font='字体',number='编号字号 pt',title='图号字号 pt',diameter='编号直径 mm',line='引线 pt',halo='白衬 pt',margin='安全边距 mm',corner='圆角 mm',arrow='箭头色',prefix='图号前缀',show='显示图号')
        fields={name:([str(s[k]),'300','500','600'] if k=='dpi' else (s[k],20,250) if k in ('width','height') else (s[k],.1,50) if type(s[k]) in (float,int) else s[k]) for k,name in keys.items()}
        v=askform(self,'品牌规范 · '+s['name'],fields)
        if v:
            data=s|{k:v[name] for k,name in keys.items()};data['dpi']=int(data['dpi'])
            dest=ROOT/'品牌规范'/f'{FRAMES[i][-1]}.json';dest.parent.mkdir(exist_ok=True);write_json(dest,data);self.specs[i]=data
            self.checkpoint();self.d.update(spec=data,dpi=data['dpi'],showTitle=data['show']);self.fit()
    def settings(self):
        fields={'全局快捷键':False,'截图标注':True,'导出返回':False,'监听目录':'','输出目录':'','分类':True,'自动命名':False,'前缀':'','序号':0,'位数':0,'步长':0,'跳过重名':True,'ICC':''}
        for k in fields:fields[k]=self.cfg[k]
        for k,lim in [('位数',10),('序号',99999999),('步长',10000)]:fields[k]=(self.cfg[k],1,lim)
        names={'png':'PNG','svg':'SVG','pdf':'PDF','jpg':'JPG','tif':'CMYK TIFF','json':'工程 JSON','thumb':'缩略图','original':'原图归档','csv':'检查报告'}
        fields.update({name:self.cfg[k] for k,name in names.items()})
        v=askform(self,'工作台设置 · 全局键会占用 F1 至 F4',fields)
        if not v:return
        for k,name in names.items():v[k]=v.pop(name)
        for k in ['位数','序号','步长']:v[k]=int(v[k])
        if not any(v[k] for k in names):return self.warn('请至少选择一种输出格式')
        if v['监听目录'] and Path(v['监听目录']).resolve()==Path(v['输出目录'] or ROOT/'成品').resolve():return self.warn('监听目录与输出目录请分开')
        self.cfg.update(v);self.persist();self.hotkeys.switch(v['全局快捷键']);self.init_watch();self.refresh()

    def nextname(self):
        return self.cfg['前缀']+str(self.cfg['序号']).zfill(self.cfg['位数']) if self.cfg['自动命名'] else '沿用文件名'
    def autosave(self):
        if self.dirty:super().autosave()
        elif self.auto.exists():self.auto.unlink()
    def direct(self,on):
        self.direct_mode=on
        if on:self.showFullScreen()
        else:self.background=None;self.showMaximized()
        self.fit()
    def mini(self):
        self.refresh();self.hide();self.desk.show();self.desk.raise_();self.desk.activateWindow()
    def restore(self):
        self.desk.hide();self.show();self.raise_();self.activateWindow()
    def to_tray(self):
        if self.tray.isVisible():self.hide()
        else:self.showMinimized()
    def repeat(self):self.snap(False,True)
    def snap(self,detail=False,repeat=False):
        if self.capturing:return
        if detail and (not self.selected() or self.selected()['kind']!='放大' or self.selected()['locked']):return self.warn('请先选中未锁定的放大框')
        self.capturing=True;self.desk.hide();self.hide()
        def go():
            try:self.capture=Region(self,detail,repeat)
            except Exception:self.background=None;self.capturing=False;self.restore();raise
        QTimer.singleShot(300,go)
    def import_file(self,kind='base'):
        self.restore();super().import_file(kind)
    def assign(self,f,kind='base'):
        if kind=='base':self.background=None
        super().assign(f,kind)
        if kind=='detail' and self.selected() and self.selected().get('shape')=='空框':self.selected()['shape']='圆角'
        if kind=='base' and self.cfg['自动命名'] and self.part==0:self.d['title']=self.nextname()
        self.refresh()
    def scan_watch(self):
        folder=Path(self.cfg['监听目录'])
        if not self.cfg['监听目录'] or not folder.is_dir():return {}
        return {str(f):(f.stat().st_size,f.stat().st_mtime_ns) for f in folder.iterdir() if f.suffix.lower() in ['.png','.jpg','.jpeg','.bmp']}
    def init_watch(self):
        self.fileCheck.stop();self.watched=self.scan_watch();self.inbox={}
        if self.cfg['监听目录']:self.fileCheck.start(1700)
    def receive(self):
        if self.running or self.capturing or QApplication.activeModalWidget():return
        files=self.scan_watch()
        for path,stamp in files.items():
            if stamp==self.watched.get(path):continue
            if stamp!=self.inbox.get(path):self.inbox[path]=stamp;continue
            self.watched[path]=stamp;self.restore()
            opts=['新建底图','替换当前底图','跳过']
            if self.selected() and self.selected()['kind']=='放大':opts.insert(0,'填充放大框')
            v,ok=QInputDialog.getItem(self,'检测到导出图片',Path(path).name,opts,0,False)
            if not ok or v=='跳过':return
            if v=='新建底图':
                if not self.confirm():return
                self.replace(fresh(self.d['frame']))
            self.assign(path,'detail' if v=='填充放大框' else 'base');break
    def check(self):
        issues=inspect_doc(self.d)
        if not issues:return self.warn('检查通过，未发现明显问题')
        dlg=QDialog(self);dlg.setWindowTitle('出图检查 · 双击定位');dlg.resize(490,410)
        v=QVBoxLayout(dlg);box=QListWidget();v.addWidget(box)
        for msg,_ in issues:box.addItem(msg)
        def locate(*_):
            uid=issues[box.currentRow()][1];self.set_multi({uid});self.fit();dlg.accept()
        box.itemDoubleClicked.connect(locate);v.addWidget(btn('定位对象',locate));dlg.exec()
    def open_out(self):
        folder=Path(self.cfg['输出目录'] or ROOT/'成品');folder.mkdir(exist_ok=True,parents=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
    def output(self):self.launch([copy.deepcopy(self.d)],False)
    def batch(self):
        files=QFileDialog.getOpenFileNames(self,'选择多个工程',str(ROOT),'工程 (*.json)')[0]
        if not files:return
        opts=askform(self,'批量处理 · 原工程保持不变',{'DPI':['保持','300','500','600'],'按设置连续编号':self.cfg['自动命名'],'只检查':False})
        if not opts:return
        docs=[]
        for f in files:
            doc=read_batch(Path(f))
            if opts['DPI']!='保持':doc['dpi']=int(opts['DPI'])
            docs.append(doc)
        self.launch(docs,True,opts)
    def launch(self,docs,batch,opts=None):
        if self.running:return self.warn('已有任务正在执行')
        cfg=self.cfg.copy();auto=batch and opts['按设置连续编号'] or not batch and cfg['自动命名']
        if batch and opts['只检查']:
            for k in ['png','svg','pdf','jpg','tif','json','thumb','original']:cfg[k]=False
            cfg['csv']=True
        folder=cfg['输出目录'] or QFileDialog.getExistingDirectory(self,'选择输出目录',str(ROOT))
        if not folder:return
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);plans=[];taken=set();notes=[];existing=[];n=cfg['序号']
        for d in docs:
            if not d['panels'][0]['path'] and not (batch and opts['只检查']):return self.warn('请先填充底图')
            for _ in range(10000):
                if auto:d['title']=cfg['前缀']+str(n).zfill(cfg['位数'])
                name=sanitize(d['title']);paths=targets(folder,name,cfg)
                conflict=any(f.exists() for f in paths.values())
                if auto:n+=cfg['步长']
                if conflict and auto and cfg['跳过重名']:continue
                if name.casefold() in taken:return self.warn('批次内图号重复，请开启连续编号')
                if conflict:existing.append(name)
                break
            else:return self.warn('没有找到可用流水号')
            taken.add(name.casefold());issues=inspect_doc(d);notes.extend(name+'  '+msg for msg,_ in issues)
            plans.append((d,paths,issues))
        if existing and not self.ask('这些图号已有文件，是否覆盖？\n'+'\n'.join(existing[:12])):return
        if notes and not self.ask(f'有 {len(notes)} 项提示，继续输出？\n'+'\n'.join(notes[:10])):return
        self.start_job(plans,cfg,n if auto else None,batch)
    def start_job(self,plans,cfg,n,batch):
        self.running=True;job=self.job=Job(plans,cfg);dlg=QDialog(self);dlg.setWindowTitle('生产队列');dlg.setMinimumWidth(404)
        lay=QVBoxLayout(dlg);lab=QLabel('正在准备');lay.addWidget(lab);bar=QProgressBar();bar.setMaximum(len(plans));lay.addWidget(bar)
        pause=QPushButton('暂停队列');pause.setCheckable(True)
        pause.toggled.connect(lambda on:(job.gate.clear() if on else job.gate.set(),pause.setText('继续' if on else '暂停队列')))
        def stop():job.requestInterruption();job.gate.set();lab.setText('完成当前文件后停止')
        lay.addLayout(gridrow(pause,btn('停止',stop)));dlg.rejected.connect(stop)
        job.update.connect(lambda i,title:(bar.setValue(i),lab.setText(f'{i+1} / {len(plans)}    '+title)))
        self.progress=dlg;dlg.setWindowModality(Qt.ApplicationModal);dlg.show()
        def end():
            dlg.accept();self.running=False
            if n is not None and job.good:
                self.cfg['序号']=n;self.persist()
                if not batch and self.d['title']!=job.good[0]:self.checkpoint();self.d['title']=job.good[0]
                self.refresh()
            if job.failed:
                if self.ask('输出失败，是否重试失败项？\n'+'\n'.join(msg for _,msg in job.failed[:5])):
                    self.start_job([plans[i] for i,_ in job.failed],cfg,n,batch)
                return
            if not batch and job.good and cfg['导出返回'] and cfg['json']:
                self.replace(fresh(self.d['frame']));self.direct(False);self.mini();return
            where=next(iter(plans[0][1].values())).parent
            self.warn(f'已完成 {len(job.good)} / {len(plans)} 组\n'+str(where.parent if cfg['分类'] else where))
        job.finished.connect(end);job.start()

    def queue(self,f=None):
        folder=f or QFileDialog.getExistingDirectory(self,'选择数模草图文件夹',str(self.folder))
        if not folder:return
        self.folder=Path(folder);self.files.clear();self.seq=[];groups={}
        for p in sorted(self.folder.rglob('*')):
            if p.suffix.lower() not in ('.jpg','.jpeg','.png','.webp') or any(x in p.parts for x in ['成品','标注输出','恢复','素材']):continue
            groups.setdefault((p.parent,title_for(p)),[]).append(p)
        for (parent,title),files in groups.items():
            if '放大镜' in title and any(other==parent and '放大镜' not in n for other,n in groups):continue
            source=next((t for t in files if t.stem==title),files[0])
            self.seq.append(source)
            detailed=list(parent.glob('*放大镜*'))
            flag='✓ ' if (ROOT/'工程'/(title+'.json')).is_file() or (parent/'标注输出'/(title+'.json')).is_file() else ''
            entry=QListWidgetItem(flag+title+('   · 有参考' if len(files)>1 else '')+('   +'+str(len(detailed)) if detailed else ''))
            entry.setToolTip('\n'.join(str(q) for q in files+detailed));self.files.addItem(entry)
        if self.seq:self.files.setCurrentRow(0);self.next_image()
    def next_image(self,*_):
        i=self.files.currentRow()
        if not 0<=i<len(self.seq):return
        f=self.seq[i];title=title_for(f)
        for p in [ROOT/'工程'/(title+'.json'),f.parent/'标注输出'/(title+'.json')]:
            if p.is_file() and self.ask('找到同图号工程，继续编辑？'):self.read(p);return
        super().next_image()
    def dragEnterEvent(self,e):
        if e.mimeData().hasFormat('application/x-upmaterial'):e.acceptProposedAction()
        else:super().dragEnterEvent(e)
    def dropEvent(self,e):
        if e.mimeData().hasFormat('application/x-upmaterial'):
            p=self.c.mapFrom(self,e.position().toPoint());self.c.metrics();p=(QPointF(p)-self.c.base)/self.c.k
            if not bounds(self.d).contains(p):return
            v=json.loads(bytes(e.mimeData().data('application/x-upmaterial')).decode())
            self.tool(v['kind']);self.pending_style=v
            if 'svg' in v:self.svg=v['svg']
            self.insert(p,None);e.acceptProposedAction()
        else:super().dropEvent(e)
    def move_library(self):
        self.lib=Library(self);self.lib.setWindowModality(Qt.NonModal);self.lib.show()
    def auto_register(self):
        from PIL import ImageStat
        p=self.d['panels'][self.part]
        if not p['ref'] or not p['path']:return self.warn('请先关联参考图')
        a=pil(load(p['path'])).convert('L');a.thumbnail((320,240))
        b=pil(load(p['ref'])).convert('L').resize(a.size)
        x,y=a.size;box=(x//6,y//6,x-x//6,y-y//6);target=a.crop(box)
        def score(i,j):
            r=b.crop((box[0]+i,box[1]+j,box[2]+i,box[3]+j))
            return ImageStat.Stat(ImageChops.difference(target,r)).mean[0]
        base=score(0,0);s0,dx,dy=base,0,0
        for step,n in [(4,7),(1,4)]:
            s0,dx,dy=min((score(dx+i*step,dy+j*step),dx+i*step,dy+j*step) for i in range(-n,n+1) for j in range(-n,n+1))
        if base<1 or s0>=base*.97:return self.warn('未发现可靠的平移差异，保持原位')
        self.checkpoint();p.update(alignX=dx/x,alignY=dy/y);self.compare.setChecked(True);self.c.overlay=True;self.refresh()

