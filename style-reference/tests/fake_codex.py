"""在测试中模拟 codex exec 写入生成图和回报。"""

import os
from pathlib import Path
import random
import sys
import time
from uuid import uuid4

from PIL import Image


def main():
    args = sys.argv[1:]
    report = Path(args[args.index("-o") + 1])
    run = Path(args[args.index("-C") + 1])
    run.mkdir(parents=True, exist_ok=True)
    (run / "fake_stdin.txt").write_bytes(sys.stdin.buffer.read())
    time.sleep(float(os.environ.get("FAKE_CODEX_SLEEP", "0")))
    mode = os.environ.get("FAKE_CODEX_MODE", "full")
    if mode == "nothing":
        message = "ERROR=boom"
    else:
        session = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "generated_images" / str(uuid4())
        session.mkdir(parents=True, exist_ok=True)
        if os.environ.get("FAKE_PRINT_SESSION"):
            print(f"session id: {session.name}", file=sys.stderr)
        raw_color = os.environ.get("FAKE_CODEX_COLOR")
        color = tuple(int(part) for part in raw_color.split(",")) if raw_color else tuple(
            random.Random(17 + channel).randrange(40, 230) for channel in range(3))
        image = session / f"exec-{uuid4()}.png"
        Image.new("RGB", (64, 48), color).save(image)
        if mode == "full":
            message = f"GENERATED={image}"
        elif mode == "dir_only":
            message = f"GENERATED={session}\\（已生成；工具未返回可读取的完整文件名）"
        elif mode == "error_but_exists":
            message = f"ERROR=EPERM: operation not permitted, scandir '{session}'"
        elif mode == "no_path":
            message = "图像已生成。"
        else:
            raise ValueError(f"未知模拟模式：{mode}")
    echoed = os.environ.get("FAKE_ECHO_VAR")
    if echoed:
        message += f"\nECHO={os.environ.get(echoed, '')}"
    report.write_text(message + "\n", encoding="utf-8")
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
