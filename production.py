from render import *
import csv, shutil, tempfile, threading
from PySide6.QtWidgets import *
def sanitize(s):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',s).strip('. ') or '未命名'
def inspect_doc(d):
    page=bounds(d);m=rule(d)['margin']*10;safe=page.adjusted(m,m,-m,-m)
    issues=[];nums=[];boxes=[];lines=[]
    def issue(msg,t=None):issues.append((msg,t.get('id') if t else ''))
    if not d['title'].strip():issue('图号为空')
    elif sanitize(d['title'])!=d['title']:issue('图号包含无效文件名字符')
    spec=rule(d)
    if spec['prefix'] and not d['title'].startswith(spec['prefix']):issue('图号与品牌前缀不符')
    if d['dpi']<spec['dpi']:issue('低于模板推荐 DPI')
    if spec['font'] not in QFontDatabase.families():issue('缺少模板字体 '+spec['font'])
    if min(spec['line'],spec['halo'])<=0:issue('引线宽度无效')
    for i,r in enumerate(sections(d)):
        p=d['panels'][i];f=p['path'];label=f'底图 {i+1} '
        if not Path(f).is_file():issue(label+'未填充或文件丢失');continue
        if '副本' in f:issue(label+'疑似批注草图')
        reader=QImageReader(f);size=reader.size()
        if not size.isValid():issue(label+'图片无法解码');continue
        reader.setScaledSize(size.scaled(650,500,Qt.KeepAspectRatio))
        check=reader.read()
        if not check.isNull():
            colors=pil(check).quantize(colors=128)
            palette=colors.getpalette()
            red=sum(n for n,c in colors.getcolors() if palette[c*3]>170 and max(palette[c*3+1:c*3+3])<90)
            if red>=max(10,check.width()*check.height()*.00015):issue(label+'含鲜红色区域，请确认不是草稿批注')
        s=source_rect(size,r,p)
        if s.width()+1<d['dpi']*r.width()/254:issue(label+f'有效精度仅 {s.width()*254/r.width():.0f} DPI')
        if not QRectF(0,0,size.width(),size.height()).adjusted(-1,-1,1,1).contains(s):issue(label+'裁剪区域存在留白')
        if p['ref'] and not Path(p['ref']).exists():issue(label+'参考图离线')
    for t in d['items']:
        if not t['visible'] or any(not p['visible'] and p['id']==t['parent'] for p in d['items']):continue
        r=visual(t);k=t['kind'];a=QPointF(t['ax'],t['ay'])
        if not page.contains(r):issue(k+'超出图框',t)
        elif not safe.contains(r):issue(k+'接近图框边缘',t)
        if k in ('编号','放大') and not page.contains(a):issue(k+'指向点越界',t)
        if k=='放大':
            if t.get('shape')=='空框' or (t['src']['path'] and not Path(t['src']['path']).is_file()):issue('放大图为空或离线',t)
        if k=='编号':
            if t['label'] in nums:issue('重复编号 '+t['label']+'，请核对',t)
            if not t['label']:issue('缺少编号',t)
            nums.append(t['label']);line=QLineF(a,r.center())
            if any(line.intersects(l)[0]==QLineF.BoundedIntersection for l in lines):issue('引线交叉',t)
            lines.append(line)
        if k in ('编号','箭头','字母','数量','双向','运动'):
            if any(r.intersects(b) for b in boxes):issue(k+'与其他标注外框重叠',t)
            boxes.append(r)
    seq=sorted(set(int(x) for x in nums if x.isdecimal()))
    if seq and seq[-1]-seq[0]+1!=len(seq):issue('编号不连续')
    return issues

def bundle(d,target):
    doc=copy.deepcopy(d);folder=target/'素材';folder.mkdir(parents=True,exist_ok=True)
    used={}
    for p in sources(doc):
        for k in ['path','ref']:
            src=p[k]
            if src:
                if src not in used:
                    dst=folder/(str(len(used)+1)+'_'+Path(src).name);shutil.copy2(src,dst);used[src]=str(dst.relative_to(target))
                p[k]=used[src]
    write_json(target/'工程.json',doc)
def read_batch(path):
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    if d.get('version')!=2 or 'items' not in d:raise ValueError('请先将旧工程另存为新版 JSON')
    for p in sources(d):
        for key in ['path','ref']:
            if p[key]:p[key]=str((path.parent/p[key]).resolve())
    return d
