# 拼贴风样板（用户认可的成品，2026-12-21 固化）

适用：对标是拼贴插画卡一类（贴纸人物、布料毛边框、缝钉小道具、墨线涂鸦、纸纹）。通用模板、人物气质原则、重试规则见 `prompting.md`。另一份拼贴样板 `collage-textile.md`（写实织物风）偏写实、有织物质感，近景时用户更喜欢它，拿不准就两版都出。


对标是“拼贴插画卡”一类（贴纸人物、布料毛边框、小道具、墨线涂鸦、纸纹）时，**直接以本节为底稿**，只替换标注为“按原图改”的部分。用户原话：“做到这种程度我就很满意了”。

成品：镜子自拍（奶油色墙与镜框、藏青上衣、藏青格纹长裙、灰蓝菱格斜挎包、墙上一幅蓝橙山景画、右侧玻璃门）→ 拼贴插画。画面要点：

- 整张图一圈**毛边布条画框**，布料是她的藏青格纹裙 + 灰蓝包的皮料，两个对角各压一块缝线布角。
- 人物整体像**贴纸剪下来**：白边 + 虚线缝线轮廓；人物用柔和平涂，脸颊淡粉，比例真实，人仍可辨认。
- 空墙一侧竖排几件**从照片里来的小道具**：发夹那样的藏青蝴蝶结、缩小成邮票的墙上山景画（带邮戳波浪线）、包上那种菱格的绗缝布片、两笔墨线小山与小枝叶。
- 全图压一层**帆布纸纹**；配色只有原图的奶油、藏青、灰蓝，加山景画里的一点青蓝和橙。

## 完整 prompt（原样）

```text
Use case: style-transfer
Primary request: Redraw Image 1 using the drawing technique of Image 2.
Input images: Image 1: content source and edit target — keep its composition, people and objects; ALL colors and ALL decorative motifs must come from Image 1. Image 2: technique reference only — borrow its medium, line quality, texture and the general idea of its decoration; never copy its specific decorative items, characters, text, colors or layout.
Style/medium: mixed-media scrapbook collage illustration: people drawn as soft flat-shaded digital painting with gentle rosy cheeks; the main figures cut out like stickers with a white margin and a dashed stitch outline; a frayed fabric-scrap frame around the whole picture; a few small handmade props pinned or sewn on; thin sketchy ink doodles; woven canvas-paper texture over everything.
Color palette: derived from Image 1 only: warm cream wall, navy, navy-and-white plaid, slate blue-grey, with small accents of teal blue and golden orange from the wall painting. Do not use Image 2's brown and cream palette.
Decoration (reinterpreted from Image 1): make the frame from frayed scraps of navy plaid fabric like her skirt and slate blue-grey leather like her bag; small props taken from the photo itself, such as a dark hair-clip bow, a tiny mountain-landscape stamp echoing the wall painting, a quilted diamond patch echoing the bag.
Constraints: keep unchanged: composition: tall mirror with cream frame on the left, reflection fills the frame; the young woman holding a phone in front of her face with the other hand near her mouth, ponytail with hair clip; navy long-sleeve top, navy plaid long skirt, blue-grey crossbody bag; the framed mountain landscape picture on the wall and the glass door on the right. Keep real human body proportions (do not turn people into chibi). Keep faces recognizable as the same people, drawn in the illustration's style.
Avoid: the brown polka-dot border; the XX cross marks; the round sewing buttons; the safety pin; the goggles figure; the chibi girl character; the teapot and coffee cup; any brand names, logos or text from Image 2; the uneven lighting, vignette and photo glare in Image 2 (it is a photo of a printed card); no added text; no watermark.
```

## 换一张原图时怎么改

