"""Kindle via SSH: achar na rede, autenticar e enviar.

Tenta a chave ed25519, se houver, e depois a senha. O envio não depende de scp:
`ssh host 'cat > arquivo' < arquivo`. Nomes seguros para FAT32.
"""
from __future__ import annotations

import ipaddress
import re
import shlex
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config as cfgmod
from . import proc
from .config import Config

MAX_NAME = 200  # em bytes; o limite do sistema de arquivos é 255, já com extensão e ".part"


class KindleOffline(proc.ToolError):
    def __init__(self) -> None:
        super().__init__("Kindle offline. Acorde o aparelho e confira o Wi-Fi.")


def sanitize(name: str) -> str:
    name = re.sub(r'[:?*"<>|\\/\x00-\x1f]', "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name.encode()[:MAX_NAME].decode(errors="ignore").strip(" .")


# ----------------------------- rede -----------------------------
def _own_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # não envia nada; só revela a interface de saída
            return s.getsockname()[0]
    except OSError:
        return None


def _port_open(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def is_online(cfg: Config) -> bool:
    return bool(cfg.kindle_host) and _port_open(cfg.kindle_host, cfg.kindle_port, 2.0)


def discover(cfg: Config) -> str | None:
    """Procura na rede local um SSH que aceite nosso acesso e tenha /mnt/us."""
    own = _own_ip()
    if own is None:
        return None
    hosts = [str(h) for h in ipaddress.ip_network(own + "/24", strict=False).hosts()
             if str(h) != own]
    with ThreadPoolExecutor(max_workers=64) as pool:
        opened = pool.map(lambda h: _port_open(h, cfg.kindle_port, 0.8), hosts)
        candidates = [h for h, ok in zip(hosts, opened) if ok]
    for host in candidates:
        try:
            if b"KORREIO_OK" in _ssh(cfg, "test -d /mnt/us && echo KORREIO_OK", host=host,
                                     timeout=12).stdout:
                return host
        except (proc.ToolError, subprocess.TimeoutExpired):
            continue
    return None


# ----------------------------- ssh -----------------------------
def _askpass() -> str:
    """Script que devolve a senha pelo ambiente; ela não fica gravada nele."""
    path = cfgmod.CONFIG_DIR / "askpass.sh"
    cfgmod.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/sh\nprintf "%s\\n" "$KORREIO_SSH_PASSWORD"\n')
    path.chmod(0o700)
    return str(path)


def _ssh(cfg: Config, command: str, *, stdin: bytes = b"", timeout: float = 30,
         host: str | None = None, key_only: bool = False) -> subprocess.CompletedProcess[bytes]:
    options = ["-F", "none", "-o", "StrictHostKeyChecking=no",
               "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
               "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=10",
               "-o", "NumberOfPasswordPrompts=1", "-o", "IdentitiesOnly=yes",
               "-p", str(cfg.kindle_port)]
    methods = []
    if cfgmod.KEY_FILE.exists():
        options += ["-i", str(cfgmod.KEY_FILE)]
        methods.append("publickey")
    if not key_only:
        methods += ["password", "keyboard-interactive"]
    options += ["-o", "PreferredAuthentications=" + ",".join(methods)]
    env = {"SSH_ASKPASS": _askpass(), "SSH_ASKPASS_REQUIRE": "force",
           "KORREIO_SSH_PASSWORD": cfg.ssh_password}
    return proc.run(["ssh", *options, f"{cfg.kindle_user}@{host or cfg.kindle_host}", command],
                    stdin=stdin, timeout=timeout, env=env)


def _run(cfg: Config, command: str, *, stdin: bytes = b"", timeout: float = 30) -> bytes:
    try:
        result = _ssh(cfg, command, stdin=stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise KindleOffline from None
    if result.returncode == 0:
        return result.stdout
    detail = result.stderr.decode("utf-8", "replace").strip()
    if "Permission denied (" in detail:
        raise proc.ToolError("O Kindle recusou a senha. Confira em Configurações.")
    if result.returncode == 255:
        raise KindleOffline
    if "No space left" in detail:
        raise proc.ToolError("O Kindle está sem espaço.")
    raise proc.ToolError("O Kindle não aceitou o arquivo"
                         + (f": {detail.splitlines()[-1]}" if detail else "."))


def _remote(cfg: Config, name: str) -> str:
    return shlex.quote(cfg.kindle_dir.rstrip("/") + "/" + name)


def existing(names: list[str], cfg: Config) -> set[str]:
    """Quais destes arquivos já estão na pasta de livros."""
    tests = "; ".join(f"[ -e {_remote(cfg, n)} ] && echo {i}" for i, n in enumerate(names))
    return {names[int(i)] for i in _run(cfg, f"{tests}; true").split()}


def send(path: Path, cfg: Config) -> None:
    """Envia com nome provisório e só troca pelo definitivo se chegou inteiro."""
    data = path.read_bytes()
    part, final = _remote(cfg, path.name + ".part"), _remote(cfg, path.name)
    folder = shlex.quote(cfg.kindle_dir)
    # Falhou no meio (sem espaço, por exemplo): não deixa o pedaço ocupando o Kindle.
    received = _run(cfg, f"mkdir -p {folder} && cat > {part} && wc -c < {part} "
                         f"|| {{ rm -f {part}; exit 1; }}", stdin=data, timeout=300)
    if received.strip() != str(len(data)).encode():
        _run(cfg, f"rm -f {part}")
        raise proc.ToolError("O arquivo chegou incompleto no Kindle. Tente de novo.")
    _run(cfg, f"mv -f {part} {final} && sync")


# --------------------------- chave SSH ---------------------------
def install_key(cfg: Config) -> None:
    """Gera a chave, se preciso, instala no Kindle e confere se ela funciona."""
    key = cfgmod.KEY_FILE
    if not key.exists():
        cfgmod.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        proc.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "korreio", "-f", str(key)])
    public = shlex.quote(key.with_suffix(".pub").read_text().strip())
    _run(cfg, 'umask 077; mkdir -p "$HOME/.ssh" && cd "$HOME/.ssh" && touch authorized_keys && '
              f"{{ grep -qxF {public} authorized_keys || echo {public} >> authorized_keys; }}")
    if _ssh(cfg, "true", key_only=True).returncode != 0:
        raise proc.ToolError("O Kindle não aceitou a chave. O envio continua usando a senha.")
