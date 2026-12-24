"""Config em ~/.config/korreio/config.json (chmod 600).

Guarda: host/IP do Kindle (último usado), porta, usuário, destino, senha SSH de
fallback, caminho da biblioteca Calibre e preferências de ação. A chave privada
ed25519 e o helper askpass moram no mesmo diretório.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "korreio"
CONFIG_FILE = CONFIG_DIR / "config.json"
KEY_FILE = CONFIG_DIR / "id_ed25519"


def _calibre_library() -> str:
    """Biblioteca que o próprio Calibre usa. Vazio se ele nunca foi aberto."""
    settings = CONFIG_DIR.parent / "calibre" / "global.py.json"
    try:
        return json.loads(settings.read_text("utf-8")).get("library_path") or ""
    except (OSError, ValueError):
        return ""


@dataclass
class Config:
    connection: str = "usb"               # "usb" ou "ssh"
    kindle_host: str = ""
    kindle_port: int = 22
    kindle_user: str = "root"
    kindle_dir: str = "/mnt/us/books"
    ssh_password: str = "kindle"          # fallback (chave ed25519 é preferida)
    calibre_library: str = field(default_factory=_calibre_library)
    add_to_calibre: bool = True
    send_to_kindle: bool = True

    @property
    def has_library(self) -> bool:
        """O calibredb criaria uma biblioteca nova em qualquer pasta informada."""
        return bool(self.calibre_library) and (
            Path(self.calibre_library) / "metadata.db").is_file()

    @classmethod
    def load(cls) -> "Config":
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text("utf-8"))
                if data.get("kindle_host"):  # já usava Wi-Fi antes de existir a escolha
                    data.setdefault("connection", "ssh")
                known = {f.name for f in fields(cls)}
                return cls(**{k: v for k, v in data.items() if k in known})
            except Exception:
                pass
        return cls()

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        temp = CONFIG_FILE.with_suffix(".tmp")
        temp.unlink(missing_ok=True)
        # Nasce com 600: a senha nunca fica legível para outros usuários.
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with open(fd, "w", encoding="utf-8") as file:
            json.dump(asdict(self), file, indent=2, ensure_ascii=False)
        temp.replace(CONFIG_FILE)  # troca de uma vez: uma queda no meio não apaga a config
