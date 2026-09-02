"use client";

import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Badge, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import {
  proponerHabito,
  quitarVotoPropuesta,
  retirarPropuesta,
  votarPropuesta,
  type EstadoPropuestaAccion,
} from "@/lib/actions/propuestas";
import { CATEGORIAS, DIFICULTADES, EVIDENCIAS } from "@/lib/types";
import type { Propuesta, Propuestas, UserMe } from "@/lib/types";

/**
 * Lo que la comunidad propone para el catálogo.
 *
 * Se enseñan **también las resueltas**, y no es relleno: un buzón donde solo se ven las
 * peticiones pendientes parece un buzón sin nadie al otro lado. Ver que las de la semana
 * pasada tienen respuesta —incluidas las que se rechazaron, con su motivo— es lo que hace
 * que alguien se moleste en escribir la suya.
 *
 * El botón de votar no promete nada que el sistema no cumpla: dice que ordena la cola, no
 * que la apruebe. Un umbral automático convertiría el catálogo en algo que un grupo
 * coordinado puede llenar.
 */
export function Propuestas({ datos, usuario }: { datos: Propuestas; usuario: UserMe }) {
  return (
    <div className="flex flex-col gap-8">
      <section>
        <h2>Lo que propone la comunidad</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Vota lo que te gustaría ver en el catálogo. Los votos deciden qué se revisa antes; la
          última palabra la tiene una persona, que es lo que evita que el catálogo se llene de lo
          que más ruido haga.
        </p>

        {datos.abiertas.length === 0 ? (
          <p className="text-texto-suave mt-3 text-sm">
            Ahora mismo no hay ninguna propuesta abierta. La tuya puede ser la primera.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-3">
            {datos.abiertas.map((propuesta) => (
              <Tarjeta
                key={propuesta.id}
                propuesta={propuesta}
                esMia={propuesta.autor === usuario.username}
                umbral={datos.votos_para_destacar}
              />
            ))}
          </ul>
        )}
      </section>

      <Formulario puedoProponer={datos.puedo_proponer} />

      {datos.resueltas.length > 0 ? (
        <section>
          <h2>Ya decididas</h2>
          <ul className="mt-3 flex flex-col gap-2">
            {datos.resueltas.map((propuesta) => (
              <li
                key={propuesta.id}
                className="border-borde rounded-caja flex flex-wrap items-center justify-between gap-3 border px-4 py-3 text-sm"
              >
                <div className="min-w-0">
                  <p>{propuesta.nombre}</p>
                  {propuesta.motivo_resolucion ? (
                    <p className="text-texto-suave text-xs">{propuesta.motivo_resolucion}</p>
                  ) : null}
                </div>
                <Badge tono={propuesta.estado === "aprobada" ? "marca" : "neutro"}>
                  {propuesta.estado === "aprobada" ? "En el catálogo" : "No entró"}
                </Badge>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function Tarjeta({
  propuesta,
  esMia,
  umbral,
}: {
  propuesta: Propuesta;
  esMia: boolean;
  umbral: number;
}) {
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function ejecutar(accion: (id: number) => Promise<EstadoPropuestaAccion>) {
    setError(null);
    startTransition(async () => {
      const resultado = await accion(propuesta.id);
      if (resultado?.error) setError(resultado.error);
    });
  }

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3>{propuesta.nombre}</h3>
            <Badge>{CATEGORIAS[propuesta.categoria]}</Badge>
            {propuesta.destacada ? <Badge tono="marca">Con apoyo</Badge> : null}
          </div>
          <p className="text-texto-suave mt-1 text-sm">{propuesta.descripcion}</p>
          <p className="text-texto-suave mt-2 text-xs">
            Cuenta cuando: {propuesta.criterio_exito} · {EVIDENCIAS[propuesta.tipo_evidencia]} ·{" "}
            {DIFICULTADES[propuesta.dificultad]}
            {propuesta.autor ? ` · lo propuso @${propuesta.autor}` : ""}
          </p>
        </div>

        <div className="flex shrink-0 flex-col items-end gap-2">
          <Button
            variante={propuesta.he_votado ? "secundario" : "primario"}
            disabled={pending}
            onClick={() => ejecutar(propuesta.he_votado ? quitarVotoPropuesta : votarPropuesta)}
          >
            {propuesta.he_votado ? "Quitar mi voto" : "Votar"}
          </Button>
          <p className="text-texto-suave text-xs">
            {propuesta.votos} {propuesta.votos === 1 ? "voto" : "votos"}
            {propuesta.destacada ? "" : ` · ${umbral} para destacar`}
          </p>
          {esMia ? (
            <Button
              variante="fantasma"
              disabled={pending}
              onClick={() => ejecutar(retirarPropuesta)}
            >
              Retirarla
            </Button>
          ) : null}
        </div>
      </div>

      {error ? <p className="text-peligro mt-3 text-sm">{error}</p> : null}
    </li>
  );
}

function Formulario({ puedoProponer }: { puedoProponer: boolean }) {
  const [estado, accion, pending] = useActionState<EstadoPropuestaAccion, FormData>(
    proponerHabito,
    {},
  );

  if (!puedoProponer) {
    return (
      <Card>
        <h2>Proponer un hábito</h2>
        <p className="text-texto-suave mt-2 max-w-prose text-sm">
          Ya tienes una propuesta esperando respuesta. Cuando se resuelva podrás mandar otra: es el
          freno más simple para que la cola siga siendo legible.
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <h2>Proponer un hábito</h2>
      <p className="text-texto-suave mt-2 max-w-prose text-sm">
        Tiene que poder demostrarse con una foto, un vídeo o un texto. &laquo;Ser más
        positivo&raquo; no entra por muy buen propósito que sea; &laquo;escribir tres cosas que
        agradezco&raquo; sí, porque produce evidencia.
      </p>

      <form action={accion} className="mt-4 flex flex-col gap-5">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

        <Field label="Nombre" id="p_nombre">
          <Input id="p_nombre" name="nombre" minLength={3} maxLength={80} required />
        </Field>

        <Field label="Descripción" id="p_descripcion" hint="Qué es y para quién sirve.">
          <Textarea
            id="p_descripcion"
            name="descripcion"
            minLength={10}
            maxLength={280}
            rows={2}
            required
          />
        </Field>

        <Field
          label="¿Cuándo cuenta como hecho?"
          id="p_criterio"
          hint="Concreto y comprobable por cualquiera, no solo por ti."
        >
          <Input id="p_criterio" name="criterio_exito" minLength={10} maxLength={200} required />
        </Field>

        <div className="grid gap-5 sm:grid-cols-3">
          <Field label="Categoría" id="p_categoria">
            <Select id="p_categoria" name="categoria" defaultValue="salud">
              {Object.entries(CATEGORIAS).map(([clave, nombre]) => (
                <option key={clave} value={clave}>
                  {nombre}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Evidencia" id="p_evidencia">
            <Select id="p_evidencia" name="tipo_evidencia" defaultValue="foto">
              {(["foto", "video", "texto"] as const).map((tipo) => (
                <option key={tipo} value={tipo}>
                  {EVIDENCIAS[tipo]}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Dificultad" id="p_dificultad">
            <Select id="p_dificultad" name="dificultad" defaultValue="medio">
              {(["facil", "medio", "dificil"] as const).map((nivel) => (
                <option key={nivel} value={nivel}>
                  {DIFICULTADES[nivel]}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        <div className="grid gap-5 sm:grid-cols-3">
          <Field label="Métrica" id="p_metrica" hint="Opcional: 'Tiempo', 'Páginas'…">
            <Input id="p_metrica" name="metrica_nombre" maxLength={40} />
          </Field>
          <Field label="Unidad" id="p_unidad" hint="'minutos', 'páginas'…">
            <Input id="p_unidad" name="metrica_unidad" maxLength={20} />
          </Field>
          <Field label="Objetivo" id="p_meta" hint="La cifra a la que apuntar.">
            <Input id="p_meta" name="meta_metrica" type="number" min="1" step="any" />
          </Field>
        </div>

        <SubmitButton pending={pending} className="self-start">
          Proponerlo
        </SubmitButton>
      </form>
    </Card>
  );
}
