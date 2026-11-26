#!/usr/bin/env python3
"""Mantiene el feed del podcast "Resumen de noticias".

Uso: python3 actualizar_feed.py [carpeta_del_repo]

- Toma los MP3 de episodios/ (nombre: noticias-AAAA-MM-DD.mp3).
- Borra los episodios de más de 72 horas (se quedan los 3 más recientes como máximo).
- Reescribe feed.xml (RSS 2.0 con etiquetas de iTunes) apuntando a raw.githubusercontent.com.
- Si existe episodios/noticias-AAAA-MM-DD.txt, lo usa como descripción del episodio.
"""
import datetime as dt
import email.utils
import html
import os
import re
import subprocess
import sys

USUARIO = "griffaing-debug"
REPO = "resumen-noticias"
RAMA = "main"
BASE = f"https://raw.githubusercontent.com/{USUARIO}/{REPO}/{RAMA}"
TZ = dt.timezone(dt.timedelta(hours=-3))
MAX_EPISODIOS = 3
PATRON = re.compile(r"^noticias-(\d{4})-(\d{2})-(\d{2})\.mp3$")


def duracion(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
        s = int(float(out.stdout.strip()))
        return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"
    except Exception:
        return None


def main():
    raiz = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(__file__))
    carpeta = os.path.join(raiz, "episodios")
    os.makedirs(carpeta, exist_ok=True)

    episodios = []
    for nombre in os.listdir(carpeta):
        m = PATRON.match(nombre)
        if m:
            fecha = dt.datetime(int(m[1]), int(m[2]), int(m[3]), 6, 0, tzinfo=TZ)
            episodios.append((fecha, nombre))
    episodios.sort(reverse=True)

    ahora = dt.datetime.now(TZ)
    conservar, borrar = [], []
    for i, (fecha, nombre) in enumerate(episodios):
        if i < MAX_EPISODIOS and ahora - fecha < dt.timedelta(hours=72):
            conservar.append((fecha, nombre))
        else:
            borrar.append(nombre)
    if not conservar and episodios:  # nunca dejar el feed vacío
        conservar = [episodios[0]]
        borrar = [n for _, n in episodios[1:]]
    for nombre in borrar:
        for ext in (".mp3", ".txt"):
            p = os.path.join(carpeta, nombre[:-4] + ext)
            if os.path.exists(p):
                os.remove(p)
                print("borrado:", os.path.basename(p))

    items = []
    for fecha, nombre in conservar:
        mp3 = os.path.join(carpeta, nombre)
        desc_path = mp3[:-4] + ".txt"
        desc = open(desc_path, encoding="utf-8").read().strip() if os.path.exists(desc_path) else ""
        titulo = f"Noticias del {fecha.strftime('%d/%m/%Y')}"
        dur = duracion(mp3)
        items.append(f"""    <item>
      <title>{html.escape(titulo)}</title>
      <description>{html.escape(desc)}</description>
      <pubDate>{email.utils.format_datetime(fecha)}</pubDate>
      <guid isPermaLink="false">{nombre}</guid>
      <enclosure url="{BASE}/episodios/{nombre}" length="{os.path.getsize(mp3)}" type="audio/mpeg"/>
{f'      <itunes:duration>{dur}</itunes:duration>' + chr(10) if dur else ''}    </item>""")

    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>Resumen de noticias</title>
    <link>https://github.com/{USUARIO}/{REPO}</link>
    <description>Resumen diario de noticias en audio. Cada episodio se borra a las 72 horas.</description>
    <language>es-ar</language>
    <itunes:author>Resumen de noticias</itunes:author>
    <itunes:explicit>false</itunes:explicit>
    <lastBuildDate>{email.utils.format_datetime(ahora)}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""
    with open(os.path.join(raiz, "feed.xml"), "w", encoding="utf-8") as f:
        f.write(feed)
    print("feed.xml con", len(items), "episodio(s)")


if __name__ == "__main__":
    main()
