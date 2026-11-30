#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

case "$OSTYPE" in
    msys*|cygwin*|win32*) venv_python='./.venv/Scripts/python.exe' ;;
    *) venv_python='./.venv/bin/python' ;;
esac

python_ok() {
    "$@" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' >/dev/null 2>&1
}

if [[ -x "$venv_python" ]] && "$venv_python" -c 'pass' >/dev/null 2>&1; then
    base_python=("$venv_python")
elif [[ "$venv_python" == *.exe ]] && python_ok py -3; then
    base_python=(py -3)
elif python_ok python3; then
    base_python=(python3)
elif python_ok python; then
    base_python=(python)
else
    printf '启动失败：没找到 Python 3.11 或以上版本。请先安装 Python。\n' >&2
    exit 1
fi

"${base_python[@]}" -u start.py
if (( $# == 0 )); then
    set -- --open-browser
fi
exec "$venv_python" -u main.py "$@"
