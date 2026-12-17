from base import *
if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet(STYLE)
    from studio import Pro
    if '--check' not in sys.argv:sys.excepthook=errors
    translator=QTranslator()
    if translator.load('qtbase_zh_CN',QLibraryInfo.path(QLibraryInfo.TranslationsPath)):app.installTranslator(translator)
    window=Pro()
    if '--check' in sys.argv:
        from production import produce,targets,inspect_doc,read_batch
        from studio import DEFAULT
        from tempfile import TemporaryDirectory
        temp=TemporaryDirectory();out=Path(temp.name)
        d=fresh();im=QImage(1280,1083,QImage.Format_RGB32);im.fill(Qt.white);im.save(str(out/'base.png'))
        d['panels'][0]=panel(out/'base.png');d['title']='TEST';d['items']=[item('箭头',180,230)|dict(id='a')]
        cfg=DEFAULT|dict(tif=Path(DEFAULT['ICC']).is_file(),jpg=True)
        produce(d,targets(out,'result',cfg),cfg,inspect_doc(d));temp.cleanup()
    if len(sys.argv)>1 and sys.argv[1]=='--check':
        window.grab().save(str(Path.cwd()/'check.png'))
    else:
        window.showMaximized()
        if window.auto.parent.exists():
            for f in sorted(window.auto.parent.glob('记录-*.json'),key=lambda t:t.stat().st_mtime,reverse=True):
                if window.ask('发现恢复记录，是否打开副本？'):window.read(f);window.file=None;window.clean=None;window.refresh()
                break
        sys.exit(app.exec())

