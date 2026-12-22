# 在 Claude Code 里委派 Codex 生成

Claude Code 没有生图工具，画风级的生成这一步交给本机 `codex exec`。2026-12-20 实测（codex-cli 0.177.4，gpt-6-sol，workspace-write）：`codex exec` 会话里有 `view_image` 与 `image_gen__imagegen`，能加载本地图片并完成风格迁移；单次约 4 万 token。

## 首选：一键脚本

```
python scripts/style_ref.py generate --run-dir <目录1> [<目录2> ...] [--env-from-ps1 <你的代理环境脚本.ps1>] [--model gpt-6-sol] [--effort low] [--jobs 4]
```

脚本按下面的手工步骤自动完成：写 `gen_rN.md`、并行调用、按“回报路径 → 日志里的 `session id`（与 `generated_images` 子目录同名，并行时最可靠）→ 回报/日志里提到的会话目录 → 全目录扫描（仅唯一候选）”四级兜底取回、写 `gen_rN.status.json`、自动打分出对照图。模型缺省取环境变量 `STYLE_REF_CODEX_MODEL`，再缺省 `gpt-6-sol`。失败的目录在汇总表里 `ok=False`，看它的 `gen_rN.log` 与 `gen_rN.status.json`。

## 手工步骤（脚本的等价做法，排障时参考）

1. 在运行目录写 `gen_r<轮次>.md`：

   ```text
   只做一件事：图片生成。不要改动任何文件，不要尝试复制文件。
   1. 用 view_image 依次加载：
      Image 1: <运行目录>/source.png（内容来源，编辑目标）
      Image 2: <运行目录>/reference.png（只取风格）
   2. 用内置 image_gen 按下面的 prompt 生成一张图，只生成一次：
   <粘贴 prompt_r<轮次>.md 全文>
   3. 回报一行：GENERATED=<生成文件的完整路径>；失败则回报 ERROR=<报错原文>。
   ```

2. 运行（模型与强度按本机 codex-delegate 的 `pick_tier.py` 取；本机联网命令前要注入代理）：

   ```powershell
   Get-Content gen_r1.md -Raw -Encoding utf8 | codex exec -m <模型> -c model_reasoning_effort=low -s workspace-write -C '<运行目录>' --skip-git-repo-check -o gen_r1.out.md -
   ```

3. 从 `gen_r1.out.md` 取 `GENERATED=` 后的路径（位于 `$CODEX_HOME/generated_images/<会话>/` 下），由主会话复制到运行目录 `result_r1.png`。Codex 沙箱里复制会报 EPERM，所以任务书里明确让它不要复制。
4. 回报不完整时不要当失败：实测会出现只给会话目录不给文件名，甚至回报 `ERROR=EPERM ... scandir` 但图已生成。先在回报里提到的会话目录、再在 `$CODEX_HOME/generated_images/` 下按修改时间找最新的 `exec-*.png`，核对时间在本次运行之后。

多组生成可以并行：每组一个运行目录、各起一个 `codex exec`（2026-12-20 实测 4 组并行全部成功，每组 1–3 分钟）。

## 注意

- 一轮只生成一张，避免会话记录膨胀。
- 委派前告诉用户图片会发往图像生成服务（私人照片需同意）。
