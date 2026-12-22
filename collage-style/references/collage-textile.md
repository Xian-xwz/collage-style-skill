# 写实织物风样板（用户认可的成品，2026-12-23 固化）

拼贴风的第二个样板。和 `collage.md`（扁平插画拼贴）同属拼贴，区别在画法：**脸和人物偏写实细腻，材质有手作织物的触感，全图统一成暖燕麦色调**。通用模板、人物气质原则、重试规则见 `prompting.md`。

## 什么时候用这一份

- 用户想要“好看、温柔、有质感”，而不是明显的手绘插画感；或者对标本身就是偏写实的织物/刺绣拼贴。
- 近景特写、人物占满画面时尤其合适：扁平样板在近景容易把脸画扁、丢掉照片里的神态。
- 两份样板拿不准时，各出一版让用户挑（2026-12-23 发夹托脸照两版并排，用户选了这一种：“其实我觉得这个更好看”）。

## 和 `collage.md` 的取舍差别

| | `collage.md` 扁平拼贴 | 本样板 写实织物 |
|---|---|---|
| 人物 | 平涂色块 + 细墨线，“不能像加滤镜的照片” | 写实细腻，贴近照片，发丝根根分明 |
| 材质 | 帆布纸纹、墨线涂鸦 | 针织罗纹、羊毛毡、麻布毛边、刺绣，摸得到的手感 |
| 配色 | 严格取原图颜色，背景保留原色 | 全图统一成暖燕麦/拿铁色调，物件本色仍可辨；背景可往暖灰褐收 |
| 装饰 | 只用原图里的东西 | 优先呼应原图；也允许一两件与人物气质相配的小刺绣（小花、麻绳蝴蝶结），只放角落 |

两条底线不变：人物气质取自原图；对标图的具体物件、角色、文字、同款布局不照搬。

## 完整 prompt（原样，发夹托脸照）

原图：近景，奶白针织毛衣（棕色罗纹袖口）、驼色背带、黑色长卷发、白色羊毛毡发夹（黄心）、浅灰紫墙；双手托脸，抬眼斜看镜头。对标：一张写实柔和的织物拼贴人像。

```text
Use case: style-transfer
Primary request: Redraw Image 1 using the drawing technique of Image 2.
Input images: Image 1: content source and edit target — keep its composition, people and objects. Image 2: technique reference only — borrow its medium, texture and the general idea of its decoration; never copy its specific decorative items, characters, text or layout.
Style/medium: mixed-media textile collage portrait. People are painted in a soft, refined, realistic style that stays close to the photo: natural facial features and proportions, delicate skin with a subtle painted texture, hair rendered as many fine individual strands. Every material feels tactile and handmade: knitwear with clearly visible ribbed wool stitches, small accessories made of felted wool, matte painted canvas. The main figure is cut out like a sticker with a cream margin and a dashed running-stitch outline; a frayed natural linen / burlap frame with a stitched dashed inner border runs around the whole picture; one or two small embroidered or handmade accents sit in the corners; a fine canvas weave and soft grain lie over everything; the finish is warm, soft and low in contrast.
Character and mood (from Image 1, more important than the decoration): a cool, aloof, slightly moody young woman with a quiet, knowing edge, not cute or sweet; head tilted to the left of the picture and resting in both hands, the long sweater sleeves pulled over her palms with fingertips at her temple and cheek; soft oval face with a slim chin, kept at her real age; eyes looking up at the viewer from under her brows with a calm, sidelong, half-lidded gaze (no long doll lashes); relaxed lips with a soft red tint, not smiling; her makeup supports this mood: a sheer, diffused warm flush on the cheeks, the nose tip and around the eyes, muted red lips (not round pink cute blush circles); soft flat indoor light from the front with gentle shadow under her hair; the whole picture feels close, hushed and intimate.
Color palette: harmonize the whole picture into one warm, soft oatmeal-and-latte tone (cream, sand, taupe, warm brown) while every object keeps its own color from Image 1 recognizable: very dark almost black hair (keep it this dark), ivory-cream knit sweater, chocolate-brown ribbed cuff trim, camel tan overall straps with silver-grey buckles, white felt hair clip with a yellow center, warm skin; her plain wall may be warmed and softened toward a muted taupe.
Decoration: frame of frayed natural linen with a stitched dashed border; in one top corner a small sprig of embroidered cream flowers with yellow centers echoing her felt hair clip; in one bottom corner a little twine bow on a small cream knit swatch echoing her sweater cuffs; keep accents small, in the corners, never covering her.
Constraints: keep unchanged: composition: a close-up, she fills most of the picture, face in the middle slightly left, head tilted toward the left of the picture; both hands cupping her face, sleeves covering her palms, the brown ribbed cuff edges visible near her cheeks and temple; long very dark wavy hair parted in the middle, falling over both shoulders, a few strands across her face; the white teardrop felt hair clip with a yellow center on the right side of her head near the top; ivory cream knit sweater; camel tan overall straps with silver-grey buckles on both shoulders. Keep real human body proportions (do not turn people into chibi). Keep faces recognizable as the same people.
Avoid: anything specific from Image 2: its denim frame and denim scraps, the ruffled wall lamp, the necklace charm, the ink botanical sprigs, the dark wood-paneled wall, the woman in the off-shoulder blouse; flat cartoon shading, doll face, big sparkly eyes, oversaturated colors; no added text; no watermark.
```

