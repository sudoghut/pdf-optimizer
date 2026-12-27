# 案例：已是 1-bit CCITT G4 的扫描书，改码 JBIG2 通用模式（23.94 MB → 18.10 MB）

> 源文件是一本 412 页的中文扫描书（超星 PDG 解码后自行合成），无 OCR 文字层。
> 按仓库约定，标识信息一律隐去，只保留测量数据和方法。

| | 文件 | 大小 |
|---|---|---|
| 原始（CCITT G4 + 原样 JPEG） | `original.pdf` | 25,104,968 B (23.94 MB) |
| **JBIG2 通用模式 ← 交付版** | `optimized.pdf` | **18,975,619 B (18.10 MB)，−24.4%** |

页面统一 476.5×729.6 pt。406 页 1-bit：333 页 1986×3040、73 页 1120×1568（源头就是两种分辨率）；
6 页是源头自带的 JPEG（封面、书名页、作者简介、目录第一页等）。

## 一、字节归属核算

原始：

```
SIZE  : 25,104,968 bytes (23.94 MB)
PAGES : 412   INDIRECT OBJECTS: 1,277
image-data                                  412     24,851,186   98.99%
stream-other                                412         22,055    0.09%
everything else (xref,dict syntax)                     231,727    0.92%
  image-data                           /CCITTFaxDecode       406 objs     21,986,363
  image-data                           /DCTDecode              6 objs      2,864,823
  stream-other                         /FlateDecode          412 objs         22,055
```

`24,851,186 + 22,055 + 231,727 = 25,104,968`。

优化后：

```
SIZE  : 18,975,619 bytes (18.10 MB)
PAGES : 412   INDIRECT OBJECTS: 1,283
image-data                                  412     18,840,628   99.29%
stream-other                                412         22,055    0.12%
OBJECT-STREAMS (compressed dicts)             5          7,615    0.04%
xref-stream                                   1          1,649    0.01%
everything else (xref,dict syntax)                     103,672    0.55%
  image-data                           /JBIG2Decode          406 objs     15,975,805
  image-data                           /DCTDecode              6 objs      2,864,823
```

差值闭合：

| 项 | 原始 | 优化后 | 差 |
|---|---:|---:|---:|
| 1-bit 图像（G4 → JBIG2） | 21,986,363 | 15,975,805 | −6,010,558 |
| JPEG 图像（未动） | 2,864,823 | 2,864,823 | 0 |
| 页面内容流 | 22,055 | 22,055 | 0 |
| 字典 / xref（改用对象流 + xref 流） | 231,727 | 7,615 + 1,649 + 103,672 = 112,936 | −118,791 |
| **合计** | 25,104,968 | 18,975,619 | **−6,129,349** |

`6,010,558 + 118,791 = 6,129,349 = 25,104,968 − 18,975,619`。

## 二、冗余判定

这本书**没有**前两个案例那种「1-bit 被塞进灰度/RGB JPEG」的冗余：1-bit 内容本来就存成 1-bit G4。
剩下的只有编码器效率差：G4 是二维游程编码，JBIG2 通用区域是上下文自适应算术编码，对同一张位图
构造上无损。6 页 JPEG 是源头原件（灰度/彩色、带真实灰阶），转码只会有损 → **不动**。

## 三、做法

新增 `tools/pdf_g4_to_jbig2.py`：只挑 `/CCITTFaxDecode` 的图像 XObject，`PdfImage.as_pil_image()` 解成 1-bit，
`jbig2 -p`（通用模式，**不加 `-s`**）重编码，`set_jbig2()` 原地替换载荷。几何、对象引用、书签不动。

```
images 406  ccitt 21986363 B  ->  jbig2 15975805 B  (ratio 0.727)
file 25104968 B -> 18975619 B
```

JBIG2 比 G4 小 27.3%，与仓库前一案例的「约 26%」一致。8 线程，412 页约 8 秒（Apple M4，jbig2enc 0.32 / Homebrew）。

## 四、验证

`tools/pdf_verify.py original.pdf optimized.pdf`：

```
pages: 412 vs 412
geometry mismatches: 0
text: 0 chars (ref) vs 0 chars (cand); pages differing: 0

rendered comparison @ 100 dpi
  page   ref_mean  cand_mean       MAE   %pix>32  verdict
     1     197.32     197.32     0.000     0.00%  ok
    14     239.84     239.84     0.000     0.00%  ok
    15     237.37     237.37     0.000     0.00%  ok
    16     236.82     236.82     0.000     0.00%  ok
   100     236.73     236.73     0.000     0.00%  ok
   300     239.25     239.25     0.000     0.00%  ok

PASS
```

pdf_verify 只抽 6 页、100 dpi。为满足硬性规则 1、3，另做**全部页面、原生分辨率**的解码像素比对
（PyMuPDF `Pixmap(doc, xref)` 解出每页图像 XObject，比 SHA256）+ 书签比对 + 300 dpi 墨量（防反色）：

```
pixel-identical images 412 / 412 mismatch []
toc equal True 37
original.pdf 1986 3041 430043
optimized.pdf 1986 3041 430043
```

412/412 页图像像素逐字节相同（6 页 JPEG 流本身未动，406 页 JBIG2 解码 ≡ G4 解码）；书签 37 条、目的页完全一致；
墨量相同，无反色。**无损有证据。**

## 五、结论与可迁移经验

1. **已经是 1-bit G4 的 PDF，唯一安全的压缩就是换 JBIG2 通用模式**，约 −27% 图像字节，像素级无损。
   `pdf_optimize.py --jbig2` 只作用于它自己重写的页（灰度/RGB → 1-bit），对已有 G4 不起作用，
   所以加了独立的 `pdf_g4_to_jbig2.py`。
2. **自己合成 PDF 时就直接出 JBIG2**，省掉 G4 这一步；还没装 jbig2enc 时 G4 是好的兜底（比把 1-bit 存成 JPEG 小得多）。
3. 顺带用对象流 + xref 流保存，字典开销 231 KB → 113 KB；这部分与图像无关，要单独记账，否则核算不闭合。
4. 原生分辨率全量像素比对很便宜（412 页几秒），不必只依赖 pdf_verify 的抽样页。

## 六、检索来源

- OCRmyPDF 文档「Installing the JBIG2 encoder」：推荐 JBIG2 无损作为 CCITT G4 的替代，并说明有损/符号模式的字形替换风险
  —— <https://ocrmypdf.readthedocs.io/en/latest/jbig2.html>
- jbig2enc 文档：`-s` 为文本区域（符号）模式，不加则用通用编码器 —— <https://github.com/agl/jbig2enc/blob/ea6a40a2cbf05efb00f3418f2d0ad71232565beb/doc/jbig2enc.html>
- Wikipedia「JBIG2」：无损模式通常比 G4 小数倍（标准组织口径，内容相关），以及施乐字形替换事故 —— <https://en.wikipedia.org/wiki/JBIG2>
- Tompkins & Kossentini, lossless JBIG2 编码策略研究 —— <https://cs.uwaterloo.ca/~dtompkin/papers/dcc99-losslessjbig2.pdf>
- LEADTOOLS JBIG/JBIG2 说明：通用区域为无损 —— <https://www.leadtools.com/help/leadtools/v16/mapping/Features/JBIG.htm>

注：检索到的「JBIG2 比 G4 小 2–5 倍」是标准组织与厂商口径（多含符号模式）；本案例只用通用模式，实测 −27.3%。
