/**
 * El símbolo de Kaizu: cuatro sellos de ocho puntas en rombo.
 *
 * Cada sello son dos cuadrados redondeados, uno girado 45°. Se dibuja en SVG y no como
 * imagen para que el contorno quede nítido a cualquier tamaño y no haya un fichero más
 * que pedir antes de pintar la pantalla de acceso.
 */
export function Logo({ className = "h-10 w-10" }: { className?: string }) {
  const centros = [
    [20, 9],
    [9, 20],
    [31, 20],
    [20, 31],
  ] as const;

  return (
    <svg viewBox="0 0 40 40" className={className} role="img" aria-label="Kaizu">
      {centros.map(([x, y]) => (
        <g key={`${x}-${y}`} transform={`translate(${x} ${y})`}>
          <Sello />
        </g>
      ))}
    </svg>
  );
}

function Sello() {
  const cuadrado = { x: -5.6, y: -5.6, width: 11.2, height: 11.2, rx: 1.6 };
  return (
    <g fill="#ffffff" stroke="#2b1745" strokeWidth={2.6} strokeLinejoin="round">
      {/* El contorno va primero y el relleno encima: así las dos piezas se leen como un
          sello solo y no como dos cuadrados superpuestos. */}
      <rect {...cuadrado} />
      <rect {...cuadrado} transform="rotate(45)" />
      <g stroke="none">
        <rect {...cuadrado} />
        <rect {...cuadrado} transform="rotate(45)" />
      </g>
    </g>
  );
}
