# SheetRelink · 乱序图纸配对

拿到修订图后，先弄清楚旧版第 3 页在新版的哪一页，再交给你常用的比图工具。SheetRelink 在本机用旧版图纸训练一个小型视觉模型，逐页搜索新版文档，遇到相似度接近的重复图纸会留给你复核。

支持扫描件和矢量 PDF。安装依赖后可离线使用，无需显卡、模型密钥、图号或文字识别。程序不会修改原件。

[English](README.md) · [下载版本](https://github.com/aevumworks/sheetrelink/releases) · [验证记录](docs/validation.md)

## 用示例试一次

需要 Python 3.10 或更高版本。在解压后的源码目录执行以下命令。

```sh
python -m pip install .
python -m sheetrelink demo --out demo
```

打开 `demo/review.pdf`。旧图第 3 页移动到了新版第 1 页，还需要逆时针转 90 度。旧图第 5 页在新版有两个相似度都接近 0.97 的候选，程序保留两者，没有强行选一个。

![示例报告第一页，包含换序、旋转、删除、重复和空白图纸](docs/review.png)

## 真实修订图纸验证

目前源码已加入同一公开招标项目三套独立发布、各 111 页的图纸实验。
保持原有默认算法阈值，通过独立提取的候选图签编号核对，不捆绑公开图纸。

| 对照 | 自动配对 | 人工复核 / 未配对 | 可独立核对候选图号的一致数 |
| --- | ---: | ---: | ---: |
| 原版 → 第 2 号修订 | 91/111 | 15 / 5 | 81/81 对 |
| 第 2 号 → 第 4 号修订（冻结规则验证） | 97/111 | 14 / 0 | 86/86 对 |

两次自动配对中分别还有 10 对、11 对无法独立核对图号。原文件顺序本来一致，
因此另做受控实验：把后一版图纸的栅格顺序循环移动 17 位，97 条原有配对关系全部保持。
在双方候选图号均可核对的同一组 81 张上，视觉配对得到 77 张一致、4 张弃权，
按相同页码配对则 81 张图号均不一致。

这是同一发布方的后续版本验证和受控重排实验，不等于行业总体准确率。
源码提供图号复核、官方修订清单对账及交付完整性联合示例。
v0.1.1 发布包包含核心配对工具，后续辅助示例在源码中。
[真实独立修订实验](examples/README.md#field-data-replay-separately-issued-original-and-revised-drawing-sets) ·
[后续版本与重排对照](examples/README.md#holdout-a-later-111-page-published-drawing-set-and-a-controlled-reordering)。

## 换成自己的图纸

```sh
python -m sheetrelink match "旧版图纸.pdf" "新版图纸.pdf" --out results
```

输出位置请选择新目录或空目录。报告含有图纸缩略图，请按原件的保密要求保管。

| 文件 | 怎么用 |
| --- | --- |
| `review.pdf` | 先按旧图顺序查看缩略图及候选分数，末尾列出仍未配对的新版页面。 |
| `pairs.csv` | 筛选 `source=before` 和 `status=paired` 后，取 `page` 和 `partner` 两列用于后续比对。 |
| `pairs.json` | 查看每一页的前两名候选、正反向分差、判定原因、阈值和模型权重。 |

页码从 1 开始。`rotate_after_ccw` 表示新版页面需要逆时针旋转的角度。`best_candidate` 只是排名第一的候选，自动配对结果以 `partner` 为准。

## 读懂结果

- **Paired** 表示两页互相排第一，分数至少为 0.65，并且双方领先第二名至少 0.08。
- **Review** 表示两个候选太接近，或从新图反查时发生冲突。
- **Unpaired** 表示分数偏低或另一份文件没有可用页。需人工核实增删或大幅改版的可能性。
- **Blank** 表示可测量的线条太少，浅色扫描件也可能落入这一类。

可以提高 `--min-score` 或 `--min-gap`，减少自动接受的配对。分数用于同一次运行内的候选排序，不能当作准确率。

## 模型与适用范围

程序使用灰度线条图，校正纸面偏移，降低图框权重。从最多 64 张旧版非空页构造平移、模糊、局部遮挡的正样本，用其他页面及打乱的图块构造负样本。通过带正则项和非负权重约束的逻辑回归，学习线条、模糊轮廓、分块密度、横纵投影和边缘五类特征的权重。然后对所有新旧页组合尝试四个直角方向。

优先用于白底、比例接近的图纸。相似标准层、占比过大的图签、严重裁切、倾斜或大规模重绘都可能导致漏配或错配。计算量随两份文件的页数乘积增长。使用前请人工核实，程序不判断工程变更的含义。

代码与原创示例采用 [MIT 许可证](LICENSE)。依赖单独安装，沿用各自的许可证。

### 可选：忽略单独的 PDF 批注

使用 `--ignore-pdf-annotations`，可在匹配及预览缩略图中排除 PDFium 的独立批注渲染，JSON 和预览 PDF 将注明此设置。默认仍包含批注。已合并进原始图纸内容的标记不会被移除，也不是通用图层过滤器。两个相同底图加不同的大面积标记的合成实验中，默认匹配出了两对；关闭批注后两对均保留人工复核。请以原始 PDF 为准。

### 图面像素一致不代表文档内附件一致

当前源码的可选工具核对可信小型 PDF 中 PyMuPDF 文档级嵌入文件的
名称、文件名字段和解码后字节摘要，不把附件写到磁盘，也不修改 PDF。

```sh
python -m pip install pymupdf==1.26.6
python -m examples.catalog_attachment_review approved.pdf received.pdf
```

原生合成复现：五个 PDF 在 PDFium 与 PyMuPDF 中的图面像素相同，
pypdf 独立读出了等长的不同附件字节。附件一致返回 0，字节、名称
变化或缺失返回 1，无法读取返回 2。不覆盖附件注释、所有关联文件、
数字签章或其他隐藏内容；空清单不代表 PDF 完全无附件。限制并非
解压内存硬上限，仅面向可信小型文档，不作审图、测量或安全认证。

### PDF 文本表单的存储值与外观不是同一项证据

SheetRelink 默认渲染路径不初始化 PDFium 表单环境；即使开启表单渲染，
修改文本控件存储值但保留旧外观时，图面仍可能完全一样。
可在可信小型本地 PDF 上执行

```sh
python -m examples.text_widget_review approved.pdf received.pdf --field note
```

原生复现使用两个渲染器以及独立 pypdf 字段读取，证明图面一样
但存储值不同时，所选字段验收返回 1。只核对明确指定的唯一文本
控件名称，报告不打印字段值，不改写 PDF；不验证所有表单、
签章、工程正确性或文件身份。

[PDF 原始图像样本验收](examples/PDF-IMAGE-SAMPLE-REVIEW.md)：固定批准 PNG 的 SHA-256，
明确选择普通 Flate 图像对象，独立比较 pypdf 与 PyMuPDF 解码。16个原创测试中
pypdf 低位深 TIFF predictor 的6组出现794个颜色样本差异，PyMuPDF全部正确。
仅验收原始像素样本，不是渲染、图纸审查或修复。

[原始图像独立提取](examples/PDF-IMAGE-SAMPLE-REVIEW.md#export-the-selected-samples-even-when-the-original-png-is-unavailable)：
固定PDF摘要后直接重建打包的TIFF predictor样本，与PyMuPDF逐样本一致才写入新PNG。
16组真实PDF导出及384组位宽、通道、行边界组合均正确。没有独立原图时，仅表示两种解码一致。

[PDF图像对象候选清单](examples/PDF-IMAGE-SAMPLE-REVIEW.md#find-candidate-image-objects-before-extracting)：
9份固定公开样本含22个引用对象、26次页面资源引用；初版4个候选均经独立导出验证一致，扩展后见下文。
这组样本没有低位深TIFF predictor声明，不能据此估计真实文档普遍性。

[真实公开 PNG predictor 对照](examples/PDF-IMAGE-SAMPLE-REVIEW.md#actual-public-adaptive-png-predictor-pairs-expose-a-separate-discrepancy)：
四组固定公开样本中3个低位深图像的pypdf解码合计104,035个样本不同；
以同页无预测器的原始数组为参考，独立打包字节重建、PyMuPDF及导出的PNG全部匹配。
现支持明确的Flate Predictor15，候选清单更新为9个符合条件、全部独立导出一致。

**版本复核：** 上游固定main源码94bc845已经修正公开PNG预测器差异（104,035→0），
六组TIFF低位深测试仍有794样本不同。两份读取器均自报7.4.2，因此需要固定实际代码版本；
没有重复提交上游。[对照矩阵](examples/PDF-IMAGE-SAMPLE-REVIEW.md#upstream-status-the-png-discrepancy-is-already-corrected-on-the-checked-main-revision)。
