# Technical illustration editor

[English](#english) · [日本語](#日本語) · [中文说明 · 维修技术插图编辑器](#中文说明)

## English

Windows desktop application in Python and PySide6 for annotating service diagrams and exporting print-ready documents.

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

---

## 日本語

自動車の整備図に番号や矢印、拡大図を追加し、印刷用データを出力する Windows 向け編集ツールです。付属のサンプル図面で操作を確認できます。

### 図面を編集して出力するまで

[サンプル](示例/sample.json) を開き、矢印の位置を変えて保存します。再度開いて位置を確認し、PNG と PDF に出力して比較できます。[verify.py](verify.py) では、編集履歴やファイルの再読み込み、用紙サイズごとの出力処理を確認できます。

### Windows での起動

Python 3.12 の仮想環境を有効にし、プロジェクトのルートで `python -m pip install -r requirements.txt`、続いて `python main.py` を実行します。

[キャンバスの操作](canvas.py)と[出力処理](render.py)を分けて実装しています。PNG、SVG、PDF に対応し、`python verify.py` で8種類の図枠サイズと各出力形式を検証できます。公開版にはサンプル用に作成した図面を収録しています。

---

## 中文说明

这是一个使用 Python 和 PySide6 开发的 Windows 中文桌面工具。制作维修手册时，可以在零件图上添加编号、箭头和局部放大图，再导出 PNG、SVG 或 PDF。

### 用示例图走一遍流程

1. 在仓库根目录启用 Python 3.12 虚拟环境，运行 `python -m pip install -r requirements.txt`，再运行 `python main.py`。
2. 打开[示例工程](示例/sample.json)，在示例图上加一个编号和指向箭头，尝试撤销、保存和重新打开。
3. 导出 PDF 检查打印版面。快捷键、绘图工具和输出设置见[中文使用说明](使用说明.md)。

运行 `python verify.py` 可检查绘图、操作历史、重新加载、八种图框尺寸和三种导出格式。想了解实现，可从[画布交互](canvas.py)和[导出逻辑](render.py)开始。公开版使用合成示例图，不含生产图稿和私人预设。
