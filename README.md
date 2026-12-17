# Technical illustration editor

Windows desktop application in Python and PySide6 for annotating service diagrams and exporting print-ready documents.

## Run on Windows

From the repository root using Python 3.12 and a virtual environment:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Open [示例/sample.json](示例/sample.json) in the editor. The two local images are synthetic. See the [Chinese user guide](使用说明.md) for shortcuts, drawing tools and output settings. The interface is in Chinese.

## Source map

[Studio](studio.py) coordinates the workspace. [Canvas](canvas.py) and [graphics](graphics.py) handle editing. [Model](model.py) handles geometry and built-in frame specifications. [Render](render.py) and [production](production.py) handle export and batch processing.

Run `python verify.py` for the sample workflow. The smoke test covers drawing, history, project reload, eight frame sizes and PNG, SVG and PDF output. Use build.bat to package a local Windows executable. Production artwork, private presets, personal settings and recovery files are excluded.

## 日本語

整備用の図面に番号、矢印、拡大図などを追加する Windows ツールです。架空の図面で編集から出力まで試せます。
