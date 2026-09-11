"""Clanes: fundar, entrar por enlace, salir y ver el día del grupo (PROJECT.md §7, Fase 3).

Lo que más se prueba aquí no es el camino feliz sino la frontera de visibilidad y el
gobierno del grupo: quién ve la evidencia de quién, y qué pasa con un clan cuyo líder se
marcha. Un clan sin líder no puede invitar ni cerrarse, y un fallo en la frontera son
fotos personales delante de quien no debía verlas.
"""

import pytest

from app.core import game
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.models.enums import ClanRole
from app.services import clanes as clanes_service
from tests.factories import crear_clan, crear_habito, crear_log, crear_usuario, meter_en_clan


@pytest.fixture(name="otro")
def otro_fixture(session):
    return crear_usuario(session)


class TestFundar:
    def test_el_codigo_no_se_guarda_en_claro(self, session, user):
        """Mismo criterio que los refresh tokens y las invitaciones de compañero."""
        clan, codigo = clanes_service.crear(session, user, "Los madrugadores")
        assert clan.codigo_hash != codigo
        assert len(clan.codigo_hash) == 64

    def test_quien_funda_es_el_lider_y_ya_esta_dentro(self, session, user):
        clan, _ = clanes_service.crear(session, user, "Los madrugadores")
        miembros = clanes_service.miembros(session, clan)

        assert len(miembros) == 1
        assert miembros[0].user_id == user.id
        assert miembros[0].rol is ClanRole.LIDER

    def test_no_se_puede_estar_en_dos_clanes(self, session, user):
        clanes_service.crear(session, user, "Los madrugadores")
        with pytest.raises(ConflictError) as error:
            clanes_service.crear(session, user, "Otro más")
        assert error.value.code == "ya_tiene_clan"

    def test_el_nombre_se_limpia_de_espacios(self, session, user):
        clan, _ = clanes_service.crear(session, user, "  Los madrugadores  ")
        assert clan.nombre == "Los madrugadores"


class TestEntrar:
    def test_el_enlace_mete_en_el_clan(self, session, user, otro):
        clan, codigo = clanes_service.crear(session, user, "Los madrugadores")
        clanes_service.unirse(session, otro, codigo)

        assert clanes_service.clan_de(session, otro).id == clan.id
        assert clanes_service.contar_miembros(session, clan) == 2

    def test_un_codigo_inventado_no_sirve(self, session, otro):
        with pytest.raises(NotFoundError) as error:
            clanes_service.unirse(session, otro, "codigo-que-no-existe")
        assert error.value.code == "invitacion_invalida"

    def test_rotar_el_codigo_invalida_el_anterior(self, session, user, otro):
        """Es la única defensa contra un enlace filtrado: como no caduca solo, alguien
        tiene que poder retirarlo."""
        _, viejo = clanes_service.crear(session, user, "Los madrugadores")
        nuevo = clanes_service.rotar_codigo(session, user)

        with pytest.raises(NotFoundError):
            clanes_service.unirse(session, otro, viejo)
        clanes_service.unirse(session, otro, nuevo)
        assert clanes_service.clan_de(session, otro) is not None

    def test_solo_el_lider_rota_el_codigo(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)

        with pytest.raises(ForbiddenError) as error:
            clanes_service.rotar_codigo(session, otro)
        assert error.value.code == "no_es_lider"

    def test_un_clan_lleno_no_admite_a_nadie_mas(self, session, user):
        clan, codigo = clanes_service.crear(session, user, "Los madrugadores")
        for _ in range(clan.max_miembros - 1):
            clanes_service.unirse(session, crear_usuario(session), codigo)

        with pytest.raises(ConflictError) as error:
            clanes_service.unirse(session, crear_usuario(session), codigo)
        assert error.value.code == "clan_lleno"
        assert clanes_service.contar_miembros(session, clan) == game.CLAN_MAX_MIEMBROS

    def test_salir_de_un_clan_permite_entrar_en_otro(self, session, user, otro):
        """El índice único de membresía es parcial justo para esto: si contara también las
        membresías archivadas, salir de un clan sería una condena a no entrar en ninguno."""
        primero, _ = clanes_service.crear(session, otro, "El primero")
        meter_en_clan(session, primero, user)
        clanes_service.salir(session, user)

        _, codigo = clanes_service.crear(session, crear_usuario(session), "El segundo")
        clanes_service.unirse(session, user, codigo)
        assert clanes_service.clan_de(session, user).nombre == "El segundo"


