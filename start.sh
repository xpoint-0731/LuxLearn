#!/usr/bin/env bash
set -euo pipefail

# 无论从哪里运行，都先进入脚本所在的项目目录。
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

fail() {
    printf '启动失败：%s\n' "$*" >&2
    exit 1
}

[[ -f requirements.txt && -f main.py ]] || fail '请把启动脚本放在项目根目录。'

# Windows 和 Linux/macOS 的虚拟环境目录结构不同。
case "$OSTYPE" in
    msys*|cygwin*|win32*) venv_python='./.venv/Scripts/python.exe' ;;
    *) venv_python='./.venv/bin/python' ;;
esac

python_ok() {
    "$@" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' >/dev/null 2>&1
}

if [[ ! -e .venv && ! -L .venv ]]; then
    if [[ "$venv_python" == *.exe ]] && command -v py >/dev/null && python_ok py -3; then
        base_python=(py -3)
    elif command -v python3 >/dev/null && python_ok python3; then
        base_python=(python3)
    elif command -v python >/dev/null && python_ok python; then
        base_python=(python)
    else
        fail '没找到 Python 3.11 或以上版本。请先安装 Python，再打开新的终端重试。'
    fi

    printf '正在创建虚拟环境 .venv…\n'
    "${base_python[@]}" -m venv .venv || fail '创建 .venv 失败。请看上面的报错；Ubuntu/Debian 上请确认已安装与 Python 版本对应的 venv 软件包。'
fi

if ! python_ok "$venv_python"; then
    fail '现有 .venv 无法运行，或 Python 版本低于 3.11。请先把 .venv 改名备份，再运行脚本重建。'
fi

if ! "$venv_python" -m pip --version >/dev/null 2>&1; then
    printf '正在为 .venv 安装 pip…\n'
    "$venv_python" -m ensurepip --upgrade || fail '无法为 .venv 安装 pip，请检查上面的报错。'
fi

# 先离线验证 requirements.txt，只有缺包、版本不符或依赖冲突时才安装。
pip_cmd=("$venv_python" -m pip --disable-pip-version-check)
if ! "${pip_cmd[@]}" install --dry-run --no-index -r requirements.txt >/dev/null 2>&1 ||
   ! "${pip_cmd[@]}" check >/dev/null 2>&1; then
    printf '当前依赖不齐或版本不符，正在安装 requirements.txt…\n'
    "${pip_cmd[@]}" install -r requirements.txt || fail '依赖安装失败。请检查上面的 pip 报错，处理后重新运行脚本。'
    "${pip_cmd[@]}" check || fail '依赖仍有冲突，请检查上面的 pip 报错。'
else
    printf '依赖检查通过，跳过下载。\n'
fi

# 双击或无参数运行时自动打开浏览器。部署时可传入 --no-open。
if (( $# == 0 )); then
    set -- --open-browser
fi
printf '知光正在启动，访问地址以服务日志为准。\n'
exec "$venv_python" -u main.py "$@"
