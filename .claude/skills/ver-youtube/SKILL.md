---
name: ver-youtube
description: Mira videos públicos de YouTube con la API oficial de Gemini y guarda notas de aprendizaje en español, con minutos, en fuentes/[tema]/. Usala cuando el usuario pase uno o más links de YouTube y quiera aprender de ellos, tomar notas, resumir el método que enseñan o juntar material para crear una skill o un agente experto.
---

# ver-youtube

Claude no mira el video: se lo pide a Gemini. El link se pasa a la API oficial
de Gemini (`file_data` con la URL de YouTube) y Gemini mira imagen y audio desde
YouTube. **Nunca descargues el video ni los subtítulos** (yt-dlp, youtube-dl,
youtube-transcript-api, etc.): los términos de YouTube no lo permiten.

## Antes de empezar

1. Necesitás un **tema** (nombre corto de carpeta, p. ej. `copywriting`). Si el
   usuario no lo dio, preguntalo.
2. La clave va en `.env` en la raíz del proyecto: `GEMINI_API_KEY=...`.
   Si falta, pedile al usuario que la saque en https://aistudio.google.com/apikey
   y que **la escriba él en `.env`**. No le pidas que la pegue en el chat. Comprobá
   que `.env` esté en `.gitignore`.
3. Si falta Python 3 o el SDK `google-genai`, explicá el paso y después instalá:
   `python3 -m venv .venv && .venv/bin/pip install google-genai`.

## Cómo correrlo

```bash
.venv/bin/python .claude/skills/ver-youtube/scripts/ver_youtube.py \
  --tema TEMA URL1 [URL2 ...]
```

- `--dry-run` muestra qué haría sin gastar cuota.
- `--force` rehace notas de un video que ya está en la carpeta (por defecto se saltea).
- `--model` o la variable `GEMINI_MODEL` cambian el modelo (por defecto `gemini-flash-latest`).

Cada video queda en `fuentes/<tema>/<titulo-del-video>.md` con link, fecha y
secciones: de qué trata, pasos con minuto, lo que se ve en pantalla, consejos y
advertencias, y lo que no queda claro.

## Después de correrlo

- Leé cada nota y contale al usuario en 2–3 líneas qué aprendió de cada video.
- Si una nota tiene minutos `[¿?]` o secciones vacías, decilo; no inventes.
- Para preguntar por un momento exacto ("¿qué muestra en el 01:15?"), volvé a
  correr con un tema auxiliar o preguntale a Gemini directamente con el mismo
  link; no adivines a partir de las notas.

## Límites que hay que avisar

- Solo videos **públicos** (privados y ocultos fallan).
- Plan gratis: hasta ~8 h de video de YouTube por día; la función está en vista
  previa y Google puede cambiar precio y límites.
- Plan gratis fuera de Europa: Google puede usar lo enviado para mejorar sus
  productos. Solo videos públicos; nunca datos de clientes o del negocio.

## Errores comunes

| Mensaje | Qué hacer |
| --- | --- |
| `Falta GEMINI_API_KEY` | Crear `.env` con la clave (ver arriba) |
| `Falta el SDK oficial` | Instalar `google-genai` en `.venv` |
| 403 / permiso denegado | Video privado/oculto o clave inválida |
| 429 / cuota | Se alcanzó el límite diario; esperar o pasar al plan pago |
| 404 de modelo | Probar `--model gemini-2.5-flash` o el modelo vigente en la doc |

## Siguiente paso

Con 3–5 videos buenos en `fuentes/<tema>/`, usá **skill-creator** para convertir
las notas en una skill (`.claude/skills/<nombre>/SKILL.md`) y, si conviene, un
subagente (`.claude/agents/<nombre>.md`) que la use.
