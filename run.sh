#!/usr/bin/env bash
# Roda o KOrreio em modo dev, sem instalar.
set -euo pipefail
# Sem trocar de pasta: `./run.sh livro.epub` precisa achar o arquivo de onde foi chamado.
export KORREIO_SRC="$(cd "$(dirname "$0")" && pwd)/src"
exec python3 -c "import os, sys; sys.path.insert(0, os.environ['KORREIO_SRC']); from korreio.main import main; sys.exit(main())" "$@"
