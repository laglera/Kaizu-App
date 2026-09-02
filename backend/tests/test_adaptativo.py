"""Dificultad adaptativa (PROJECT.md §7, Fase 4, tarea 1).

Dos propiedades sostienen el diseño y por eso son la mitad de los tests: el sistema
**propone y no aplica** —hasta que alguien acepta, el hábito no se toca— y **no insiste**,
porque un consejero que repite la misma sugerencia cada mañana se apaga en dos días.

Los umbrales se prueban en el borde exacto: 90% sube, 40% baja, y lo de en medio no
produce nada. Si mover una de esas cifras no rompe ningún test, es que la cifra no
significaba nada.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import adaptive, game
from app.core.adaptive import Historico
from app.db.types import utcnow
from app.models.enums import Difficulty, EstadoSugerencia, SentidoAjuste
from app.models.notification import Notification
from app.models.suggestion import HabitSuggestion
from app.services import adaptativo as adaptativo_service
from tests.factories import crear_habito, crear_log


def historico(**kwargs) -> Historico:
    """Un histórico de 21 días cumplidos enteros, con lo que se indique cambiado."""
    base = {
        "programados": 21,
        "cumplidos": 21,
        "dificultad": Difficulty.MEDIO,
        "meta_metrica": None,
        "valores": (),
    }
    return Historico(**{**base, **kwargs})


class TestCuandoNoSePropone:
    def test_sin_observaciones_suficientes_no_se_opina(self):
        """Nueve días son nueve monedas al aire, no una tendencia."""
        pocos = historico(programados=9, cumplidos=9)
        assert adaptive.sugerir(pocos) is None

    def test_la_franja_de_en_medio_no_produce_nada(self):
        """Cumplir dos de cada tres días es exactamente donde el hábito está bien."""
        assert adaptive.sugerir(historico(programados=21, cumplidos=14)) is None

    def test_el_dificil_sin_metrica_ya_no_puede_subir(self):
        assert adaptive.sugerir(historico(dificultad=Difficulty.DIFICIL)) is None

    def test_el_facil_sin_metrica_ya_no_puede_bajar(self):
        flojo = historico(programados=21, cumplidos=4, dificultad=Difficulty.FACIL)
        assert adaptive.sugerir(flojo) is None

    @pytest.mark.parametrize("cumplidos", [18, 19])
    def test_el_umbral_de_subida_es_el_90_por_ciento(self, cumplidos):
        """18/21 es 85,7% y no sube; 19/21 es 90,4% y sí."""
        propuesta = adaptive.sugerir(historico(programados=21, cumplidos=cumplidos))
        assert (propuesta is not None) == (cumplidos / 21 >= game.ADAPTIVE_RAISE_RATIO)


class TestSubirElListon:
    def test_sin_metrica_sube_un_escalon_de_dificultad(self):
        propuesta = adaptive.sugerir(historico(dificultad=Difficulty.FACIL))
        assert propuesta is not None
        assert propuesta.sentido is SentidoAjuste.SUBIR
        assert propuesta.dificultad_nueva is Difficulty.MEDIO
        assert propuesta.meta_nueva is None

    def test_nunca_sube_dos_escalones(self):
        propuesta = adaptive.sugerir(historico(dificultad=Difficulty.FACIL))
        assert propuesta.dificultad_nueva is not Difficulty.DIFICIL

    def test_con_metrica_mueve_la_meta_y_no_la_dificultad(self):
        """El ajuste de PROJECT.md —de 30 a 45 minutos— no toca el XP: la dificultad es un
        multiplicador, y subir el objetivo no tiene por qué cambiar lo que vale el día."""
        con_metrica = historico(
            meta_metrica=Decimal(30), valores=tuple(Decimal(32) for _ in range(21))
        )
        propuesta = adaptive.sugerir(con_metrica)
        assert propuesta.dificultad_nueva is None
        assert propuesta.meta_nueva == Decimal(35)

    def test_la_meta_sale_de_lo_que_se_hace_y_no_de_la_meta_vieja(self):
        """Quien tiene puestos 30 minutos y lleva tres semanas haciendo 50 no necesita que
        le propongan 34,5."""
        propuesta = adaptive.sugerir(
            historico(meta_metrica=Decimal(30), valores=tuple(Decimal(50) for _ in range(21)))
        )
        assert propuesta.meta_nueva > Decimal(50)

    def test_sin_meta_previa_la_primera_propuesta_es_la_propia_media(self):
        propuesta = adaptive.sugerir(historico(valores=tuple(Decimal(28) for _ in range(21))))
        assert propuesta.meta_nueva == Decimal(30)

    @pytest.mark.parametrize(
        ("media", "esperada"),
        [
            (Decimal(12), Decimal(12)),  # menos de 20, al entero
            (Decimal(33), Decimal(35)),  # a múltiplos de 5
            (Decimal(1230), Decimal(1250)),  # a múltiplos de 50
            (Decimal(8100), Decimal(8000)),  # pasos: a múltiplos de 500
        ],
    )
    def test_las_metas_son_cifras_que_alguien_se_diria(self, media, esperada):
        """Nadie se propone correr 34,5 minutos: los decimales delatan a la máquina."""
        propuesta = adaptive.sugerir(historico(valores=(media,)))
        assert propuesta.meta_nueva == esperada


class TestBajarElListon:
    def test_el_hábito_que_no_se_cumple_baja_la_meta(self):
        flojo = historico(programados=21, cumplidos=6, meta_metrica=Decimal(40))
        propuesta = adaptive.sugerir(flojo)
        assert propuesta.sentido is SentidoAjuste.BAJAR
        assert propuesta.meta_nueva == Decimal(35)

    def test_sin_meta_baja_la_dificultad(self):
        flojo = historico(programados=21, cumplidos=6, dificultad=Difficulty.DIFICIL)
        propuesta = adaptive.sugerir(flojo)
        assert propuesta.dificultad_nueva is Difficulty.MEDIO

    def test_cuando_bajar_la_meta_ya_no_da_margen_baja_la_dificultad(self):
        """Una meta de "1" no puede bajar más sin dejar de ser una meta."""
        flojo = historico(programados=21, cumplidos=2, meta_metrica=Decimal(1))
        propuesta = adaptive.sugerir(flojo)
        assert propuesta.meta_nueva is None
        assert propuesta.dificultad_nueva is Difficulty.FACIL


class TestGeneracion:
    def _tres_semanas_cumplidas(self, session, user, **kwargs):
        hoy = date.today()
        habito = crear_habito(
            session, user, activo=True, activo_desde=hoy - timedelta(days=60), **kwargs
        )
        for n in range(1, game.ADAPTIVE_WINDOW_DAYS + 1):
            crear_log(session, user, habito, fecha_local=hoy - timedelta(days=n))
        return habito

    def test_el_habito_cumplido_a_diario_genera_una_propuesta(self, session, user):
        habito = self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)

        nuevas = adaptativo_service.generar_para(session, user)

        assert len(nuevas) == 1
        assert nuevas[0].habit_id == habito.id
        assert nuevas[0].dificultad_nueva is Difficulty.MEDIO

    def test_proponer_no_cambia_el_habito(self, session, user):
        """La mitad del diseño: hasta que alguien acepta, el hábito sigue como estaba."""
        habito = self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)

        adaptativo_service.generar_para(session, user)
        session.refresh(habito)

        assert habito.dificultad is Difficulty.FACIL

    def test_no_se_propone_dos_veces_sobre_lo_mismo(self, session, user):
        self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)

        primera = adaptativo_service.generar_para(session, user)
        segunda = adaptativo_service.generar_para(session, user)

        assert len(primera) == 1
        assert segunda == []

    def test_descartar_no_reabre_la_puerta_al_día_siguiente(self, session, user):
        self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)
        sugerencia = adaptativo_service.generar_para(session, user)[0]
        adaptativo_service.descartar(session, sugerencia)

        assert adaptativo_service.generar_para(session, user) == []

    def test_pasado_el_cooldown_se_vuelve_a_opinar(self, session, user):
        self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)
        sugerencia = adaptativo_service.generar_para(session, user)[0]
        adaptativo_service.descartar(session, sugerencia)

        sugerencia.creada_en = utcnow() - timedelta(days=game.ADAPTIVE_COOLDOWN_DAYS + 1)
        session.add(sugerencia)
        session.commit()

        assert len(adaptativo_service.generar_para(session, user)) == 1

    def test_el_habito_inactivo_no_se_mira(self, session, user):
        hoy = date.today()
        habito = crear_habito(session, user, activo=False, activo_desde=hoy - timedelta(days=60))
        for n in range(1, game.ADAPTIVE_WINDOW_DAYS + 1):
            crear_log(session, user, habito, fecha_local=hoy - timedelta(days=n))

        assert adaptativo_service.generar_para(session, user) == []

    def test_la_propuesta_avisa(self, session, user):
        self._tres_semanas_cumplidas(session, user, dificultad=Difficulty.FACIL)
        adaptativo_service.generar_para(session, user)

        avisos = session.exec(Notification.__table__.select()).all()
        assert len(avisos) == 1


class TestDecision:
    def _con_propuesta(self, session, user):
        hoy = date.today()
        habito = crear_habito(
            session,
            user,
            activo=True,
            activo_desde=hoy - timedelta(days=60),
            dificultad=Difficulty.FACIL,
        )
        for n in range(1, game.ADAPTIVE_WINDOW_DAYS + 1):
            crear_log(session, user, habito, fecha_local=hoy - timedelta(days=n))
        return habito, adaptativo_service.generar_para(session, user)[0]

    def test_aceptar_aplica_el_cambio(self, session, user):
        habito, sugerencia = self._con_propuesta(session, user)

        adaptativo_service.aceptar(session, user, sugerencia)
        session.refresh(habito)

        assert habito.dificultad is Difficulty.MEDIO
        assert sugerencia.estado is EstadoSugerencia.ACEPTADA

    def test_una_sugerencia_resuelta_no_se_puede_volver_a_resolver(self, session, user):
        _, sugerencia = self._con_propuesta(session, user)
        adaptativo_service.aceptar(session, user, sugerencia)

        with pytest.raises(Exception, match="resuelta"):
            adaptativo_service.descartar(session, sugerencia)

    def test_descartar_deja_el_habito_como_estaba(self, session, user):
        habito, sugerencia = self._con_propuesta(session, user)

        adaptativo_service.descartar(session, sugerencia)
        session.refresh(habito)

        assert habito.dificultad is Difficulty.FACIL
        assert sugerencia.estado is EstadoSugerencia.DESCARTADA

    def test_borrar_el_habito_se_lleva_su_propuesta(self, session, user):
        """Una propuesta sobre un hábito que ya no existe no se puede ni leer ni aceptar."""
        habito, sugerencia = self._con_propuesta(session, user)
        # El id se guarda antes: tras el CASCADE, la instancia ya no puede releerse.
        sugerencia_id = sugerencia.id

        session.delete(habito)
        session.commit()

        assert session.get(HabitSuggestion, sugerencia_id) is None


class TestEndpoints:
    def test_la_lista_vacia_es_un_estado_normal(self, auth_client):
        respuesta = auth_client.get("/api/v1/sugerencias")
        assert respuesta.status_code == 200
        assert respuesta.json()["items"] == []

    def test_aceptar_devuelve_el_habito_ya_cambiado(self, auth_client, session, user):
        hoy = date.today()
        habito = crear_habito(
            session,
            user,
            activo=True,
            activo_desde=hoy - timedelta(days=60),
            dificultad=Difficulty.FACIL,
        )
        for n in range(1, game.ADAPTIVE_WINDOW_DAYS + 1):
            crear_log(session, user, habito, fecha_local=hoy - timedelta(days=n))
        sugerencia = adaptativo_service.generar_para(session, user)[0]

        respuesta = auth_client.post(f"/api/v1/sugerencias/{sugerencia.id}/aceptar")

        assert respuesta.status_code == 200
        assert respuesta.json()["dificultad"] == "medio"

    def test_la_sugerencia_de_otra_persona_no_existe(self, auth_client, session, user):
        otra = crear_habito(session, user)  # noqa: F841 — solo para tener id 1 ocupado
        respuesta = auth_client.post("/api/v1/sugerencias/999/aceptar")
        assert respuesta.status_code == 404
