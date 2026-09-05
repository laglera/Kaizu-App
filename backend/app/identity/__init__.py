"""Proveedores de identidad de terceros.

Distinto de `app/integrations/`, que lee *datos* de otro servicio (Strava) y guarda sus
tokens: aquí solo se pregunta quién es alguien, una vez, y no se guarda ninguna
credencial ajena (Fase 7, ADR-035).
"""
