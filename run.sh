#!/usr/bin/env bash
# Roda o KOrreio em modo dev, sem instalar.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 -c "import sys; sys.path.insert(0, 'src'); from korreio.main import main; sys.exit(main())" "$@"
