"""风格参照运行目录的一键准备、生成、评分与交付。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

from color_transfer import _write_cube, transfer
from contact_sheet import make_contact_sheet
from score import score as compute_score
from style_common import load_image
from style_metrics import compute_metrics


def _json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _hint(metric, value, phrase):
    return {"metric": metric, "value": value, "phrase": phrase}


def _hints(source, reference):
    """按 prompting.md 的数值条件翻译；翻拍伪影仍由人工填写风格卡后判断。"""
    hints = []
    src_l, ref_l = source["luminance"], reference["luminance"]
    delta = ref_l["p50"] - src_l["p50"]
    if delta > 10:
        hints.append(_hint("luminance.p50", delta, "brighter, airy, lifted exposure"))
    elif delta < -10:
        hints.append(_hint("luminance.p50", delta, "darker, low-key"))
    if ref_l["p05"] > 12:
        hints.append(_hint("luminance.p05", ref_l["p05"], "lifted / milky blacks"))
    src_c, ref_c = source["contrast"]["rms"], reference["contrast"]["rms"]
    if ref_c > src_c * 1.25:
        hints.append(_hint("contrast.rms", ref_c, "high contrast, deep blacks"))
    elif ref_c < src_c * 0.8:
        hints.append(_hint("contrast.rms", ref_c, "low contrast, soft faded tones"))
    src_s, ref_s = source["saturation"]["mean"], reference["saturation"]["mean"]
    if ref_s > src_s * 1.3:
        hints.append(_hint("saturation.mean", ref_s, "vivid, saturated colors"))
    elif ref_s < src_s * 0.7:
        hints.append(_hint("saturation.mean", ref_s, "muted, desaturated palette"))
    delta_b = reference["temperature"]["b_mean"] - source["temperature"]["b_mean"]
    if delta_b > 5:
        hints.append(_hint("temperature.b_mean", delta_b, "warmer, golden cast"))
    elif delta_b < -5:
        hints.append(_hint("temperature.b_mean", delta_b, "cooler, blue cast"))
    shadow_b = reference["split_tone"]["shadow_b"]
    highlight_b = reference["split_tone"]["highlight_b"]
    if shadow_b * highlight_b < 0 and abs(shadow_b) > 4 and abs(highlight_b) > 4:
        shadow = "warm" if shadow_b > 0 else "cool"
        highlight = "warm" if highlight_b > 0 else "cool"
        hints.append(_hint("split_tone", {"shadow_b": shadow_b, "highlight_b": highlight_b},
                           f"split toning: {shadow} shadows, {highlight} highlights"))
    if reference["grain"] > source["grain"] * 2:
        hints.append(_hint("grain", reference["grain"], "visible film grain"))
    if reference["vignette"] < 0.85:
        hints.append(_hint("vignette", reference["vignette"], "noticeable dark vignette"))
    if reference["sharpness"] < source["sharpness"] * 0.5:
        hints.append(_hint("sharpness", reference["sharpness"], "soft focus, gentle blur"))
    return hints


def _deltas(source, reference):
    fields = {
        "luminance_p50": ("luminance", "p50"),
        "luminance_p05": ("luminance", "p05"),
        "contrast_rms": ("contrast", "rms"),
        "saturation_mean": ("saturation", "mean"),
        "colorfulness": ("saturation", "colorfulness"),
        "temperature_a": ("temperature", "a_mean"),
        "temperature_b": ("temperature", "b_mean"),
    }
    values = {name: round(reference[group][key] - source[group][key], 4)
              for name, (group, key) in fields.items()}
    values["grain"] = round(reference["grain"] - source["grain"], 4)
    values["vignette"] = round(reference["vignette"] - source["vignette"], 4)
    return values


def prepare(args):
    run = Path(args.out_dir).expanduser().resolve()
    if run.exists() and not run.is_dir():
        raise ValueError(f"运行目录不是文件夹：{run}")
    if run.exists() and any(run.iterdir()) and not args.force:
        raise ValueError(f"运行目录非空：{run}；如需覆盖请加 --force")
    run.mkdir(parents=True, exist_ok=True)
    with Image.open(args.source) as opened:
        opened.save(run / "source.png", format="PNG")
    with Image.open(args.reference) as opened:
        if args.crop_ref:
            try:
                box = tuple(int(part.strip()) for part in args.crop_ref.split(","))
            except ValueError as exc:
                raise ValueError("--crop-ref 须为 x0,y0,x1,y1 四个整数") from exc
            if len(box) != 4:
                raise ValueError("--crop-ref 须为 x0,y0,x1,y1 四个整数")
            x0, y0, x1, y1 = box
            if not (0 <= x0 < x1 <= opened.width and 0 <= y0 < y1 <= opened.height):
                raise ValueError("--crop-ref 超出对标图范围或宽高无效")
            reference = opened.crop(box)
        else:
            reference = opened.copy()
        reference.save(run / "reference.png", format="PNG")
    source_rgb, _ = load_image(run / "source.png")
    reference_rgb, _ = load_image(run / "reference.png")
    source_metrics = compute_metrics(source_rgb)
    reference_metrics = compute_metrics(reference_rgb)
    _json(run / "metrics_source.json", source_metrics)
    _json(run / "metrics_reference.json", reference_metrics)
    hints = _hints(source_metrics, reference_metrics)
    card = {
        "tier": None, "tier_reason": "",
        "measured": {"source": "metrics_source.json", "reference": "metrics_reference.json",
                     "deltas": _deltas(source_metrics, reference_metrics)},
        "hints": hints,
        "technique": {key: "" for key in ("medium", "stroke_texture", "lighting", "mood",
                                             "color_amount", "decoration_idea")},
        "from_source": {"palette_words": "", "motifs": [], "character": ""},
        "capture_artifacts": "", "preserve": [],
        "forbid_from_reference": [],
    }
    if args.name:
        card["name"] = args.name
    _json(run / "style_card.json", card)
    print(f"{run}\nhints: {len(hints)}")


def _round_number(run, requested):
    if requested is not None:
        if requested < 1:
            raise ValueError("轮次须大于 0")
        return requested
    numbers = [int(match.group(1)) for path in run.glob("prompt_r*.md")
               if (match := re.fullmatch(r"prompt_r(\d+)\.md", path.name))]
    if not numbers:
        raise ValueError(f"没有 prompt_rN.md：{run}")
    return max(numbers)


def _score_run(run, tier, number=None):
    suffix = "tone" if tier == "tone" else f"r{number}"
    result = run / f"result_{suffix}.png"
    if not result.is_file():
        raise FileNotFoundError(result)
    source, _ = load_image(run / "source.png")
    reference, _ = load_image(run / "reference.png")
    output, _ = load_image(result)
    summary = compute_score(source, reference, output, tier=tier)
    _json(run / f"score_{suffix}.json", summary)
    sheet = make_contact_sheet([run / "source.png", run / "reference.png", result],
                               ["原图", "对标图", "结果"], height=520, score=summary)
    sheet.save(run / f"sheet_{suffix}.png")
    return summary


def score(args):
    run = Path(args.run_dir).expanduser().resolve()
    tier = args.tier or _read_json(run / "style_card.json").get("tier") or "render"
    if tier not in ("render", "tone"):
        raise ValueError("tier 必须是 tone 或 render")
    number = None if tier == "tone" else _round_number(run, args.round)
    summary = _score_run(run, tier, number)
    print(json.dumps(summary, ensure_ascii=False))


def tone(args):
    run = Path(args.run_dir).expanduser().resolve()
    source, alpha = load_image(run / "source.png")
    reference, _ = load_image(run / "reference.png")
    src_rgb, ref_rgb = np.asarray(source), np.asarray(reference)
    output = Image.fromarray(transfer(src_rgb, ref_rgb, args.method, args.strength))
    if alpha is not None:
        output.putalpha(alpha)
    output.save(run / "result_tone.png")
    _write_cube(run / "style.cube", src_rgb, ref_rgb, args.method, args.strength, 33)
    summary = _score_run(run, "tone")
    print(json.dumps(summary, ensure_ascii=False))


def _codex_command(raw):
    parts = shlex.split(raw, posix=False)
    parts = [part[1:-1] if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'"
             else part for part in parts]
    if not parts:
        raise ValueError("--codex-cmd 不能为空")
    first = shutil.which(parts[0])
    if first is None and Path(parts[0]).is_file():
        first = str(Path(parts[0]).resolve())
    if first is None:
        for suffix in (".cmd", ".exe", ".ps1"):
            first = shutil.which(parts[0] + suffix)
            if first:
                break
    if first is None:
        raise FileNotFoundError(f"找不到 Codex 命令：{parts[0]}")
    if first.lower().endswith(".ps1"):
        pwsh = shutil.which("pwsh")
        if not pwsh:
            raise FileNotFoundError("运行 codex.ps1 需要 pwsh")
        return [pwsh, "-NoProfile", "-File", first, *parts[1:]]
    return [first, *parts[1:]]


def _proxy_environment(ps1, original):
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise FileNotFoundError("--env-from-ps1 需要 pwsh")
    script = Path(ps1).expanduser().resolve()
    if not script.is_file():
        raise FileNotFoundError(script)
    quoted = str(script).replace("'", "''")
    code = ("[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
            f"& '{quoted}' | Out-Null; Get-ChildItem env: | ForEach-Object "
            "{ $_.Name + '=' + $_.Value }")
    completed = subprocess.run([pwsh, "-NoProfile", "-Command", code],
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=original, check=False)
    if completed.returncode:
        raise RuntimeError(f"代理环境脚本失败：{completed.stderr.strip()}")
    environment = dict(original)
    for line in completed.stdout.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            environment[key] = value
    return environment


def _task_text(run, prompt):
    source = (run / "source.png").resolve()
    reference = (run / "reference.png").resolve()
    return ("只做一件事：图片生成。不要改动任何文件，不要尝试复制文件，不要列目录。\n"
            "1. 用 view_image 依次加载：\n"
            f"   Image 1: {source}（内容来源，编辑目标；配色与装饰元素都从这里取）\n"
            f"   Image 2: {reference}（只取手法：媒介、笔触、材质、装饰思路；不取它的具体元素和配色）\n"
            "2. 用内置 image_gen 按下面的 prompt 生成一张图，只生成一次：\n"
            f"{prompt}\n"
            "3. 回报一行：GENERATED=<生成文件的完整路径>；失败则回报 ERROR=<报错原文>。\n")


def _invoke(item, command, model, effort, timeout, environment):
    run, number = item
    start = time.time()
    returned = None
    error = None
    text = ""
    try:
        prompt = (run / f"prompt_r{number}.md").read_text(encoding="utf-8")
        text = _task_text(run, prompt)
        (run / f"gen_r{number}.md").write_text(text, encoding="utf-8")
        arguments = [*command, "exec", "-m", model, "-c", f"model_reasoning_effort={effort}",
                     "-s", "workspace-write", "-C", str(run), "--skip-git-repo-check",
                     "-o", str(run / f"gen_r{number}.out.md"), "-"]
        completed = subprocess.run(arguments, input=text, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", cwd=run, env=environment,
                                   timeout=timeout, check=False)
        returned = completed.returncode
        (run / f"gen_r{number}.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
    except subprocess.TimeoutExpired as exc:
        error = f"超时：{timeout} 秒"
        stdout = exc.stdout or b""
        stderr = exc.stderr or b""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        (run / f"gen_r{number}.log").write_text(stdout + stderr, encoding="utf-8")
    except Exception as exc:
        error = str(exc)
        (run / f"gen_r{number}.log").write_text(error + "\n", encoding="utf-8")
    return {"run": run, "round": number, "start": start, "returncode": returned,
            "seconds": round(time.time() - start, 3), "error": error}


_SESSION = re.compile(r"generated_images[\\/][0-9a-f-]{20,}", re.IGNORECASE)
# codex exec 日志开头打印 "session id: <uuid>"，与 generated_images 下的子目录同名（2026-12-20 实测）
_SESSION_ID = re.compile(r"^session id:\s*([0-9a-f-]{20,})\s*$", re.IGNORECASE | re.MULTILINE)


def _fresh(path, start):
    return path.is_file() and path.suffix.lower() == ".png" and path.stat().st_mtime >= start - 2


def _newest(paths, start):
    fresh = [path for path in paths if _fresh(path, start)]
    return max(fresh, key=lambda path: path.stat().st_mtime) if fresh else None


def _resolve(item, generated_root):
    run, number, start = item["run"], item["round"], item["start"]
    if item["error"] is not None:
        item["ok"] = False
        item["source_path"] = None
        item["how"] = None
        _json(run / f"gen_r{number}.status.json",
              {key: item.get(key) for key in ("round", "ok", "source_path", "how",
                                                 "returncode", "seconds", "error")})
        return item
    report = run / f"gen_r{number}.out.md"
    report_text = report.read_text(encoding="utf-8", errors="replace") if report.is_file() else ""
    log = run / f"gen_r{number}.log"
    log_text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    chosen, how = None, None
    for line in report_text.splitlines():
        if line.startswith("GENERATED="):
            candidate = Path(line[len("GENERATED="):].strip().strip('"\''))
            if candidate.is_file() and candidate.suffix.lower() == ".png":
                chosen, how = candidate, "reported"
                break
    if chosen is None:
        for match in _SESSION_ID.finditer(log_text):
            session = generated_root / match.group(1)
            if session.is_dir():
                chosen = _newest(session.glob("*.png"), start)
                if chosen is not None:
                    how = "session_id"
                    break
    if chosen is None:
        for match in _SESSION.finditer(report_text + "\n" + log_text):
            session = generated_root / re.split(r"[\\/]", match.group())[1]
            if session.is_dir():
                chosen = _newest(session.glob("*.png"), start)
                if chosen is not None:
                    how = "session_dir"
                    break
    if chosen is None and generated_root.is_dir():
        candidates = [path for path in generated_root.glob("*/exec-*.png") if _fresh(path, start)]
        if len(candidates) == 1:
            chosen, how = candidates[0], "scan"
        elif len(candidates) > 1:
            item["error"] = "无法唯一确定生成文件：扫描发现多个候选"
    if chosen is not None:
        try:
            shutil.copyfile(chosen, run / f"result_r{number}.png")
            item["source_path"] = str(chosen.resolve())
            item["how"] = how
            item["ok"] = True
            item["error"] = None
            item["score"] = _score_run(run, "render", number)
        except Exception as exc:
            item["ok"] = False
            item["error"] = f"复制或评分失败：{exc}"
    else:
        item["ok"] = False
        item["source_path"] = None
        item["how"] = None
        if item["error"] is None:
            found = re.search(r"^ERROR=(.*)$", report_text, re.MULTILINE)
            item["error"] = found.group(1) if found else "未找到本次生成的 PNG"
    status = {key: item.get(key) for key in ("round", "ok", "source_path", "how", "returncode",
                                            "seconds", "error")}
    _json(run / f"gen_r{number}.status.json", status)
    return item


def generate(args):
    if args.jobs < 1 or args.timeout <= 0:
        raise ValueError("--jobs 与 --timeout 须大于 0")
    command = _codex_command(args.codex_cmd)
    environment = dict(os.environ)
    if args.env_from_ps1:
        environment = _proxy_environment(args.env_from_ps1, environment)
    generated_root = Path(environment.get("CODEX_HOME") or Path.home() / ".codex") / "generated_images"
    model = args.model or environment.get("STYLE_REF_CODEX_MODEL") or "gpt-6-sol"
    runs = [Path(value).expanduser().resolve() for value in args.run_dir]
    items = []
    for run in runs:
        try:
            number = _round_number(run, args.round)
        except ValueError:
            number = args.round or 1
        items.append((run, number))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        invoked = list(pool.map(lambda item: _invoke(item, command, model, args.effort,
                                                      args.timeout, environment), items))
    # 全部子进程结束后再扫描，避免并行调用时误认另一会话的图片。
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(lambda item: _resolve(item, generated_root), invoked))
    print("目录\tok\thow\tlayout_recall\tpass")
    for item in results:
        summary = item.get("score") or {}
        print(f"{item['run'].name}\t{item['ok']}\t{item.get('how')}\t"
              f"{summary.get('structure', {}).get('layout_recall')}\t"
              f"{summary.get('verdict', {}).get('pass')}")
    if not all(item["ok"] for item in results):
        raise RuntimeError("部分目录生成或评分失败；详见各目录的 gen_rN.status.json")


def status(args):
    print("目录\t轮次\t有结果\tlayout_recall\timprovement\tssim\tpass\twarnings")
    for value in args.run_dir:
        run = Path(value).expanduser().resolve()
        suffixes = set()
        for pattern, expression in (("result_r*.png", r"result_r(\d+)\.png"),
                                    ("score_r*.json", r"score_r(\d+)\.json"),
                                    ("gen_r*.status.json", r"gen_r(\d+)\.status\.json")):
            for file in run.glob(pattern):
                match = re.fullmatch(expression, file.name)
                if match:
                    suffixes.add(int(match.group(1)))
        if (run / "result_tone.png").exists() or (run / "score_tone.json").exists():
            suffixes.add("tone")
        for suffix in sorted(suffixes, key=lambda value: (-1 if value == "tone" else value)):
            tag = "tone" if suffix == "tone" else f"r{suffix}"
            score_file = run / f"score_{tag}.json"
            summary = _read_json(score_file) if score_file.is_file() else {}
            structure, style, verdict = (summary.get(key, {}) for key in ("structure", "style", "verdict"))
            print(f"{run.name}\t{tag}\t{(run / f'result_{tag}.png').is_file()}\t"
                  f"{structure.get('layout_recall')}\t{style.get('improvement')}\t"
                  f"{structure.get('ssim')}\t{verdict.get('pass')}\t"
                  f"{len(verdict.get('warnings', []))}")


def finalize(args):
    run = Path(args.run_dir).expanduser().resolve()
    match = re.fullmatch(r"result_(tone|r[1-9]\d*)\.png", Path(args.pick).name)
    if not match or Path(args.pick).name != args.pick:
        raise ValueError("--pick 须为 result_rN.png 或 result_tone.png")
    tag = match.group(1)
    originals = [run / f"result_{tag}.png", run / f"sheet_{tag}.png", run / f"score_{tag}.json"]
    for original in originals:
        if not original.is_file():
            raise FileNotFoundError(original)
    for original, destination in zip(originals, ("result_final.png", "sheet_final.png", "score_final.json")):
        shutil.copyfile(original, run / destination)
    print(run / "result_final.png")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    ready = sub.add_parser("prepare")
    ready.add_argument("--source", required=True)
    ready.add_argument("--reference", required=True)
    ready.add_argument("--out-dir", required=True)
    ready.add_argument("--crop-ref")
    ready.add_argument("--name")
    ready.add_argument("--force", action="store_true")
    ready.set_defaults(func=prepare)
    toned = sub.add_parser("tone")
    toned.add_argument("--run-dir", required=True)
    toned.add_argument("--method", choices=("tonal", "reinhard", "histogram"), default="tonal")
    toned.add_argument("--strength", type=float, default=1.0)
    toned.set_defaults(func=tone)
    generated = sub.add_parser("generate")
    generated.add_argument("--run-dir", nargs="+", required=True)
    generated.add_argument("--round", type=int)
    generated.add_argument("--model")
    generated.add_argument("--effort", default="low")
    generated.add_argument("--codex-cmd", default="codex")
    generated.add_argument("--env-from-ps1")
    generated.add_argument("--jobs", type=int, default=4)
    generated.add_argument("--timeout", type=float, default=900)
    generated.set_defaults(func=generate)
    scored = sub.add_parser("score")
    scored.add_argument("--run-dir", required=True)
    scored.add_argument("--round", type=int)
    scored.add_argument("--tier", choices=("render", "tone"))
    scored.set_defaults(func=score)
    shown = sub.add_parser("status")
    shown.add_argument("--run-dir", nargs="+", required=True)
    shown.set_defaults(func=status)
    final = sub.add_parser("finalize")
    final.add_argument("--run-dir", required=True)
    final.add_argument("--pick", required=True)
    final.set_defaults(func=finalize)
    args = parser.parse_args()
    try:
        args.func(args)
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