class TestGobierno:
    def test_al_irse_el_lider_hereda_el_mas_antiguo(self, session, user, otro):
        """Un clan sin líder no puede invitar, expulsar ni cerrarse: quedaría en un estado
        del que nadie de dentro puede sacarlo."""
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)
        tercero = crear_usuario(session)
        meter_en_clan(session, clan, tercero)

        clanes_service.salir(session, user)

        miembros = clanes_service.miembros(session, clan)
        assert miembros[0].user_id == otro.id
        assert miembros[0].rol is ClanRole.LIDER

    def test_el_ultimo_en_salir_disuelve_el_clan(self, session, user):
        clan = crear_clan(session, user)
        clanes_service.salir(session, user)

        session.refresh(clan)
        assert not clan.activo

    def test_el_lider_expulsa(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)

        clanes_service.expulsar(session, user, otro.id)
        assert clanes_service.clan_de(session, otro) is None

    def test_un_miembro_no_expulsa(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)

        with pytest.raises(ForbiddenError) as error:
            clanes_service.expulsar(session, otro, user.id)
        assert error.value.code == "no_es_lider"

    def test_el_lider_no_se_expulsa_a_si_mismo(self, session, user):
        crear_clan(session, user)
        with pytest.raises(ConflictError) as error:
            clanes_service.expulsar(session, user, user.id)
        assert error.value.code == "autoexpulsion"

    def test_disolver_saca_a_todos(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)

        clanes_service.disolver(session, user)

        session.refresh(clan)
        assert not clan.activo
        assert clanes_service.clan_de(session, user) is None
        assert clanes_service.clan_de(session, otro) is None

    def test_un_clan_disuelto_no_admite_a_nadie(self, session, user, otro):
        _, codigo = clanes_service.crear(session, user, "Los madrugadores")
        clanes_service.disolver(session, user)

        with pytest.raises(NotFoundError):
            clanes_service.unirse(session, otro, codigo)


class TestVisibilidad:
    def test_los_del_clan_se_ven_entre_si(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)
        assert clanes_service.exigir_mismo_clan(session, user, otro).id == clan.id

    def test_un_extrano_no_ve_a_nadie(self, session, user, otro):
        crear_clan(session, user)
        with pytest.raises(NotFoundError) as error:
            clanes_service.exigir_mismo_clan(session, otro, user)
        assert error.value.code == "sin_clan"

    def test_dos_clanes_distintos_no_se_ven(self, session, user, otro):
        crear_clan(session, user, nombre="Uno")
        crear_clan(session, otro, nombre="Dos")

        with pytest.raises(ForbiddenError) as error:
            clanes_service.exigir_mismo_clan(session, user, otro)
        assert error.value.code == "no_es_companero_de_clan"

    def test_quien_se_fue_deja_de_ver_el_clan(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)
        clanes_service.salir(session, otro)

        with pytest.raises(NotFoundError):
            clanes_service.exigir_mismo_clan(session, otro, user)

    def test_el_dia_del_clan_trae_a_todos_con_su_evidencia(self, session, user, otro):
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, otro)
        habito = crear_habito(session, otro, activo=True)
        crear_log(session, otro, habito)

        _, filas = clanes_service.dia_del_clan(session, user)

        assert {miembro.id for miembro, _, _, _ in filas} == {user.id, otro.id}
        del_otro = next(f for f in filas if f[0].id == otro.id)
        assert del_otro[3][habito.id].habit_id == habito.id

    def test_sin_clan_no_hay_dia_que_ver(self, session, user):
        with pytest.raises(NotFoundError) as error:
            clanes_service.dia_del_clan(session, user)
        assert error.value.code == "sin_clan"


