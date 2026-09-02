"""Propuestas de la comunidad para el catálogo (PROJECT.md §7, Fase 4, tarea 5).

La propiedad que sostiene el diseño es que **el voto ordena la cola, no decide**: por
muchos apoyos que junte una propuesta, entra al catálogo cuando una persona la aprueba. Lo
demás son los frenos contra el ruido —una abierta por persona, sin duplicados, un voto por
cabeza— y la garantía de que quien propone recibe respuesta.
"""

import pytest

from app.core import game
from app.models.enums import Difficulty, EstadoPropuesta, EvidenceType, HabitCategory
from app.models.habit import HabitTemplate
from app.schemas.propuesta import PropuestaCreate
from app.services import propuestas as propuestas_service
from tests.factories import crear_usuario


def datos(nombre: str = "Tocar la guitarra", **extra) -> PropuestaCreate:
    base = {
        "nombre": nombre,
        "descripcion": "Media hora con la guitarra, escalas incluidas.",
        "categoria": HabitCategory.APRENDIZAJE,
        "criterio_exito": "30 minutos de práctica con el instrumento.",
        "tipo_evidencia": EvidenceType.VIDEO,
        "dificultad": Difficulty.MEDIO,
    }
    return PropuestaCreate(**{**base, **extra})


class TestProponer:
    def test_la_propuesta_nace_con_el_voto_de_su_autor(self, session, user):
        propuesta = propuestas_service.crear(session, user, datos())

        assert propuestas_service.contar_votos(session, propuesta) == 1

    def test_solo_una_abierta_por_persona(self, session, user):
        """El freno más simple contra el ruido: manda la mejor y espera respuesta."""
        propuestas_service.crear(session, user, datos())

        with pytest.raises(Exception, match="esperando respuesta"):
            propuestas_service.crear(session, user, datos("Aprender ajedrez"))

    def test_no_se_puede_proponer_lo_que_ya_esta_en_el_catalogo(self, session, user):
        session.add(
            HabitTemplate(
                slug="leer-20-paginas",
                nombre="Leer 20 páginas",
                descripcion="x",
                categoria=HabitCategory.LECTURA,
                criterio_exito="20 páginas",
                tipo_evidencia=EvidenceType.FOTO,
            )
        )
        session.commit()

        with pytest.raises(Exception, match="ya está en el catálogo"):
            propuestas_service.crear(session, user, datos("leer 20 PÁGINAS"))

    def test_no_se_duplica_una_propuesta_abierta(self, session, user):
        propuestas_service.crear(session, user, datos("Tocar la guitarra"))
        otra_persona = crear_usuario(session)

        with pytest.raises(Exception, match="ya ha propuesto"):
            propuestas_service.crear(session, otra_persona, datos("tocar la guitarra"))

    def test_el_catalogo_no_admite_habitos_sin_evidencia(self):
        """Recomendar un hábito que se marca sin demostrar nada contradice el producto."""
        with pytest.raises(ValueError, match="poder demostrarse"):
            datos(tipo_evidencia=EvidenceType.CHECKBOX)


class TestVotar:
    def test_votar_dos_veces_es_haber_votado_una(self, session, user):
        propuesta = propuestas_service.crear(session, user, datos())
        otra = crear_usuario(session)

        propuestas_service.votar(session, otra, propuesta)
        propuestas_service.votar(session, otra, propuesta)

        assert propuestas_service.contar_votos(session, propuesta) == 2

    def test_se_puede_retirar_el_voto(self, session, user):
        propuesta = propuestas_service.crear(session, user, datos())
        otra = crear_usuario(session)
        propuestas_service.votar(session, otra, propuesta)

        propuestas_service.retirar_voto(session, otra, propuesta)

        assert propuestas_service.contar_votos(session, propuesta) == 1

    def test_las_mas_votadas_van_primero(self, session, user):
        primera = propuestas_service.crear(session, user, datos("Tocar la guitarra"))
        autor_dos = crear_usuario(session)
        segunda = propuestas_service.crear(session, autor_dos, datos("Aprender ajedrez"))
        for _ in range(3):
            propuestas_service.votar(session, crear_usuario(session), segunda)

        orden = [item.propuesta.id for item in propuestas_service.abiertas(session, user)]

        assert orden == [segunda.id, primera.id]

    def test_los_votos_no_aprueban_nada(self, session, user):
        """Ni con el umbral de destacada superado: aprobar es una decisión humana."""
        propuesta = propuestas_service.crear(session, user, datos())
        for _ in range(game.PROPOSAL_VOTOS_DESTACADA + 5):
            propuestas_service.votar(session, crear_usuario(session), propuesta)

        session.refresh(propuesta)
        assert propuesta.estado is EstadoPropuesta.ABIERTA
        assert session.exec(HabitTemplate.__table__.select()).all() == []