| 行 | 处理 | 说明 |
|---|---|---|
| Use case / Primary request / Input images | **照抄** | 定死“手法来自 Image 2、颜色与装饰来自 Image 1”的分工，是成败关键。 |
| Style/medium | **照抄，但删掉 `with gentle rosy cheeks`**（腮红归下一行按气质写）；人物多时把 the main figures 留着即可 | 这一行就是“拼贴风”本身：平涂人物、贴纸白边 + 虚线缝线、毛边布框、缝钉小道具、细墨线、帆布纸纹。对标换成别的拼贴卡，只在这里增删它独有的手法词。 |
| Character and mood（样板原文没有这一行，**必须新增**，放在 Style/medium 之后） | **按原图人物写** | 写法见下方“气质行”。不写的话模型会把人画成对标角色那种甜美少女脸。 |
| Color palette | **按原图改** | 列原图 4–6 个主色，用原图里的物件命名（墙、衣服、包、画），点缀色也要来自原图某处；**发色必须单列并写死深浅**（如 `jet black hair (keep it this dark)`）——4 张实测里没写的 2 张头发被画成棕色、写了的保持住；末句点名排除对标的配色。对标是满彩拼贴，不需要“Color amount”那句。原图配色碰巧和对标相近（如棕墙 + 奶油色衣服）时，末句改成 `These colors happen to resemble Image 2's, but take every color from Image 1's own objects.`，别写“不要用对标配色”，否则模型会连原图的颜色一起回避。 |
| Decoration | **按原图改** | 画框材料 = 原图里最有质感的 1–2 种面料/材质（格纹、针织、皮料、牛仔）；小道具 = 原图里 2–3 个能缩成小物件的东西（发饰、墙上的画、包的纹理、花、玩具），写成“X echoing Y”。不写摆放位置，让模型按画面空处安排。 |
| Constraints | **按原图改** | 逐条写构图（主体在哪、背景有什么）、人物动作与发型、每件衣物和包的颜色款式、背景里要留的物件；末两句（真实比例、人脸可辨认）照抄。 |
| Avoid | **对标元素按对标改，后半句照抄** | 点名对标里每一样具体物件、角色、文字/logo 和它的边框样式；对标是翻拍卡片时保留“uneven lighting, vignette and photo glare”一句；末尾 no added text; no watermark 照抄。 |

**气质行（2026-12-21 趴桌照实测）**：样板直出时，清冷文艺的成年女性被画成圆脸、闭眼长睫毛、两坨腮红、平光加小星星的甜美少女。加这一行后气质回来（第 2 轮），再把妆容按气质写回（第 3 轮）最接近原图：

```text
Character and mood (from Image 1, more important than the decoration): a quiet, introspective, slightly melancholic and cool young woman, elegant and mature, not cute or sweet; long oval face with defined cheekbones and a slim jaw, kept at her real age; heavy-lidded eyes gazing down (lids half lowered, not fully closed, no long doll lashes); relaxed lips that do not smile; her makeup supports this mood: a sheer, diffused warm flush high on the cheekbones and lightly across the bridge of the nose, soft muted rose lips (not round pink cute blush circles); soft directional window light from the right with gentle shadows modeling her face, neck and arms, as in the photo; the whole picture should feel still and contemplative.
```

要点：气质词 + 明确说“不是什么”（not cute or sweet）；脸型与年龄；眼神和嘴角的具体状态；妆容按气质写；原图的光线方向。涂鸦也要配气质：清冷的写 `sparse, fine ink line doodles ... quiet botanical lines only, no sparkles or cute marks`。

**近景特写（人物占满画面，2026-12-21 实测）**：样板原句容易出成“照片加滤镜 + 撕纸框”，人物没有贴纸边、发色变浅。第一轮就在 Style/medium 末尾加：

```text
It must read clearly as a hand-drawn illustration, not a filtered photo: simplified flat color shapes for face, hair and clothes, hair drawn as a few soft clumps with fine ink strand lines, little photographic detail; she is cut out as a sticker with a white margin and dashed stitch outline even though she fills the picture, with a few thin ink doodles in the frame margins.
```

深色头发在 Color palette 里写成 `very dark ... almost black hair (keep it this dark, not reddish)`。（这例在旧算法下只有 0.34，改为按画框宽度往里裁后是 0.90。）

自检：成品里不应出现对标的任何具体物件或同款边框；画框与道具都能在原图里指出出处；人物比例与脸不走样；`layout_recall` ≥ 0.45（这张 0.76；0.40–0.55 之间要看图定）。

## 补充例：花园照（2026-12-20，素材替换）

对标：拼贴插画卡（棕色波点毛边框、XX、纽扣、Q 版角色）。原图：花墙前的人像（藏青格纹裙、米色针织马甲带小花、白色三角梅、小孩粉条纹衣）。

```text
Decoration (reinterpreted from Image 1): make the frame from frayed scraps of fabric echoing the navy gingham skirt and the cream knit vest; small props taken from the photo itself, such as a knit flower appliqué like the ones on her vest, a few white bougainvillea petals, a pink striped scrap echoing the child's top.
Avoid: the brown polka-dot border; the XX cross marks; the round sewing buttons; the safety pin; the chibi girl character; any brand names, logos or text from Image 2; ...
```

结果：画框和道具全部换成原图素材，对标元素无泄漏（用户认可方向）。
