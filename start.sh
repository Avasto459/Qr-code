#!/bin/sh
cd "$(dirname "$0")"
# Frontend-ро ҳатман аз манбаъ соз: bundle-и кӯҳна метавонад тағйиротро нишон надиҳад.
if command -v npm >/dev/null 2>&1; then
  if [ ! -x frontend/node_modules/.bin/esbuild ]; then
    echo "Вобастагиҳои интерфейс насб мешаванд..."
    npm install --prefix frontend || exit 1
  fi
  echo "Интерфейси нав сохта мешавад..."
  npm run build --prefix frontend || exit 1
fi
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -r requirements.txt && exec .venv/bin/python run.py
