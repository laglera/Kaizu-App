"""Servicios externos de salud y deporte (Fase 4, tarea 2).

Un paquete propio y no un módulo dentro de `services/` porque aquí vive lo único del
backend que habla con una API de terceros: aislarlo es lo que permite probar el resto del
sistema sin red y lo que hace evidente dónde hay que mirar cuando un proveedor cambia su
contrato.

`base.py` define lo que Kaizu necesita de cualquier proveedor —autorizar, refrescar,
listar actividades, desconectar— y `strava.py` es la única implementación que existe hoy.
El porqué de que sea la única está en ADR-024: Apple Health y Google Fit no se pueden leer
desde un servidor web, con o sin ganas de hacerlo.
"""
