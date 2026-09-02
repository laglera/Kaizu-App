"""Verificación de plausibilidad de la evidencia (PROJECT.md §7, Fase 4, tarea 4).

Ningún test llama a la API de visión: se sustituye el dictamen, igual que el bucket se
sustituye por un diccionario (ADR-008). Lo que se prueba son las cuatro reglas de ADR-026,
que son la razón de que esta función sea aceptable:

1. sin consentimiento no sale ninguna imagen;
2. la IA no rechaza nada — como mucho manda a revisión humana;
3. la evidencia marcada **sigue contando** para el día;
4. un proveedor caído no es un veredicto: se reintenta.
"""

from datetime import date, timedelta

import pytest

from app.db.types import utcnow
from app.models.enums import EvidenceType, LogStatus, ModerationFlag, VeredictoIA
from app.services import plausibilidad, revision_ia
from tests.factories import crear_habito, crear_log


@pytest.fixture(name="dictamen")
def dictamen_fixture(monkeypatch):
    """Sustituye el veredicto del modelo y enciende el backend."""
    estado = {"resultado": plausibilidad.Dictamen(VeredictoIA.PLAUSIBLE, "Coherente")}

    monkeypatch.setattr(plausibilidad, "disponible", lambda: True)
    monkeypatch.setattr(revision_ia.plausibilidad, "disponible", lambda: True)
    monkeypatch.setattr(
        revision_ia.plausibilidad,
        "evaluar",
        lambda imagen, content_type, criterio: estado["resultado"],  # noqa: ARG005
    )
    monkeypatch.setattr(revision_ia.storage, "get_bytes", lambda key: b"jpeg")  # noqa: ARG005
    return estado


def con_foto(session, user, *, fecha=None):  # noqa: ANN001
    habito = crear_habito(session, user, tipo_evidencia=EvidenceType.FOTO, activo=True)
    return crear_log(session, user, habito, fecha_local=fecha or date.today())


def consentir(session, user):  # noqa: ANN001
    user.consent_ia_en = utcnow()
    session.add(user)
    session.commit()


class TestConsentimiento:
    def test_sin_consentimiento_no_se_manda_nada(self, session, user, dictamen):
        """La regla que sostiene todo lo demás: quien no dice nada, no manda nada."""
        con_foto(session, user)

        assert revision_ia.pendientes(session) == []
        assert revision_ia.revisar_pendientes(session) == 0

    def test_con_consentimiento_entra_en_la_cola(self, session, user, dictamen):
        consentir(session, user)
        log = con_foto(session, user)

        assert [p.id for p in revision_ia.pendientes(session)] == [log.id]

    def test_retirarlo_la_saca_de_la_cola(self, session, user, dictamen):
        consentir(session, user)
        con_foto(session, user)
        user.consent_ia_en = None
        session.add(user)
        session.commit()

        assert revision_ia.pendientes(session) == []


class TestDictamen:
    def test_la_plausible_se_anota_y_no_pasa_nada_mas(self, session, user, dictamen):
        """Anotarlo importa: "la miró y le pareció bien" no es "nadie la ha mirado"."""
        consentir(session, user)
        log = con_foto(session, user)

        revision_ia.revisar(session, log)
        session.refresh(log)

        assert log.ia_veredicto is VeredictoIA.PLAUSIBLE
        assert log.estado is LogStatus.APROBADO

    def test_la_dudosa_va_a_revision_humana_y_no_se_rechaza(self, session, user, dictamen):
        consentir(session, user)
        log = con_foto(session, user)
        dictamen["resultado"] = plausibilidad.Dictamen(VeredictoIA.DUDOSA, "Parece una captura")

        revision_ia.revisar(session, log)
        session.refresh(log)

        assert log.estado is LogStatus.EN_REVISION
        assert log.motivo_revision is ModerationFlag.IMPLAUSIBLE
        assert log.estado is not LogStatus.RECHAZADO
        assert log.ia_motivo == "Parece una captura"

    def test_la_dudosa_sigue_contando_para_el_dia(self, session, user, dictamen):
        """El día no se pierde mientras un desconocido decide: se pierde si deciden que sí."""
        consentir(session, user)
        log = con_foto(session, user)
        dictamen["resultado"] = plausibilidad.Dictamen(VeredictoIA.DUDOSA, "Dudosa")

        revision_ia.revisar(session, log)
        session.refresh(log)

        assert log.cuenta_como_cumplido is True
        assert log.xp_otorgado > 0

    def test_el_proveedor_caido_no_es_un_veredicto(self, session, user, dictamen):
        consentir(session, user)
        log = con_foto(session, user)
        dictamen["resultado"] = plausibilidad.Dictamen(VeredictoIA.NO_EVALUADA, None)

        revision_ia.revisar(session, log)
        session.refresh(log)

        assert log.ia_veredicto is VeredictoIA.NO_EVALUADA
        assert log.estado is LogStatus.APROBADO
        # Y sigue en la cola: se reintentará en la siguiente pasada.
        assert [p.id for p in revision_ia.pendientes(session)] == [log.id]

    def test_no_se_revisa_dos_veces(self, session, user, dictamen):
        consentir(session, user)
        log = con_foto(session, user)
        revision_ia.revisar(session, log)

        assert revision_ia.pendientes(session) == []


class TestAlcance:
    def test_solo_el_dia_en_curso(self, session, user, dictamen):
        """Una foto de un día cerrado no se marca: ese día ya contó (ADR-016)."""
        consentir(session, user)
        con_foto(session, user, fecha=date.today() - timedelta(days=3))

        assert revision_ia.pendientes(session) == []

    def test_la_evidencia_de_texto_no_se_mira(self, session, user, dictamen):
        consentir(session, user)
        habito = crear_habito(session, user, tipo_evidencia=EvidenceType.TEXTO, activo=True)
        crear_log(session, user, habito)

        assert revision_ia.pendientes(session) == []

    def test_sin_backend_configurado_no_hace_nada(self, session, user, monkeypatch):
        consentir(session, user)
        con_foto(session, user)
        monkeypatch.setattr(revision_ia.plausibilidad, "disponible", lambda: False)

        assert revision_ia.revisar_pendientes(session) == 0


class TestServicioDeVision:
    def test_sin_clave_el_veredicto_es_no_evaluada(self, monkeypatch):
        """Inerte sin configurar, como Sentry sin DSN."""
        monkeypatch.setattr(plausibilidad.settings, "PLAUSIBILITY_BACKEND", "noop")

        dictamen = plausibilidad.evaluar(b"jpeg", "image/jpeg", "Correr 30 minutos")

        assert dictamen.veredicto is VeredictoIA.NO_EVALUADA

    def test_un_fallo_del_proveedor_no_propaga(self, monkeypatch):
        monkeypatch.setattr(plausibilidad, "disponible", lambda: True)

        def _revienta(*_args, **_kwargs):
            raise RuntimeError("la red")

        monkeypatch.setattr(plausibilidad, "_preguntar", _revienta)

        assert plausibilidad.evaluar(b"x", "image/jpeg", "x").veredicto is VeredictoIA.NO_EVALUADA
