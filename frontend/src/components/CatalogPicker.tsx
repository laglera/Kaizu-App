"use client";

import { useState, useTransition } from "react";

import { Alert, Badge, Button, Card } from "@/components/ui";
import { anadirDesdePlantilla } from "@/lib/actions/habits";
import { CATEGORIAS, DIFICULTADES, EVIDENCIAS } from "@/lib/types";
import type { ActiveHabitsSummary, HabitCategory, HabitTemplate } from "@/lib/types";

/**
 * Catálogo agrupado por categoría, con filtro.
 *
 * Los hábitos ya elegidos se marcan pero no se ocultan: quien viene a por "leer" quiere
 * verlo en su sitio, aunque ya lo tenga, y una lista que cambia de forma según lo que
 * hayas hecho antes desorienta más de lo que ayuda.
 */
export function CatalogPicker({
  plantillas,
  yaElegidas,
  resumen,
}: {
  plantillas: HabitTemplate[];
  yaElegidas: number[];
  resumen: ActiveHabitsSummary;
}) {
  const [categoria, setCategoria] = useState<HabitCategory | "todas">("todas");
  const [error, setError] = useState<string | null>(null);
  const [anadidas, setAnadidas] = useState<number[]>([]);
  const [pendiente, setPendiente] = useState<number | null>(null);
  const [, startTransition] = useTransition();

  const categoriasPresentes = [...new Set(plantillas.map((p) => p.categoria))];
  const visibles =
    categoria === "todas" ? plantillas : plantillas.filter((p) => p.categoria === categoria);

  const elegidas = new Set([...yaElegidas, ...anadidas]);
  // La acción hace `refresh()`, así que la página vuelve a llegar con el resumen ya al día:
  // lo añadido aquí que ya viene en `yaElegidas` está contado en `resumen.activos`, y
  // restarlo otra vez cerraba el catálogo con dos huecos libres.
  const sinReflejar = anadidas.filter((id) => !yaElegidas.includes(id)).length;
  const hueco = resumen.maximo - resumen.activos - sinReflejar;

  function anadir(plantilla: HabitTemplate) {
    setError(null);
    setPendiente(plantilla.id);
    startTransition(async () => {
      const resultado = await anadirDesdePlantilla(plantilla.id);
      setPendiente(null);
      if (resultado?.error) setError(resultado.error);
      else setAnadidas((previas) => [...previas, plantilla.id]);
    });
  }

  return (
    <div className="flex flex-col gap-6">
      {error ? <Alert tipo="error">{error}</Alert> : null}

      <div className="flex flex-wrap gap-2">
        <Filtro activo={categoria === "todas"} onClick={() => setCategoria("todas")}>
          Todas
        </Filtro>
        {categoriasPresentes.map((c) => (
          <Filtro key={c} activo={categoria === c} onClick={() => setCategoria(c)}>
            {CATEGORIAS[c]}
          </Filtro>
        ))}
      </div>

      <p className="text-texto-suave text-sm">
        {hueco > 0
          ? `Puedes añadir ${hueco} ${hueco === 1 ? "hábito más" : "hábitos más"}.`
          : "Has llegado al máximo de hábitos activos."}
      </p>

      <ul className="grid gap-3 sm:grid-cols-2">
        {visibles.map((plantilla) => {
          const elegida = elegidas.has(plantilla.id);
          return (
            <li key={plantilla.id}>
              <Card className="flex h-full flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-medium">{plantilla.nombre}</p>
                    <p className="text-texto-suave mt-0.5 text-sm">{plantilla.descripcion}</p>
                  </div>
                  <Badge>{CATEGORIAS[plantilla.categoria]}</Badge>
                </div>

                <p className="text-texto-suave text-xs">
                  <span className="text-texto">Cuenta si:</span> {plantilla.criterio_exito}
                </p>

                <div className="text-texto-suave flex items-center justify-between gap-3 text-xs">
                  <span>
                    {EVIDENCIAS[plantilla.tipo_evidencia]} · {DIFICULTADES[plantilla.dificultad]}
                  </span>
                  {elegida ? (
                    <Badge tono="marca">Añadido</Badge>
                  ) : (
                    <Button
                      variante="secundario"
                      disabled={pendiente !== null || hueco <= 0}
                      onClick={() => anadir(plantilla)}
                    >
                      {pendiente === plantilla.id ? "Añadiendo…" : "Añadir"}
                    </Button>
                  )}
                </div>
              </Card>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Filtro({
  activo,
  onClick,
  children,
}: {
  activo: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={activo}
      className={`rounded-pastilla border px-3 py-1 text-sm transition-colors duration-150 ${
        activo
          ? "border-marca bg-marca-suave text-marca-fuerte"
          : "border-borde text-texto-suave hover:text-texto"
      }`}
    >
      {children}
    </button>
  );
}
