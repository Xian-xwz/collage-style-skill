"""一键编排脚本的运行目录、生成回退及交付验收。"""

import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from PIL import Image
import pytest

import style_ref


FAKE = Path(__file__).with_name("fake_codex.py")


def _call(*arguments):
    """直接进入 CLI 入口，保留实际 argparse 与退出码行为。"""
    original = sys.argv
    try:
        sys.argv = ["style_ref.py", *map(str, arguments)]
        return style_ref.main()
    except SystemExit as exc:  # argparse 参数错误以 SystemExit 退出，按退出码处理
        return exc.code if isinstance(exc.code, int) else 1
    finally:
        sys.argv = original


def _images(tmp_path, bright=False):
    y, x = np.mgrid[:48, :64]
    source = np.stack((35 + x * 1.4, 45 + y * 1.7, 60 + x * 0.9 + y * 0.4), axis=-1)
    reference = np.stack((85 + x * 1.2, 100 + y * 1.4, 110 + x * 0.8 + y * 0.3), axis=-1)
    if bright:
        reference += 55
    source_path = tmp_path / "源图.png"
    reference_path = tmp_path / "对标.png"
    Image.fromarray(np.clip(source, 0, 255).astype("uint8")).save(source_path)
    Image.fromarray(np.clip(reference, 0, 255).astype("uint8")).save(reference_path)
    return source_path, reference_path


def _prepared(tmp_path, name="run", bright=False):
    source, reference = _images(tmp_path, bright)
    run = tmp_path / name
    assert _call("prepare", "--source", source, "--reference", reference,
                 "--out-dir", run) == 0
    return run


def _generated(run, monkeypatch, mode="full", extra=(), fake=FAKE):
    monkeypatch.setenv("FAKE_CODEX_MODE", mode)
    (run / "prompt_r1.md").write_text("Use case: style-transfer\nKeep the roof.\n", encoding="utf-8")
    command = f'"{sys.executable}" "{fake}"'
    return _call("generate", "--run-dir", run, "--codex-cmd", command, *extra)


def test_prepare_files_crop_and_card(tmp_path):
    source, reference = _images(tmp_path)
    run = tmp_path / "prepared"
    assert _call("prepare", "--source", source, "--reference", reference,
                 "--out-dir", run, "--crop-ref", "3,4,31,28", "--name", "示例") == 0
    assert (run / "source.png").is_file()
    with Image.open(run / "reference.png") as image:
        assert image.size == (28, 24)
    assert (run / "metrics_source.json").is_file()
    assert (run / "metrics_reference.json").is_file()
    card = json.loads((run / "style_card.json").read_text(encoding="utf-8"))
    assert card["tier"] is None
    assert len(card["measured"]["deltas"]) == 9
    assert all(isinstance(value, (int, float)) for value in card["measured"]["deltas"].values())
    assert isinstance(card["hints"], list)
    assert card["name"] == "示例"


@pytest.mark.parametrize("crop", ["0,0,999,8", "0,0,0,8", "2,3,4", "a,3,4,5", "-1,0,4,5"])
def test_prepare_rejects_invalid_crop(tmp_path, crop):
    source, reference = _images(tmp_path)
    assert _call("prepare", "--source", source, "--reference", reference,
                 "--out-dir", tmp_path / "bad", "--crop-ref", crop) != 0


def test_prepare_rejects_nonempty_without_force(tmp_path):
    source, reference = _images(tmp_path)
    run = tmp_path / "occupied"
    run.mkdir()
    (run / "keep.txt").write_text("保留", encoding="utf-8")
    assert _call("prepare", "--source", source, "--reference", reference,
                 "--out-dir", run) != 0
    assert (run / "keep.txt").read_text(encoding="utf-8") == "保留"


def test_bright_hint(tmp_path):
    run = _prepared(tmp_path, bright=True)
    card = json.loads((run / "style_card.json").read_text(encoding="utf-8"))
    assert any(item["metric"] == "luminance.p50" and "brighter" in item["phrase"]
               for item in card["hints"])


@pytest.mark.parametrize("mode,how", [("full", "reported"), ("dir_only", "session_dir"),
                                       ("error_but_exists", "session_dir"), ("no_path", "scan")])
def test_generate_recovery(tmp_path, monkeypatch, mode, how):
    run = _prepared(tmp_path)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    assert _generated(run, monkeypatch, mode) == 0
    state = json.loads((run / "gen_r1.status.json").read_text(encoding="utf-8"))
    assert state["ok"] is True
    assert state["how"] == how
    assert (run / "result_r1.png").read_bytes() == Path(state["source_path"]).read_bytes()
    assert (run / "score_r1.json").is_file()
    assert (run / "sheet_r1.png").is_file()


def test_generate_nothing_and_old_scan_image(tmp_path, monkeypatch):
    run = _prepared(tmp_path)
    codex_home = tmp_path / "codex home"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    old = codex_home / "generated_images" / "01234567-89ab-4cde-8fab-0123456789ab" / "exec-old.png"
    old.parent.mkdir(parents=True)
    Image.new("RGB", (64, 48), "red").save(old)
    past = time.time() - 30
    os.utime(old, (past, past))
    assert _generated(run, monkeypatch, "nothing") == 1
    state = json.loads((run / "gen_r1.status.json").read_text(encoding="utf-8"))
    assert state["ok"] is False
    assert state["source_path"] is None
    assert not (run / "result_r1.png").exists()