## 换一张原图时怎么改

| 行 | 处理 | 说明 |
|---|---|---|
| Use case / Primary request / Input images | **照抄** | 注意 Input images 比扁平样板少了“ALL colors must come from Image 1”，因为本样板要统一色调。 |
| Style/medium | **照抄**；把材质那句换成原图实际的面料（针织→`knitwear with visible ribbed wool stitches`，T 恤/背带裤→`cotton jersey and canvas with visible weave`） | 这一行就是本风格：写实细腻的人、可触摸的材质、贴纸白边 + 虚线缝线、麻布毛边框、角落小手作、帆布纹与柔和颗粒、暖而低反差。 |
| Character and mood | **按原图人物写** | 写法同 `collage.md` 的“气质行”。妆容按气质写。 |
| Color palette | **首句照抄，后面逐个列原图物件的颜色** | 首句 `harmonize the whole picture into one warm, soft oatmeal-and-latte tone ...while every object keeps its own color from Image 1 recognizable` 是本风格的统一色调；发色照旧单列并写死深浅；背景墙可写 `may be warmed` 。 |
| Decoration | **按原图改** | 框固定用麻布毛边 + 虚线缝边；角落 1–2 件小物：先找能呼应原图的（发夹→同色刺绣小花，袖口→小块针织片，条纹衣→条纹布贴，背带裤→小口袋），写成 `echoing ...`；末句 `keep accents small, in the corners, never covering her` 照抄。 |
| Constraints | **按原图改** | 同 `collage.md`：逐条写构图、动作发型、衣物颜色款式、背景物件；末两句照抄。 |
| Avoid | **对标元素按对标改，后半句照抄** | 点名对标的具体物件；`flat cartoon shading, doll face, big sparkly eyes, oversaturated colors` 是本风格专用，照抄。 |

## 实测（2026-12-23）

- 发夹托脸照：一轮出图，几乎复现用户选中的那张（写实脸、罗纹毛衣、毛毡发夹、角落刺绣小花与麻绳蝴蝶结）。`layout_recall` 只有 0.20：成图整体右移约 5%、缩到 0.9，而打分的内缩搜索只做居中裁切，测不出这种偏移；用户选中的旧版同类成图是 0.56。**近景出现低分先看图，构图对就算过。**
- 条纹上衣对镜自拍（换图验证）：一轮出图，`layout_recall` 0.80；角落换成条纹布贴和卡其小口袋加麻绳蝴蝶结，都取自她的衣服。

自检：脸像本人且有原图神态；材质摸得到；色调统一但发色、衣物本色可辨；角落装饰不超过两件且不挡人；对标的具体物件没出现。
