"""Tratamiento de la evidencia antes de guardarla: huella perceptual, duración y compresión.

Tres cosas que tienen que pasar en la subida y no después:

1. **El pHash** (DECISIONS.md §4.4). La detección de fotos reutilizadas es una función de
   Fase 3, pero el hash se calcula desde Fase 2 porque cuando llegue no habrá histórico
   contra el que comparar si no se guardó entonces. Recalcularlo después es imposible: la
   evidencia se borra a los 90 días.
2. **La duración del vídeo**. El límite de 30 s de §6.2 no se puede comprobar por tamaño:
   un vídeo de dos minutos a baja calidad pesa menos que uno de diez segundos en 4K.
3. **La compresión de la foto**. Sin ella el coste por usuario activo crece sin techo
   justo en las fases donde no hay ingresos.

El vídeo no se transcodifica: eso pide ffmpeg en la imagen y una cola de trabajo, y no
cabe en el MVP. Lo que sí se hace es rechazar el que se pasa de duración, que es lo que
protege el coste.
"""

from __future__ import annotations

import io
import logging
import struct
from typing import BinaryIO

from PIL import Image, ImageOps, UnidentifiedImageError

logger = logging.getLogger(__name__)

# Lado mayor al que se reduce una foto de evidencia. 1600 px sigue permitiendo leer el
# número de una báscula o el título de un libro, que es para lo que sirve la evidencia.
MAX_PHOTO_SIDE = 1600
JPEG_QUALITY = 82

# Pillow abre por defecto imágenes de cualquier tamaño: un PNG de 30.000 × 30.000 píxeles
# ocupa gigabytes al descomprimirse aunque el archivo pese poco (decompression bomb). El
# límite deja pasar cualquier foto de móvil actual y corta el ataque.
Image.MAX_IMAGE_PIXELS = 80_000_000


class MediaInvalidaError(ValueError):
    """El archivo no es lo que dice ser, o no cumple los límites."""


# --- Huella perceptual ---


def phash(datos: bytes) -> str | None:
    """dHash de 64 bits en hexadecimal, o `None` si el archivo no es una imagen legible.

    Se usa dHash (diferencias entre píxeles contiguos) y no un hash criptográfico porque
    la pregunta que hay que responder no es "¿es el mismo archivo?" sino "¿es la misma
    foto?". Recomprimir un JPEG cambia cada byte y no cambia la imagen: un SHA-256 no
    detectaría la reutilización más obvia, que es volver a subir la misma foto desde la
    galería.

    Devolver `None` en lugar de lanzar es deliberado: que no se pueda calcular la huella
    no puede impedir que alguien registre su hábito.
    """
    try:
        with Image.open(io.BytesIO(datos)) as imagen:
            gris = ImageOps.exif_transpose(imagen).convert("L").resize((9, 8), Image.LANCZOS)
            pixeles = list(gris.getdata())
    except (UnidentifiedImageError, OSError, ValueError):
        logger.info("No se pudo calcular el pHash: el archivo no es una imagen legible")
        return None

    bits = 0
    for fila in range(8):
        for columna in range(8):
            izquierda = pixeles[fila * 9 + columna]
            derecha = pixeles[fila * 9 + columna + 1]
            bits = (bits << 1) | int(izquierda > derecha)
    return f"{bits:016x}"


def distancia_hamming(a: str, b: str) -> int:
    """Bits distintos entre dos pHash. 0 = idéntica; por debajo del umbral = la misma foto."""
    return bin(int(a, 16) ^ int(b, 16)).count("1")


# --- Fotos ---


def normalizar_foto(datos: bytes) -> tuple[bytes, str]:
    """Reduce y recomprime a JPEG. Devuelve `(bytes, content_type)`.

    Además de ahorrar almacenamiento, reencodear **borra los metadatos EXIF**, y ahí es
    donde el móvil escribe las coordenadas GPS de dónde se tomó la foto. Guardar la
    ubicación exacta del gimnasio o la casa de alguien junto a una evidencia que su
    compañero puede ver es un dato que nadie ha pedido publicar.

    La orientación EXIF sí se aplica antes de descartarla, o las fotos verticales se
    guardarían tumbadas.
    """
    try:
        with Image.open(io.BytesIO(datos)) as imagen:
            derecha = ImageOps.exif_transpose(imagen)
            if derecha.mode not in ("RGB", "L"):
                derecha = derecha.convert("RGB")
            derecha.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE), Image.LANCZOS)
            salida = io.BytesIO()
            derecha.save(salida, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise MediaInvalidaError("El archivo no es una imagen válida") from exc
    return salida.getvalue(), "image/jpeg"


# --- Vídeo ---


def duracion_mp4(fichero: BinaryIO) -> float | None:
    """Duración en segundos de un MP4/MOV, leyendo la cabecera `mvhd`.

    Se recorren solo las cajas de primer nivel —8 bytes por caja— hasta encontrar `moov`,
    así que da igual que el fichero pese 50 MB o que `moov` esté al final (los vídeos que
    salen de un móvil suelen tenerlo ahí, sin *faststart*). La alternativa sería invocar
    `ffprobe`, y eso significa meter ffmpeg en la imagen de la API para leer un número.

    Devuelve `None` si el contenedor no es ISO-BMFF o la cabecera no aparece: el tamaño
    máximo sigue aplicándose por otro camino, así que un formato exótico no se cuela sin
    ningún límite.
    """
    try:
        fichero.seek(0)
        moov = _buscar_caja(fichero, b"moov", limite=None)
        if moov is None:
            return None
        inicio, tamano = moov
        fichero.seek(inicio)
        mvhd = _buscar_caja(fichero, b"mvhd", limite=inicio + tamano)
        if mvhd is None:
            return None
        fichero.seek(mvhd[0])
        # 40 bytes cubren la variante larga de `mvhd`; la corta necesita 28.
        cabecera = fichero.read(40)
        if len(cabecera) < 28:
            return None
        version = cabecera[8]
        if version == 1:
            if len(cabecera) < 40:
                return None
            escala, duracion = struct.unpack(">IQ", cabecera[28:40])
        else:
            escala, duracion = struct.unpack(">II", cabecera[20:28])
        return duracion / escala if escala else None
    except (OSError, struct.error, ValueError):
        logger.info("No se pudo leer la duración del vídeo")
        return None
    finally:
        fichero.seek(0)


def _buscar_caja(fichero: BinaryIO, nombre: bytes, limite: int | None) -> tuple[int, int] | None:
    """Primera caja ISO-BMFF con ese nombre. Devuelve `(offset de inicio, tamaño total)`."""
    while limite is None or fichero.tell() < limite:
        inicio = fichero.tell()
        cabecera = fichero.read(8)
        if len(cabecera) < 8:
            return None
        tamano = int.from_bytes(cabecera[:4], "big")
        tipo = cabecera[4:8]
        if tamano == 1:  # tamaño extendido de 64 bits
            extendido = fichero.read(8)
            if len(extendido) < 8:
                return None
            tamano = int.from_bytes(extendido, "big")
        elif tamano == 0:  # la caja llega hasta el final del fichero
            fichero.seek(0, io.SEEK_END)
            tamano = fichero.tell() - inicio
        if tamano < 8:
            return None
        if tipo == nombre:
            return inicio, tamano
        # `moov` y `mvhd` son contenedores anidados: hay que entrar, no saltar.
        if tipo in (b"moov", b"trak", b"mdia"):
            fichero.seek(inicio + 8)
        else:
            fichero.seek(inicio + tamano)
    return None
