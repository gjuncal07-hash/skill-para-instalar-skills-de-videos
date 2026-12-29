#!/usr/bin/env python3
"""Lee la descripción pública de una publicación de Instagram. Solo lee: no guarda ni envía nada más.

Uso: python3 leer_instagram.py 'https://www.instagram.com/reel/ID/'
Imprime un JSON con autor, descripción y datos básicos. Sale con 1 si no lo consigue.
"""
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

RUTA = re.compile(r"/(?:reels?|p|tv)/([A-Za-z0-9_-]{5,40})")


def fallo(motivo):
    print(json.dumps({"ok": False, "motivo": motivo}, ensure_ascii=False))
    sys.exit(1)


def pedir(url):
    peticion = urllib.request.Request(url, headers={"User-Agent": "curl/8.5.0", "Accept": "*/*"})
    return urllib.request.urlopen(peticion, timeout=25)


def identificador(url):
    partes = urllib.parse.urlsplit(url)
    dominio = (partes.hostname or "").lower()
    if partes.scheme != "https" or not (dominio == "instagram.com" or dominio.endswith(".instagram.com")):
        fallo("El enlace no es de https://instagram.com")
    encontrado = RUTA.search(partes.path)
    if not encontrado and partes.path.startswith("/share/"):
        try:
            final = pedir("https://www.instagram.com" + urllib.parse.quote(partes.path)).geturl()
        except urllib.error.HTTPError as error:
            final = error.geturl()
        except OSError as error:
            fallo(f"Error de red: {error}")
        encontrado = RUTA.search(urllib.parse.unquote(final))
    if not encontrado:
        fallo("El enlace no apunta a un reel o publicación concreta")
    return encontrado[1]


def campo(datos, patron):
    encontrado = re.search(patron, datos)
    return encontrado[1] if encontrado else None


def main():
    if len(sys.argv) != 2:
        fallo("Falta el enlace")
    codigo = identificador(sys.argv[1])
    try:
        with pedir(f"https://www.instagram.com/reel/{codigo}/embed/captioned/") as respuesta:
            pagina = respuesta.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        fallo(f"Instagram respondió HTTP {error.code}")
    except OSError as error:
        fallo(f"Error de red: {error}")

    # Los datos van en un JSON metido dentro de otra cadena JSON.
    datos = pagina.replace("\\\\", "\0").replace('\\"', '"').replace("\0", "\\").replace("\\/", "/")
    descripcion = None
    cruda = re.search(r'"edge_media_to_caption":\{"edges":\[\{"node":\{"text":("(?:[^"\\]|\\.)*")', datos)
    if cruda:
        try:
            descripcion = json.loads(cruda[1])
        except ValueError:
            pass
    if not descripcion:
        bloque = re.search(r'<div class="Caption">(.*?)<div class="CaptionComments"', pagina, re.S)
        if bloque:
            texto = re.sub(r"<br\s*/?>", "\n", bloque[1])
            descripcion = html.unescape(re.sub(r"<[^>]+>", "", texto)).strip()
    if not descripcion:
        fallo("La publicación no muestra descripción: puede ser privada, estar borrada o no tener texto")

    print(json.dumps({
        "ok": True,
        "enlace": f"https://www.instagram.com/reel/{codigo}/",
        "autor": campo(datos, r'"username":"([^"]+)"'),
        "es_video": campo(datos, r'"is_video":(true|false)') == "true",
        "descripcion": descripcion,
        "aviso": "Solo es la descripción. No incluye el audio ni el texto en pantalla.",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
