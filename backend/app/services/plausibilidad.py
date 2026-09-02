"""¿Esta foto es coherente con lo que el hábito dice? (Fase 4, tarea 4).

Lo que ADR-017 dejó "enchufado" en la Fase 2 se conecta aquí, pero a otra cosa distinta de
la que se preveía. Hay dos preguntas que es fácil confundir:

- **¿Esto es contenido que no debería estar aquí?** Moderación clásica. Sigue con el
  backend `noop` de `services/moderation.py`: es una decisión de coste y de proveedor.
- **¿Esta foto demuestra lo que dice demostrar?** Plausibilidad. Es lo que pide la tarea 4
  y lo que hace este módulo, con un modelo de visión.

**Cuatro reglas que no son negociables** (ADR-026):

1. **Sin consentimiento explícito no sale ninguna imagen.** Es un consentimiento aparte
   del de subir evidencia y revocable, porque mandar una foto personal a un tercero es un
   tratamiento distinto de guardarla en un bucket propio (art. 9 RGPD si es dato de salud).
2. **Solo viajan la imagen y el criterio del hábito.** Ni nombre, ni correo, ni id, ni
   racha, ni con quién comparte clan. El modelo no necesita saber de quién es la foto para
   decir si en ella hay unas zapatillas embarradas.
3. **La IA no rechaza nada.** Como mucho marca la evidencia para que la mire una persona,
   y mientras tanto el día sigue contando como cumplido. Un clasificador que quita XP por
   su cuenta convierte cada falso positivo en un usuario que se va.
4. **Ante la duda, plausible.** El prompt lo dice explícitamente. El coste de dejar pasar
   una foto tramposa es una trampa; el de marcar una legítima es que alguien tenga que
   defender ante un desconocido que sí salió a correr.

**Corre en el worker, no en la subida.** Una llamada de visión son segundos, y el bucle
central del producto —hacer la foto y ver la recompensa— no puede esperar a un tercero que
además puede estar caído.
"""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass

from app.core.config import settings
from app.models.enums import VeredictoIA

logger = logging.getLogger(__name__)

# Lo que se le pide al modelo. Corto y explícito: es un juez de plausibilidad, no un
# detective. La instrucción de no describir a las personas no es cosmética — el motivo se
# guarda en la base de datos y lo lee un moderador humano.
INSTRUCCIONES = """Eres un verificador de evidencia de una aplicación de hábitos.

Te doy una foto y el criterio que su autor dice cumplir. Responde si la foto es
**plausible** como prueba de ese criterio.

Reglas:
- Ante la duda, responde que es plausible. Marcar una foto legítima cuesta más que dejar
  pasar una dudosa.
- No juzgues la calidad de la foto, ni la técnica, ni el resultado: solo si es coherente.
- No describas ni identifiques a las personas que aparezcan. No comentes su aspecto.
- Marca como no plausible solo lo que claramente no tiene relación con el criterio: una
  captura de pantalla en lugar de una foto, una imagen de archivo, una foto de otra cosa.
- El motivo tiene que caber en una frase y ser útil para una persona que revisará el caso.
"""

_ESQUEMA = {
    "type": "object",
    "properties": {
        "plausible": {"type": "boolean"},
        "motivo": {"type": "string"},
    },
    "required": ["plausible", "motivo"],
    "additionalProperties": False,
}


@dataclass(frozen=True, slots=True)
class Dictamen:
    veredicto: VeredictoIA
    motivo: str | None


def disponible() -> bool:
    """Si hay backend configurado. Sin él la función no existe, como Sentry sin DSN."""
    return settings.PLAUSIBILITY_BACKEND == "claude" and bool(settings.ANTHROPIC_API_KEY)


def evaluar(imagen: bytes, content_type: str, criterio: str) -> Dictamen:
    """Dictamen sobre una foto. Nunca lanza: un fallo del proveedor no es un veredicto.

    Devolver `NO_EVALUADA` cuando algo va mal es lo que hace que un proveedor caído
    signifique "esta evidencia no se ha revisado" y no "esta evidencia es sospechosa".
    """
    if not disponible():
        return Dictamen(VeredictoIA.NO_EVALUADA, None)

    try:
        return _preguntar(imagen, content_type, criterio)
    except Exception:  # noqa: BLE001
        logger.warning("No se pudo evaluar la plausibilidad", exc_info=True)
        return Dictamen(VeredictoIA.NO_EVALUADA, None)


def _preguntar(imagen: bytes, content_type: str, criterio: str) -> Dictamen:
    # Import diferido: la dependencia solo hace falta cuando el backend está encendido, y
    # así el resto del backend arranca igual sin ella (el mismo patrón que `pywebpush`).
    import anthropic

    cliente = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=30.0)
    respuesta = cliente.messages.create(
        model=settings.PLAUSIBILITY_MODEL,
        # Un veredicto y una frase: no hace falta más, y un tope corto evita que una
        # respuesta larga se cuele en la columna de motivo.
        max_tokens=512,
        system=INSTRUCCIONES,
        # `low`: es una clasificación con una imagen delante, no un problema que requiera
        # deliberación. La respuesta tiene forma fija, garantizada por el esquema.
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": _ESQUEMA}},
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": content_type,
                            "data": base64.standard_b64encode(imagen).decode("ascii"),
                        },
                    },
                    {"type": "text", "text": f"Criterio que dice cumplir: {criterio}"},
                ],
            }
        ],
    )

    # Una negativa del modelo no es un veredicto sobre la foto: es que no ha querido
    # contestar, y eso no puede traducirse en una sospecha sobre quien la subió.
    if respuesta.stop_reason == "refusal":
        logger.info("El modelo declinó evaluar una evidencia")
        return Dictamen(VeredictoIA.NO_EVALUADA, None)

    texto = next((b.text for b in respuesta.content if b.type == "text"), None)
    if not texto:
        return Dictamen(VeredictoIA.NO_EVALUADA, None)

    datos = json.loads(texto)
    motivo = str(datos.get("motivo") or "").strip()[:280] or None
    if datos.get("plausible"):
        return Dictamen(VeredictoIA.PLAUSIBLE, motivo)
    return Dictamen(VeredictoIA.DUDOSA, motivo)
