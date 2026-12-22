# 风格卡 style_card.json

风格卡把“脚本测到的”和“眼睛看到的”放在一起，是写 prompt 和验收的唯一依据。`style_ref.py prepare` 会生成骨架（`measured`、`hints` 已填），其余字段由模型看图补全。

核心分工：**对标图只给手法（`technique`）；配色和装饰素材只来自原图（`from_source`）。**

```json
{
  "tier": "tone | render",
  "tier_reason": "一句话说明为什么选这一档",
  "measured": {
    "source": "metrics_source.json",
    "reference": "metrics_reference.json",
    "deltas": {"luminance_p50": 0, "luminance_p05": 0, "contrast_rms": 0, "saturation_mean": 0,
               "colorfulness": 0, "temperature_a": 0, "temperature_b": 0, "grain": 0, "vignette": 0}
  },
  "hints": [{"metric": "luminance.p50", "value": 12.3, "phrase": "brighter, airy, lifted exposure"}],
  "technique": {
    "medium": "媒介：钢笔线稿 / 混合媒介拼贴 / 水彩 / 油画 / 3D 渲染 / 像素 ...",
    "stroke_texture": "笔触、线条质感、材质纹理",
    "lighting": "光线方向、软硬；线稿类写 none",
    "mood": "情绪关键词，不超过 3 个",
    "color_amount": "对标用色的克制程度，如“几乎只有黑线，彩色只作零星点缀”“满彩、柔和平涂”",
    "decoration_idea": "装饰的思路，抽象描述，不写具体物件：如“整幅有一圈拼布画框；主体像贴纸带白边和缝线；四周散放几件手作小物”"
  },
  "from_source": {
    "character": "原图人物的气质、脸型与年龄感、眼神与嘴角、配合气质的妆容、光线方向（每个主要人物一句）",
    "palette_words": "原图主色翻译成的颜色名，如 leaf green, cream knit, navy gingham, steel blue",
    "motifs": ["原图里可做装饰素材的元素，如“裙子的藏青格纹”“马甲上的针织小花”“背景的白色三角梅”"]
  },
  "capture_artifacts": "对标图是翻拍时记下的拍摄伪影（暗角、反光偏色、透视），不属于风格；不是翻拍填 none",
  "preserve": ["原图必须保留的内容，逐条写"],
  "forbid_from_reference": ["对标图里不得照搬的具体元素、同款布局与配色，逐条写"]
}
```

## 填写规则

- `hints` 是脚本按数值自动生成的提示语。翻拍对标图的暗角、高光偏色、颗粒多半是拍摄伪影，对应项删掉；画风级里涉及“变成对标配色”的提示也删掉（配色取原图）。
- `technique` 用具体词，不用“好看”“高级感”这种空词；`decoration_idea` 只写思路，具体物件一律不写。
- `forbid_from_reference` 要写全三类：具体物件（角色、纽扣、波点框、XX 记号、文字、logo）、同款布局（如“顶部一根线挂几个小物件”）、对标配色（如“棕色奶油色系”）。
- `from_source.motifs` 至少列 3 个，给装饰思路找原图里的素材；原图素材太少时宁可少装饰，也不借对标的物件。
- `preserve` 默认至少包含：构图与主体位置、人物脸部与身份、人物真实身体比例、画面文字（原图没有的项删掉）。
- 调色级也取原图色：`technique` 只记影调（明暗、反差、浓淡、整体冷暖），`from_source.palette_words` 照样写原图配色；对标配色照旧列进 `forbid_from_reference`。
