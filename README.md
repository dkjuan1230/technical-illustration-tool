# Technical illustration editor

Windows desktop application in Python and PySide6 for annotating service diagrams and exporting print-ready documents.

自動車の整備図に番号や矢印、拡大図を追加し、印刷用データを出力する Windows 向け編集ツールです。付属のサンプル図面で操作を確認できます。

## Architecture · 処理の流れ

```mermaid
flowchart LR
  A[Studio] --> B[Canvas and graphics]
  B --> C[Document model]
  C --> D[Project JSON]
  C --> E[Output checks]
  E --> F[Rendering]
  F --> G[PNG / SVG / PDF]
```

### 図面を編集して出力するまで

[サンプル](示例/sample.json) を開き、矢印の位置を変えて保存します。再度開いて位置を確認し、PNG と PDF に出力して比較できます。[verify.py](verify.py) では、編集履歴やファイルの再読み込み、用紙サイズごとの出力処理を確認できます。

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
