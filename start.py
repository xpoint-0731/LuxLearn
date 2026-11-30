"""检查启动环境。Windows 和 Linux/macOS 共用，不需要第三方包。"""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MIN_VERSION = (3, 11)
CHECK_VERSION = f"import sys; raise SystemExit(sys.version_info < {MIN_VERSION!r})"


def run(*args, quiet=False):
    options = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL} if quiet else {}
    return subprocess.run(args, cwd=ROOT, **options).returncode == 0


def prepare():
    if not (ROOT / "requirements.txt").is_file() or not (ROOT / "main.py").is_file():
        raise RuntimeError("请把启动脚本放在项目根目录。")
    if not ENV.exists() and not ENV.is_symlink():
        if sys.version_info < MIN_VERSION:
            raise RuntimeError("请先安装 Python 3.11 或以上版本，再运行启动脚本。")
        print("正在创建虚拟环境 .venv…", flush=True)
        if not run(sys.executable, "-m", "venv", ENV):
            raise RuntimeError("创建 .venv 失败。Ubuntu/Debian 请确认已安装与 Python 版本对应的 venv 软件包。")
    if not PYTHON.is_file() or not run(PYTHON, "-c", CHECK_VERSION, quiet=True):
        raise RuntimeError("现有 .venv 无法运行，或 Python 版本低于 3.11。请先将 .venv 改名备份，再运行启动脚本。")

    pip = (PYTHON, "-m", "pip", "--disable-pip-version-check")
    if not run(*pip, "--version", quiet=True):
        if not run(PYTHON, "-m", "ensurepip", "--upgrade"):
            raise RuntimeError("无法为 .venv 安装 pip。")

    # 离线检查现有版本。依赖齐全时，不访问软件源。
    versions_ok = run(*pip, "install", "--dry-run", "--no-index", "-r", "requirements.txt", quiet=True)
    if versions_ok and run(*pip, "check", quiet=True):
        print("依赖检查通过，跳过下载。", flush=True)
        return
    print("当前依赖不齐或版本不符，正在安装 requirements.txt…", flush=True)
    if not run(*pip, "install", "-r", "requirements.txt"):
        raise RuntimeError("依赖安装失败，请检查上面的 pip 报错。")
    if not run(*pip, "check"):
        raise RuntimeError("依赖仍有冲突，请检查上面的 pip 报错。")


if __name__ == "__main__":
    try:
        prepare()
    except (OSError, RuntimeError) as exc:
        print(f"启动失败：{exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
