# ══════════════════════════════════════════════════════════════════════════
# CELDA 49 — CREAR UN BOLETO
# ══════════════════════════════════════════════════════════════════════════
# Cada línea: ("parte del nombre del partido", "línea", cuota de tu casa)
# Líneas válidas:  1  x  2  1x  x2  12  dnb1  dnb2  |  btts  nobtts  |  o2.5  u2.5 (goles)
#                  corners o9.5 · tarjetas u4.5 · sot o8.5 · tiros o24.5 · faltas o24.5
#                  por equipo: "local sot o3.5" · "visita corners o4.5" · "local o1.5"
mis_lineas = [
    # ("Newcastle", "o2.5", 1.85),
    # ("Newcastle", "corners o9.5", 1.90),
    # ("Arsenal", "1", 1.60),
]
if mis_lineas:
    nuevo_boleto(analisis, mis_lineas, nombre="Mi boleto", stake=10000,
                 tipo="combinada",      # "combinada" = deben cumplirse todas · "simples" = cada línea es su propia apuesta
                 casa="",               # opcional: Wplay, Rushbet…
                 cuota_total=None)      # opcional: si tu casa te da otra cuota total
else:
    print("Edita mis_lineas arriba (quita el # de las líneas) y vuelve a ejecutar esta celda.")