class TestResolucion:
    def test_aprobar_crea_la_entrada_del_catalogo(self, session, user):
        admin = crear_usuario(session)
        propuesta = propuestas_service.crear(session, user, datos())

        plantilla = propuestas_service.aprobar(session, admin, propuesta)
        session.refresh(propuesta)

        assert plantilla.nombre == "Tocar la guitarra"
        assert plantilla.slug == "tocar-la-guitarra"
        assert plantilla.votos == 1  # el recuento se congela al entrar
        assert propuesta.estado is EstadoPropuesta.APROBADA
        assert propuesta.template_id == plantilla.id

    def test_el_slug_no_choca_con_el_catalogo(self, session, user):
        session.add(
            HabitTemplate(
                slug="tocar-la-guitarra",
                nombre="Otra cosa",
                descripcion="x",
                categoria=HabitCategory.APRENDIZAJE,
                criterio_exito="x",
                tipo_evidencia=EvidenceType.FOTO,
            )
        )
        session.commit()
        propuesta = propuestas_service.crear(session, user, datos())

        plantilla = propuestas_service.aprobar(session, crear_usuario(session), propuesta)

        assert plantilla.slug == "tocar-la-guitarra-2"

    def test_rechazar_guarda_el_motivo_y_avisa(self, session, user):
        from app.models.notification import Notification

        propuesta = propuestas_service.crear(session, user, datos())

        propuestas_service.rechazar(
            session, crear_usuario(session), propuesta, "Ya hay uno parecido"
        )
        session.refresh(propuesta)

        assert propuesta.estado is EstadoPropuesta.RECHAZADA
        assert propuesta.motivo_resolucion == "Ya hay uno parecido"
        avisos = session.exec(Notification.__table__.select()).all()
        assert len(avisos) == 1

    def test_una_propuesta_resuelta_no_se_resuelve_dos_veces(self, session, user):
        admin = crear_usuario(session)
        propuesta = propuestas_service.crear(session, user, datos())
        propuestas_service.aprobar(session, admin, propuesta)

        with pytest.raises(Exception, match="ya está resuelta"):
            propuestas_service.rechazar(session, admin, propuesta, "tarde")

    def test_resolverla_libera_a_su_autor(self, session, user):
        propuesta = propuestas_service.crear(session, user, datos())
        propuestas_service.rechazar(session, crear_usuario(session), propuesta, "No encaja")

        # Y ya puede volver a proponer, que es lo que "una abierta por persona" significa.
        assert propuestas_service.crear(session, user, datos("Aprender ajedrez")) is not None


class TestEndpoints:
    def test_la_pantalla_funciona_vacia(self, auth_client):
        respuesta = auth_client.get("/api/v1/propuestas")

        assert respuesta.status_code == 200
        assert respuesta.json()["abiertas"] == []
        assert respuesta.json()["puedo_proponer"] is True

    def test_proponer_y_ver_que_ya_no_se_puede_otra_vez(self, auth_client):
        cuerpo = {
            "nombre": "Tocar la guitarra",
            "descripcion": "Media hora con la guitarra, escalas incluidas.",
            "categoria": "aprendizaje",
            "criterio_exito": "30 minutos de práctica con el instrumento.",
            "tipo_evidencia": "video",
        }

        creada = auth_client.post("/api/v1/propuestas", json=cuerpo)
        assert creada.status_code == 201
        assert creada.json()["votos"] == 1

        assert auth_client.get("/api/v1/propuestas").json()["puedo_proponer"] is False

    def test_aprobar_exige_ser_administrador(self, auth_client, session, user):
        propuesta = propuestas_service.crear(session, user, datos())

        respuesta = auth_client.post(f"/api/v1/propuestas/{propuesta.id}/aprobar")

        assert respuesta.status_code == 403