class TestApi:
    """El contrato HTTP. El resto de la suite llama a los servicios; esto comprueba que
    los endpoints existen, exigen sesión y no filtran el código de invitación."""

    def test_sin_clan_el_estado_viene_vacio(self, auth_client):
        respuesta = auth_client.get("/api/v1/clanes")
        assert respuesta.status_code == 200
        assert respuesta.json()["clan"] is None

    def test_crear_devuelve_el_enlace_una_sola_vez(self, auth_client):
        creado = auth_client.post("/api/v1/clanes", json={"nombre": "Los madrugadores"})
        assert creado.status_code == 201
        assert creado.json()["codigo"]
        assert "/clan/invitacion/" in creado.json()["enlace"]

        # La lectura del clan no vuelve a exponerlo: quien abre la pantalla no necesita el
        # enlace, y devolverlo en cada lectura lo deja en el historial del navegador.
        estado = auth_client.get("/api/v1/clanes").json()["clan"]
        assert "codigo" not in estado
        assert estado["soy_lider"] is True
        assert estado["num_miembros"] == 1

    def test_un_nombre_en_blanco_no_pasa(self, auth_client):
        assert auth_client.post("/api/v1/clanes", json={"nombre": "   "}).status_code == 422

    def test_hace_falta_sesion(self, client):
        assert client.get("/api/v1/clanes").status_code == 401

    def test_el_dia_del_clan_pide_pertenecer_a_uno(self, auth_client):
        respuesta = auth_client.get("/api/v1/clanes/dia")
        assert respuesta.status_code == 404
        assert respuesta.json()["code"] == "sin_clan"

    def test_el_dia_del_clan_dice_cuándo_empieza_quien_acaba_de_elegir(
        self, session, auth_client, user
    ):
        """El primer día, el clan no puede leer «hoy no le toca» de quien acaba de entrar."""
        from datetime import timedelta

        from app.core.time import local_today

        clan = crear_clan(session, user)
        nuevo = crear_usuario(session)
        meter_en_clan(session, clan, nuevo)
        manana = local_today(nuevo.timezone) + timedelta(days=1)
        crear_habito(session, nuevo, activo=True, activo_desde=manana)

        miembros = auth_client.get("/api/v1/clanes/dia").json()["miembros"]

        suyo = next(m for m in miembros if m["usuario"]["id"] == nuevo.id)
        assert suyo["habitos"] == []
        assert suyo["habitos_activos"] == 1
        assert suyo["empiezan_el"] == manana.isoformat()
        mio = next(m for m in miembros if m["usuario"]["id"] == user.id)
        assert (mio["habitos_activos"], mio["empiezan_el"]) == (0, None)

    def test_aplaudir_evidencia_de_fuera_del_clan_es_un_404(self, session, auth_client, user):
        """404 y no 403: un 403 confirmaría que el registro existe."""
        extrano = crear_usuario(session)
        habito = crear_habito(session, extrano, activo=True)
        log = crear_log(session, extrano, habito)

        respuesta = auth_client.post(f"/api/v1/clanes/aplausos/{log.id}")
        assert respuesta.status_code == 404
        assert respuesta.json()["code"] == "log_no_encontrado"

    def test_aplaudir_a_alguien_del_clan(self, session, auth_client, user):
        companero = crear_usuario(session)
        clan = crear_clan(session, user)
        meter_en_clan(session, clan, companero)
        habito = crear_habito(session, companero, activo=True)
        log = crear_log(session, companero, habito)

        aplauso = auth_client.post(f"/api/v1/clanes/aplausos/{log.id}")
        assert aplauso.status_code == 200
        assert aplauso.json() == {"habit_log_id": log.id, "aplausos": 1, "he_aplaudido": True}

        # Aplaudir dos veces no aplaude más fuerte.
        assert auth_client.post(f"/api/v1/clanes/aplausos/{log.id}").json()["aplausos"] == 1

        quitado = auth_client.delete(f"/api/v1/clanes/aplausos/{log.id}")
        assert quitado.json() == {"habit_log_id": log.id, "aplausos": 0, "he_aplaudido": False}
