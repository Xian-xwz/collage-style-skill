# 画风级 prompt 写法

在 `$imagegen` 的共享 prompt 结构上写，用例固定为 `style-transfer`。保持短，风格卡里没有依据的细节不要加。

**原则：手法来自对标图（风格卡 `technique`），配色、装饰素材和人物气质来自原图（`from_source`），对标图的具体元素、同款布局、配色一律不用（`forbid_from_reference`）。**

**人物气质是内容，不是手法**（用户 2026-12-21 定）：对标角色的脸型、表情、腮红画法属于“它的人”，不能当手法套到原图人物身上。每张都要写 Character and mood 一行，把原图人物的气质、神态、脸型与年龄感、妆容、光线写清楚；妆容是气质的道具，按气质选画法（甜美：两颊圆粉；清冷：颧骨与鼻梁一层薄晕染），不禁用也不固定。

## 模板

```text
Use case: style-transfer
Primary request: Redraw Image 1 using the drawing technique of Image 2.
Input images: Image 1: content source and edit target — keep its composition, people and objects; ALL colors and ALL decorative motifs must come from Image 1. Image 2: technique reference only — borrow its medium, line quality, texture and the general idea of its decoration; never copy its specific decorative items, characters, text, colors or layout.
Style/medium: <technique.medium>. <technique.stroke_texture>.
Character and mood (from Image 1, more important than the decoration): <from_source.character：气质；脸型与年龄感；眼神与嘴角；配合气质的妆容画法；原图光线方向与明暗>.
Color palette: derived from Image 1 only: <from_source.palette_words>. Color amount follows Image 2: <technique.color_amount>. Do not use Image 2's palette.
Decoration (reinterpreted from Image 1): <把 technique.decoration_idea 落到 from_source.motifs 上，写成具体做法，位置和布局不要照抄 Image 2>.
Constraints: keep unchanged: <preserve 逐条>. Keep real human body proportions (do not turn people into chibi). Keep faces recognizable as the same people, drawn in the illustration's style.
Avoid: <forbid_from_reference 逐条，含同款布局>; <对标图是翻拍时加：the uneven lighting, vignette and photo glare in Image 2 (it is a photo of a printed card)>; no added text; no watermark.
```

**画面里的文字**（衣服印字、号码、招牌）在 Constraints 里逐字写出，并加 `Keep all lettering exactly as in Image 1`。对镜自拍里的字是镜像反着的，要写明 `the lettering is mirror-reversed because it is seen in a mirror; keep it mirror-reversed exactly as in Image 1`（2026-12-23 粉色球衣照：没写这句的扁平版把镜像字改成乱码、号码被翻正；写实织物版碰巧保住）。

## 风格样板

用户认可过成品的风格，有一份可直接改写的底稿，按对标风格去翻：

| 风格 | 文件 | 适用对标 |
|---|---|---|
| 拼贴风（扁平插画） | `references/collage.md` | 拼贴插画卡：贴纸人物、布料毛边框、缝钉小道具、墨线涂鸦、纸纹 |
| 拼贴风（写实织物） | `references/collage-textile.md` | 写实细腻的人物 + 针织/毛毡/麻布/刺绣手感 + 暖燕麦统一色调；近景特写、要“好看有质感”时优先 |

没有样板的风格按上方模板写；成品得到用户认可后，照 `collage.md` 的结构另存一份样板（完整 prompt 原样 + 逐行照抄/改写表 + 实测要点），在本表登记。

## 通用反例：同款布局

反例：对标线稿卡顶部是“一根线挂三颗纽扣”。第 1 轮照抄了线和纽扣；第 2 轮换成“一根线挂蝴蝶结和邮票”，物件换了但**布局仍是同款**，也不合格。装饰位置要按原图重新构思，并把“顶部一根线挂小物件的布局”写进 Avoid。

## 数值到文字的对照

`style_ref.py prepare` 按下表自动生成 `hints`。画风级只用其中描述**手法**的项（对比度、颗粒、锐度等）；涉及“变成对标配色/色温”的项不用（配色取原图）。调色级不需要 prompt（它用 `tonal` 只借明暗、浓淡与整体冷暖，物体颜色留原图）。翻拍对标的暗角、高光偏色、颗粒多是拍摄伪影，跳过。

| 指标 | 条件 | 写法 |
|---|---|---|
| luminance.p50 | 对标 − 原图 > +10 | brighter, airy, lifted exposure |
| | < −10 | darker, low-key |
| contrast.rms | 对标 > 原图 × 1.25 | high contrast, deep blacks |
| | < 原图 × 0.8 | low contrast, soft faded tones |
| luminance.p05 | 对标 > 12 | lifted / milky blacks |
| saturation.mean | 对标 > 原图 × 1.3 | vivid, saturated colors |
| | < 原图 × 0.7 | muted, desaturated palette |
| temperature.b_mean | 对标 − 原图 > +5 | warmer, golden cast |
| | < −5 | cooler, blue cast |
| split_tone | 阴影与高光 b* 符号相反且各自绝对值 > 4 | split toning: <冷/暖> shadows, <暖/冷> highlights |
| grain | 对标 > 原图 × 2 | visible film grain |
| vignette | 对标 < 0.85 | noticeable dark vignette |
| sharpness | 对标 < 原图 × 0.5 | soft focus, gentle blur |

## 重试时怎么改

- 只针对上一轮的具体差距加一两句，不整段重写。
- 出现对标元素或同款布局：点名写进 `Avoid`，并在 Decoration 里给出原图素材的替代做法。
- 上色过多（对标很克制）：在 Color palette 里强调 `only a few small accents of <原图色> on <具体部位>; everything else black ink on paper`。
- 结构保真不过线：把走样的部位写进 `keep unchanged`，并加 `preserve exact silhouettes and positions of <部位>`。
- 对标是 Q 版、夸张比例的角色画：保留 Constraints 里的真实比例与可辨认人脸两句（实测有效）。
