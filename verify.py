"""Smoke-test the editor with the adjacent sample library. Run in a development checkout."""
from main import *
from studio import Pro
from PySide6.QtTest import QTest
from tempfile import TemporaryDirectory
from xml.etree import ElementTree


def verify(data):
    import base as main
    main.DATA=data
    app=QApplication([]);app.setStyle('Fusion');app.setStyleSheet(STYLE)
    for font in ['msyh.ttc','arial.ttf']:
        QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
    with TemporaryDirectory() as temp:
        folder=Path(temp);main.ROOT=folder
        sys.argv.append('--check');w=Pro();w.show();app.processEvents()
        for f in data.rglob('*.json'):
            if f.stem not in ('sample','sample-alt'):continue
            w.dirty=False;w.read(f);assert w.d['items']
            assert Path(w.d['panels'][0]['path']).exists()
        w.replace(fresh());w.assign(str(next(data.rglob('sample.jpg'))))
        w.c.metrics()
        def click(x,y):
            QTest.mouseClick(w.c,Qt.LeftButton,Qt.NoModifier,(w.c.base+QPointF(x,y)*w.c.k).toPoint())
        for k in ('编号','放大','尺寸'):
            w.buttons[k].click();click(310,295);click(170,103)
            assert w.selected()['kind']==k
        w.idx=1;w.assign(str(next(data.rglob('detail.jpg'))),'detail')
        for i,k in enumerate(('箭头','运动','双向','弯箭头','矩形','字母','数量','高亮','文字')):
            w.buttons[k].click();click(110+i%3*130,149+120*(i//3));assert w.selected()['kind']==k
        w.action('copy');w.back();assert len(w.d['items'])==12
        w.back(True);assert len(w.d['items'])==13
        w.action('删除');w.file=folder/'project.json';w.save();saved=w.d;w.read(w.file)
        assert w.d==saved
        for i in range(8):
            w.frame_change(i);w.d['panels'][1]=w.d['panels'][0].copy()
            dest=folder/f'{i}.png';export(w.d,dest)
            assert QImageReader(str(dest)).size()==pixels(w.d)
        w.frame_change(0)
        export(w.d,folder/'sample.svg')
        root=ElementTree.parse(folder/'sample.svg').getroot()
        assert root.get('width')=='65mm' and len(root.findall('.//{*}image'))==2
        export(w.d,folder/'sample.pdf')
        assert (folder/'sample.pdf').read_bytes().startswith(b'%PDF')
        print('PASS: sample project, canvas tools, undo/redo, save/reload, eight frames, PNG, SVG, PDF')
if __name__=='__main__':verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'示例')
