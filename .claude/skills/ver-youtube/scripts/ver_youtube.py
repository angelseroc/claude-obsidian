#!/usr/bin/env python3
"""Pide a Gemini que mire videos públicos de YouTube y guarda notas de aprendizaje.

Usa la función oficial de video de la API de Gemini: el link se pasa como
file_data y Gemini lo mira desde YouTube. Nada se descarga.

Uso:
    python ver_youtube.py --tema copywriting URL [URL ...]
    python ver_youtube.py --tema copywriting --dry-run URL
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "gemini-flash-latest"

PROMPT = """Mirá este video completo (imagen y audio) y escribí notas de aprendizaje en español.
No transcribas palabra por palabra: resumí y ordená lo que enseña.
El tema de estudio es: {tema}.

Usá exactamente este formato Markdown:

# <título del video>

## De qué trata
2 a 4 frases.

## Pasos o método
Lista numerada. Cada paso empieza con su minuto entre corchetes, por ejemplo [03:15].

## Lo que se ve en pantalla
Solo lo que importa: herramientas, configuraciones, ejemplos. Con su minuto [MM:SS].

## Consejos y advertencias
Lista con minuto [MM:SS].

## Lo que no queda claro
Dudas, saltos o afirmaciones sin justificar. Si no hay, escribí "Nada relevante".

Reglas: no inventes minutos ni datos que no estén en el video; si no estás seguro de un minuto, escribí [¿?].
"""

YOUTUBE_ID = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})")


def video_id(url: str) -> str:
    match = YOUTUBE_ID.search(url)
    if not match:
        raise ValueError(f"No parece un link de YouTube: {url}")
    return match.group(1)


def canonical_url(url: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id(url)}"


def slugify(text: str, limit: int = 80) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:limit].rstrip("-") or "video"


def oembed_title(url: str) -> str | None:
    """Título público vía oEmbed de YouTube (solo metadatos, no baja el video)."""
    query = urllib.parse.urlencode({"url": url, "format": "json"})
    try:
        with urllib.request.urlopen(f"https://www.youtube.com/oembed?{query}", timeout=10) as resp:
            return json.load(resp).get("title")
    except Exception:
        return None


def heading_title(notes: str) -> str | None:
    for line in notes.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def load_api_key(project_root: Path) -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        env_file = project_root / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                name, sep, value = line.partition("=")
                if sep and name.strip() == "GEMINI_API_KEY":
                    key = value.strip().strip("'\"")
    if not key:
        sys.exit(
            "Falta GEMINI_API_KEY. Creá un archivo .env en la raíz del proyecto con la línea\n"
            "GEMINI_API_KEY=tu-clave  (sacala gratis en https://aistudio.google.com/apikey)"
        )
    return key


def ask_gemini(url: str, tema: str, model: str, api_key: str) -> str:
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        sys.exit("Falta el SDK oficial. Instalalo con: pip install google-genai")

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=types.Content(
            parts=[
                types.Part(file_data=types.FileData(file_uri=url)),
                types.Part(text=PROMPT.format(tema=tema)),
            ]
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini no devolvió texto (¿el video es privado u oculto?)")
    return response.text.strip()


def render_note(url: str, tema: str, title: str, notes: str, model: str) -> str:
    today = dt.date.today().isoformat()
    body = notes
    if heading_title(notes):
        body = "\n".join(notes.splitlines()[1:]).lstrip("\n")
    safe_title = title.replace('"', "'")
    return (
        "---\n"
        f'title: "{safe_title}"\n'
        f"source: {url}\n"
        f"tema: {tema}\n"
        f"fecha: {today}\n"
        f"modelo: {model}\n"
        "---\n\n"
        f"# {title}\n\n"
        f"Link: {url}\n"
        f"Fecha: {today}\n\n"
        f"{body}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("urls", nargs="+", help="Links públicos de YouTube")
    parser.add_argument("--tema", required=True, help="Carpeta del tema dentro de fuentes/")
    parser.add_argument("--root", default=".", help="Raíz del proyecto (donde están .env y fuentes/)")
    parser.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    parser.add_argument("--force", action="store_true", help="Sobrescribir notas existentes")
    parser.add_argument("--dry-run", action="store_true", help="Mostrar qué haría sin llamar a Gemini")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    out_dir = root / "fuentes" / slugify(args.tema)
    api_key = None if args.dry_run else load_api_key(root)
    failures = 0

    for raw in args.urls:
        try:
            url = canonical_url(raw)
        except ValueError as exc:
            print(f"✗ {exc}", file=sys.stderr)
            failures += 1
            continue

        existing = sorted(out_dir.glob("*.md")) if out_dir.is_dir() else []
        if not args.force and any(f"source: {url}" in p.read_text(encoding="utf-8") for p in existing):
            print(f"= Ya hay notas de {url} en {out_dir}; usá --force para rehacerlas")
            continue

        if args.dry_run:
            print(f"· {url} → {out_dir}/<titulo>.md (modelo {args.model})")
            continue

        try:
            notes = ask_gemini(url, args.tema, args.model, api_key)
        except Exception as exc:  # errores de red, cuota o video no disponible
            print(f"✗ {url}: {exc}", file=sys.stderr)
            failures += 1
            continue

        title = oembed_title(url) or heading_title(notes) or video_id(url)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{slugify(title)}.md"
        if path.exists() and not args.force:
            path = out_dir / f"{slugify(title)}-{video_id(url)}.md"
        path.write_text(render_note(url, args.tema, title, notes, args.model), encoding="utf-8")
        print(f"✓ {url} → {path.relative_to(root)}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