def targets(folder,name,cfg):
    paths={}
    for i,ext in enumerate(['png','svg','pdf','jpg','tif','json','thumb','original','csv']):
        if cfg.get(ext,ext in ['png','svg','pdf','json','csv']):
            sub=['03_PNG','04_SVG','05_PDF','06_JPG','07_CMYK','02_工程','08_缩略图','01_原图','09_检查报告'][i]
            base=folder/sub if cfg.get('分类',True) else folder
            paths[ext]=base/(name+dict(original='_原图',thumb='_预览.jpg').get(ext,'.'+ext))
    return paths
def produce(doc,paths,options,issues):
    if not paths:raise ValueError('未选择输出格式')
    sources_in_use={Path(p[k]).resolve() for p in sources(doc) for k in ['path','ref'] if p[k]}
    if any(f.resolve() in sources_in_use for f in paths.values()):raise ValueError('输出路径与底图或参考图相同，请改用独立输出目录')
    with tempfile.TemporaryDirectory(dir=next(iter(paths.values())).parent.parent if options.get('分类',True) else next(iter(paths.values())).parent) as tmp:
        temp=Path(tmp)
        raster_file=temp/'image.png'
        if any(k in paths for k in ('png','jpg','tif','thumb')):export(doc,raster_file)
        for fmt,out in paths.items():
            path=temp/out.name
            if fmt=='png':shutil.copyfile(raster_file,path)
            elif fmt in ['svg','pdf']:export(doc,path)
            elif fmt in ('jpg','thumb','tif'):
                img=Image.open(raster_file).convert('RGB')
                if fmt=='thumb':img.thumbnail((480,480))
                if fmt=='tif':
                    icc=Path(options['ICC']);profile=ImageCms.getOpenProfile(str(icc))
                    im=ImageCms.profileToProfile(img,ImageCms.createProfile('sRGB'),profile,outputMode='CMYK')
                    im.save(path,icc_profile=icc.read_bytes(),dpi=(doc['dpi'],)*2,compression='tiff_lzw')
                else:img.save(path,quality=96,dpi=(doc['dpi'],)*2)
            elif fmt=='original':
                path.mkdir()
                for j,p in enumerate(sources(doc)):
                    if p['path']:shutil.copy2(p['path'],path/(str(j)+'_'+Path(p['path']).name))
            elif fmt=='json':write_json(path,doc)
            elif fmt=='csv':
                with path.open('w',encoding='utf-8-sig',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(['图号','规格','DPI','结果'])
                    for msg,_ in issues or [('通过','')]:writer.writerow(["'"+doc['title'],rule(doc)['name'],doc['dpi'],msg])
            if not path.exists() or not path.stat().st_size and fmt!='original':raise OSError('文件生成失败 '+out.name)
        old=temp/'old';old.mkdir();moved=[];done=[]
        try:
            for out in paths.values():
                out.parent.mkdir(parents=True,exist_ok=True)
                if out.exists():
                    if out.is_dir():raise FileExistsError('原图归档已存在，请使用新图号')
                    out.replace(old/out.name);moved.append(out)
                (temp/out.name).replace(out);done.append(out)
        except Exception:
            for out in done:
                if out.is_dir():out.rename(temp/out.name)
                else:out.unlink(missing_ok=True)
            for out in moved:(old/out.name).replace(out)
            raise
class Job(QThread):
    update=Signal(int,str)
    def __init__(self,plans,settings):
        super().__init__();self.plans=plans;self.settings=settings;self.failed=[];self.good=[]
        self.gate=threading.Event();self.gate.set()
    def run(self):
        import time
        for i,(doc,paths,warnings) in enumerate(self.plans):
            self.gate.wait()
            if self.isInterruptionRequested():break
            self.update.emit(i,doc['title'])
            try:
                produce(doc,paths,self.settings,warnings);self.good.append(doc['title'])
            except Exception as ex:self.failed.append((i,str(ex)))
        if len(self.plans)>1:
            try:
                first=next(iter(self.plans[0][1].values()))
                folder=first.parent.parent if self.settings.get('分类',True) else first.parent
                with (folder/('交付清单_'+time.strftime('%Y%m%d_%H%M%S')+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
                    wr=csv.writer(f);wr.writerow(['图号','图框','DPI','检查提示数','输出结果','文件'])
                    for j,(d,paths,issues) in enumerate(self.plans):
                        state='完成' if d['title'] in self.good else dict(self.failed).get(j,'未执行')
                        wr.writerow(["'"+d['title'],rule(d)['name'],d['dpi'],len(issues),state,' | '.join(str(p) for p in paths.values())])
            except Exception as ex:self.failed.append((0,'清单生成失败 '+str(ex)))

