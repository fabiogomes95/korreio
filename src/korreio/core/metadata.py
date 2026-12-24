"""Metadados do arquivo: ler, limpar e gravar.

Leitura do epub: direto do OPF (robusto e independente de idioma).
Escrita: `ebook-meta`. A busca online fica em `search.py`.
"""
from __future__ import annotations

import re
import zipfile
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree as ET

from . import proc
from .models import Metadata

DC = "{http://purl.org/dc/elements/1.1/}"
OPF = "{http://www.idpf.org/2007/opf}"
CN = "{urn:oasis:names:tc:opendocument:xmlns:container}"

# travessões/hífen com espaços ao redor, em ordem de preferência
DASHES = (" — ", " – ", " - ")


# ----------------------------- leitura -----------------------------
def _opf_path(z: zipfile.ZipFile) -> str | None:
    try:
        root = ET.fromstring(z.read("META-INF/container.xml"))
        rf = root.find(f".//{CN}rootfile")
        if rf is not None and rf.get("full-path"):
            return rf.get("full-path")
    except Exception:
        pass
    for n in z.namelist():
        if n.lower().endswith(".opf"):
            return n
    return None


def to_text(html: str) -> str:
    """Sinopse em texto puro: parágrafos viram linhas."""
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d)>", "\n", html)
    text = unescape(re.sub(r"<[^>]+>", "", text))
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def from_opf(xml: bytes) -> Metadata:
    root = ET.fromstring(xml)
    meta = Metadata()
    t = root.find(f".//{DC}title")
    if t is not None and t.text:
        meta.title = t.text.strip()
    # No EPUB 3 o papel (autor, ilustrador, tradutor) vem num <meta refines="#id">.
    roles = {m.get("refines", "").lstrip("#"): (m.text or "").strip()
             for m in root.iter(f"{OPF}meta") if m.get("property") == "role"}
    creators = [c.text.strip() for c in root.findall(f".//{DC}creator")
                if c.text and (c.get(f"{OPF}role") or roles.get(c.get("id", "")) or "aut") == "aut"]
    meta.authors = " & ".join(creators)
    d = root.find(f".//{DC}description")
    if d is not None and d.text:
        meta.comments = to_text(d.text)
    for m in root.iter():
        if not m.tag.endswith("meta"):
            continue
        name, content = m.get("name"), m.get("content")
        if name == "calibre:series" and content:
            meta.series = content.strip()
        elif name == "calibre:series_index" and content:
            meta.series_index = content.strip()
        elif m.text and m.get("property") == "belongs-to-collection":  # EPUB 3
            meta.series = meta.series or m.text.strip()
        elif m.text and m.get("property") == "group-position":
            meta.series_index = meta.series_index or m.text.strip()
    meta.series_index = re.sub(r"\.0+$", "", meta.series_index)
    return meta


def _via_ebook_meta(path: Path) -> Metadata:
    meta = Metadata()
    result = proc.run(["ebook-meta", str(path)])
    if result.returncode != 0:
        return meta
    out = result.stdout.decode("utf-8", "replace")
    for line in out.splitlines():
        key, sep, val = line.partition(":")
        if not sep:
            continue
        key, val = key.strip().lower(), val.strip()
        if key == "title":
            meta.title = val
        elif key in ("author(s)", "authors"):
            meta.authors = re.sub(r"\s*\[.*?\]", "", val).strip()
        elif key == "series":
            m = re.match(r"(.*)\s+#(\S+)", val)
            if m:
                meta.series, meta.series_index = m.group(1).strip(), m.group(2)
            else:
                meta.series = val
        elif key == "comments":
            meta.comments = to_text(val)
    return meta


def read_embedded(path: Path) -> Metadata:
    if path.suffix.lower() == ".epub":
        try:
            with zipfile.ZipFile(path) as z:
                opf = _opf_path(z)
                if opf:
                    return from_opf(z.read(opf))
        except Exception:
            pass
    return _via_ebook_meta(path)


# ----------------------------- limpeza -----------------------------
def clean(meta: Metadata) -> Metadata:
    """Se o autor está vazio e o título tem ' - Autor', separa os dois."""
    title = (meta.title or "").strip()
    authors = (meta.authors or "").strip()
    if not authors and title:
        for d in DASHES:
            if d in title:
                left, right = title.split(d, 1)
                if left.strip() and right.strip():
                    title, authors = left.strip(), right.strip()
                break
    return Metadata(
        title=title, authors=authors, series=meta.series,
        series_index=meta.series_index, comments=meta.comments,
        cover_path=meta.cover_path,
    )


# ----------------------------- escrita -----------------------------
def write(path: Path, meta: Metadata, original: Metadata) -> None:
    """Grava no arquivo. Série e sinopse só são tocadas se mudaram."""
    cmd = ["ebook-meta", str(path), f"--title={meta.title}"]
    if meta.authors:
        cmd.append(f"--authors={meta.authors}")
    if meta.series and (meta.series, meta.series_index) != (original.series, original.series_index):
        cmd += [f"--series={meta.series}", f"--index={_number(meta.series_index)}"]
    if meta.comments and meta.comments != original.comments:
        cmd.append(f"--comments={_to_html(meta.comments)}")
    if meta.cover_path:
        cmd.append(f"--cover={meta.cover_path}")
    if proc.run(cmd).returncode != 0:
        raise proc.ToolError("Não foi possível gravar os metadados no arquivo.")

    # O ebook-meta ignora valores vazios, então apagar é direto no OPF.
    patterns = []
    if original.series and not meta.series:
        patterns += _SERIES_TAGS
    if original.comments and not meta.comments:
        patterns += _COMMENT_TAGS
    if patterns and path.suffix.lower() == ".epub":
        _strip_from_opf(path, patterns)


def _number(index: str) -> str:
    try:
        return str(float(index.replace(",", ".")))
    except ValueError:
        return "1"


def _to_html(text: str) -> str:
    return "".join(f"<p>{escape(p)}</p>" for p in text.splitlines() if p.strip())


_SERIES_TAGS = [
    r'<(?:opf:)?meta\b[^>]*\bname="calibre:series(?:_index)?"[^>]*/>',
    r'<(?:opf:)?meta\b[^>]*\bproperty="(?:belongs-to-collection|collection-type|group-position)"'
    r'[^>]*>.*?</(?:opf:)?meta>',
]
_COMMENT_TAGS = [r"<dc:description\b[^>]*/>", r"<dc:description\b[^>]*>.*?</dc:description>"]


def _strip_from_opf(path: Path, patterns: list[str]) -> None:
    temp = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(temp, "w") as dst:
        opf = _opf_path(src)
        for item in src.infolist():  # preserva a ordem: mimetype vem primeiro, sem compressão
            data = src.read(item)
            if item.filename == opf:
                text = data.decode("utf-8")
                for pattern in patterns:
                    text = re.sub(pattern, "", text, flags=re.S)
                data = text.encode("utf-8")
            dst.writestr(item, data)
    temp.replace(path)
