# collage-style · 拼贴风改图 Skill

把你的照片画成**拼贴插画**：人物像贴纸一样剪下来，四周一圈布料毛边框，空处缝几样小道具，再压一层墨线涂鸦和纸纹。

做法是给一张**对标图**（只借它的画法）和一张**原图**（提供内容），把原图用对标图的风格重新画一遍。拼贴风有实测过的提示词样板，换成别的画风的对标图也能用。

和常见“套模板”的 AI 风格化不一样，这个 skill 坚持**两张图各管一半**：

| | 原图 | 对标图 |
|---|---|---|
| 提供 | 构图、人物与身份、**人物气质**（神态、脸型、年龄感、妆容、光线）、**配色**、**装饰素材** | **手法**：媒介、笔触、材质纹理、装饰的思路 |
| 不照搬 | — | 它的具体元素（角色、道具、文字、logo）、配色、布局 |

比如对标是一张拼贴插画卡，带波点布框和纽扣：成品也会有一圈布框和几样小道具，但布料取自原图人物的裙子，道具取自原图里的发夹、墙上的画、包的纹理。

## 两档

- **调色级（tone）**：照片对照片，本地脚本做确定性影调迁移。借对标的明暗、浓淡和整体冷暖，物体颜色不变。附带导出 `.cube` LUT。
- **画风级（render）**：照片转插画、拼贴、线稿等，通过 Codex CLI 的 `$imagegen` 重绘。拼贴风有两份实测过的**提示词样板**：`references/collage-textile.md`（写实织物风，写实细腻的脸 + 针织毛毡刺绣手感 + 暖燕麦色调）和 `references/collage.md`（扁平插画拼贴）。

一键脚本 `scripts/style_ref.py` 负责准备、并行生成、取回、打分和出对照图。

## 安装

把 `collage-style/` 目录放进你的 skills 目录：

- Claude Code：`~/.claude/skills/collage-style`
- Codex：`$CODEX_HOME/skills/collage-style`

依赖：Python 3.10+，`pip install numpy scipy pillow`（跑测试另需 `pytest`）。画风级需要本机装好并登录 [Codex CLI](https://github.com/openai/codex)。

## 用法

在 Claude Code 或 Codex 里直接说“照这张图的风格改我的图”，并附上两张图即可，流程写在 `SKILL.md` 里。也可以手动跑脚本：

```bash
cd collage-style
python scripts/style_ref.py prepare --source me.jpg --reference ref.jpg --out-dir run1
python scripts/style_ref.py tone --run-dir run1                 # 调色级
# 画风级：先按 references/prompting.md 写 run1/prompt_r1.md，然后：
python scripts/style_ref.py generate --run-dir run1
python scripts/style_ref.py status --run-dir run1
```

测试：

```bash
cd collage-style
python -m pytest tests -q
```

## 注意

- 画风级会把图片上传到图像生成服务。处理别人的照片（尤其是儿童）前，先取得本人同意。
- 生成内容请按当地法规标注为 AI 生成。
- 对标图只借画法。别在宣传中冒用对标作品的品牌或角色名。

## License

MIT