def test_generate_task_text(tmp_path, monkeypatch):
    run = _prepared(tmp_path, "run with space")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    fake_dir = tmp_path / "fake script with space"
    fake_dir.mkdir()
    fake = fake_dir / "fake_codex.py"
    shutil.copyfile(FAKE, fake)
    assert _generated(run, monkeypatch, fake=fake) == 0
    stdin = (run / "fake_stdin.txt").read_text(encoding="utf-8")
    assert stdin == (run / "gen_r1.md").read_text(encoding="utf-8")
    assert (run / "prompt_r1.md").read_text(encoding="utf-8").strip() in stdin
    assert str((run / "source.png").resolve()) in stdin
    assert str((run / "reference.png").resolve()) in stdin
    assert "GENERATED=" in stdin


def test_generate_parallel_full(tmp_path, monkeypatch):
    runs = [_prepared(tmp_path, f"run-{index}") for index in range(3)]
    for run in runs:
        (run / "prompt_r1.md").write_text("One image.\n", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    monkeypatch.setenv("FAKE_CODEX_MODE", "full")
    monkeypatch.setenv("FAKE_CODEX_SLEEP", "4")
    started = time.perf_counter()
    assert _call("generate", "--run-dir", *runs, "--jobs", "3",
                 "--codex-cmd", f'"{sys.executable}" "{FAKE}"') == 0
    elapsed = time.perf_counter() - started
    # 串行至少 12 秒；留 6 秒给整套测试负载下的进程启动开销。
    assert elapsed < 10
    assert all(json.loads((run / "gen_r1.status.json").read_text(encoding="utf-8"))["ok"]
               for run in runs)


def test_generate_parallel_no_path_is_ambiguous(tmp_path, monkeypatch):
    runs = [_prepared(tmp_path, f"run-{index}") for index in range(2)]
    for run in runs:
        (run / "prompt_r1.md").write_text("One image.\n", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    monkeypatch.setenv("FAKE_CODEX_MODE", "no_path")
    assert _call("generate", "--run-dir", *runs, "--jobs", "2",
                 "--codex-cmd", f'"{sys.executable}" "{FAKE}"') == 1
    for run in runs:
        state = json.loads((run / "gen_r1.status.json").read_text(encoding="utf-8"))
        assert state["ok"] is False
        assert "无法唯一确定" in state["error"]


def test_proxy_environment(tmp_path, monkeypatch):
    if not shutil.which("pwsh"):
        pytest.skip("本机未安装 pwsh")
    run = _prepared(tmp_path)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    monkeypatch.setenv("FAKE_ECHO_VAR", "STYLE_REF_TEST_VAR")
    ps1 = tmp_path / "设置 代理.ps1"
    ps1.write_text("$env:STYLE_REF_TEST_VAR='hello'\n", encoding="utf-8")
    assert _generated(run, monkeypatch, extra=("--env-from-ps1", ps1)) == 0
    assert "ECHO=hello" in (run / "gen_r1.out.md").read_text(encoding="utf-8")


def test_tone_status_and_finalize(tmp_path, capsys):
    run = _prepared(tmp_path)
    assert _call("tone", "--run-dir", run) == 0
    for name in ("result_tone.png", "style.cube", "score_tone.json", "sheet_tone.png"):
        assert (run / name).is_file()
    summary = json.loads((run / "score_tone.json").read_text(encoding="utf-8"))
    assert summary["verdict"]["tier"] == "tone"
    assert summary["color"]["hue_shift_deg"] < 2
    assert _call("status", "--run-dir", run) == 0
    assert run.name in capsys.readouterr().out
    assert _call("finalize", "--run-dir", run, "--pick", "result_tone.png") == 0
    for source, final in (("result_tone.png", "result_final.png"),
                          ("sheet_tone.png", "sheet_final.png"),
                          ("score_tone.json", "score_final.json")):
        assert (run / source).read_bytes() == (run / final).read_bytes()
    assert _call("finalize", "--run-dir", run, "--pick", "result_r99.png") != 0


def test_generate_parallel_no_path_recovers_by_session_id(tmp_path, monkeypatch):
    """codex 日志里的 session id 与 generated_images 子目录同名：并行且回报无路径时也能各自认对。"""
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex home"))
    monkeypatch.setenv("FAKE_PRINT_SESSION", "1")
    runs = [_prepared(tmp_path, f"run{index}") for index in range(2)]
    for index, run in enumerate(runs):
        (run / "prompt_r1.md").write_text(f"prompt {index}", encoding="utf-8")
    monkeypatch.setenv("FAKE_CODEX_MODE", "no_path")
    code = _call("generate", "--run-dir", *runs, "--codex-cmd", f'"{sys.executable}" "{FAKE}"', "--jobs", "2")
    assert code == 0
    sources = set()
    for run in runs:
        state = json.loads((run / "gen_r1.status.json").read_text(encoding="utf-8"))
        assert state["ok"] is True and state["how"] == "session_id"
        assert (run / "result_r1.png").read_bytes() == Path(state["source_path"]).read_bytes()
        sources.add(state["source_path"])
    assert len(sources) == 2
