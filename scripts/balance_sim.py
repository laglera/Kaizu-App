# Simulacion de balance HP/XP para Kaizu
HP_MAX = 100
DANO_DIA_COMPLETO = 20   # danio si fallas TODOS los habitos del dia
CURA_DIA_COMPLETO = 10   # curacion si cumples TODOS los habitos del dia

def delta_diario(n_habitos, n_cumplidos):
    c = n_cumplidos / n_habitos
    f = 1 - c
    return CURA_DIA_COMPLETO * c - DANO_DIA_COMPLETO * f

def simular(n_habitos, tasa_cumplimiento, dias=30):
    hp = HP_MAX
    bloqueo = None
    cumplidos_dia = round(n_habitos * tasa_cumplimiento)
    for d in range(1, dias + 1):
        hp = min(HP_MAX, hp + delta_diario(n_habitos, cumplidos_dia))
        if hp <= 0 and bloqueo is None:
            bloqueo = d
            hp = 0
    return hp, bloqueo

print("=== HP: 4 habitos activos, 30 dias ===")
print(f"{'cumplimiento':>13} {'delta/dia':>10} {'HP dia30':>9} {'bloqueo':>9}")
for tasa in [1.0, 0.75, 0.67, 0.5, 0.25, 0.0]:
    hp, bloq = simular(4, tasa)
    print(f"{tasa*100:>12.0f}% {delta_diario(4, round(4*tasa)):>10.1f} {hp:>9.0f} {str(bloq)+' d' if bloq else 'no':>9}")

# --- XP / niveles ---
def xp_para_subir(nivel):      # de `nivel` a nivel+1
    return 50 + 20 * nivel

acum, tabla = 0, {}
for n in range(1, 51):
    tabla[n] = acum
    acum += xp_para_subir(n)

XP_BASE = 10          # por habito aprobado (dificultad normal)
BONUS_DIA_PERFECTO = 20

def xp_mensual(n_habitos, tasa, bonus_racha=1.0):
    diario = n_habitos * tasa * XP_BASE * bonus_racha
    if tasa >= 0.999:
        diario += BONUS_DIA_PERFECTO
    return diario * 30

print("\n=== XP: coste acumulado por nivel ===")
for n in [5, 10, 20, 30, 40, 50]:
    print(f"  nivel {n:>2}: {tabla[n]:>6} XP acumulado")

print("\n=== Tiempo hasta nivel N (4 habitos) ===")
for tasa, etiqueta in [(1.0, "usuario perfecto"), (0.75, "usuario bueno  "), (0.5, "usuario tibio  ")]:
    mes = xp_mensual(4, tasa)
    alcanzado = {}
    for n in [10, 25, 50]:
        alcanzado[n] = tabla[n] / mes
    print(f"  {etiqueta} ({mes:>5.0f} XP/mes): "
          f"niv10={alcanzado[10]:.1f} meses, niv25={alcanzado[25]:.1f}, niv50={alcanzado[50]:.1f}")
