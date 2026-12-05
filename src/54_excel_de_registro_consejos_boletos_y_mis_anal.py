# ══════════════════════════════════════════════════════════════════════════
# CELDA 66 — EXCEL DE REGISTRO (consejos del sistema, tus boletos y tus análisis, con veredicto GANÓ / PERDIÓ)
# ══════════════════════════════════════════════════════════════════════════
# Genera registro_55.xlsx junto a tu boletos.json (en Drive si lo tienes montado) con:
#   Resumen · una hoja por liga (bloques por mercado; tú marcas ✔/✘ y escribes tu cuota) · Consejos del sistema · Boletos · Líneas de boletos · Mis análisis
# El veredicto lo pone el sistema solo cuando termina el partido (liquidar_consejos / liquidar_boletos). Los porcentajes del Resumen son fórmulas vivas de Excel.
# "Mis análisis" es tuya (apuestas fuera del sistema): se conserva al regenerar el archivo si sigue en la misma carpeta.
EXCEL_CFG = {"meta_cerrados": 200, "min_veredicto": 30, "filas_manual": 400, "max": 5000}
_RES_TXT = {1: "GANÓ", 0: "PERDIÓ", 2: "ANULADO", None: "PENDIENTE"}

def _ruta_excel():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "registro_55.xlsx")

def _leer_manual(ruta):
    """Recupera lo que escribiste: filas de 'Mis análisis' y, en las hojas de liga, tu cuota y tu marca de cada consejo (clave en la última columna)."""
    filas, marcas = [], {}
    try:
        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        for r in wb["Mis análisis"].iter_rows(min_row=2, values_only=True):
            if any(v not in (None, "") for v in (r[0], r[1], r[2], r[3], r[4], r[5], r[7])):
                filas.append([r[0], r[1], r[2], r[3], r[4], r[5], r[7]])
        for ws in wb.worksheets:
            if ws.title.startswith("Liga · "):
                for r in ws.iter_rows(min_row=2, values_only=True):
                    if len(r) >= 13 and r[12] and (r[7] not in (None, "") or r[9] not in (None, "")):
                        marcas[r[12]] = (r[7], r[9])
    except Exception:
        pass
    return filas, marcas

def _panel_liga(w, fams, nom, min_mercado=10):
    """Tabla + gráficos de aciertos/fallos por mercado dentro de la hoja de la liga, y recomendación del mercado fuerte."""
    from openpyxl.chart import BarChart, Reference
    from openpyxl.chart.label import DataLabelList
    from openpyxl.styles import Font, PatternFill, Alignment
    R = lambda col: f"${col}$2:${col}$3000"
    for col, a in zip("PQRSTUVW", [22, 9, 8, 8, 9, 10, 9, 30]):
        w.column_dimensions[col].width = a
    for j, t in enumerate(["Mercado", "Cerrados", "Ganó", "Falló", "Acierto", "Prob. dicha", "Puntaje", "Veredicto"]):
        c = w.cell(1, 16 + j, t); c.fill = PatternFill("solid", fgColor="1F2A44"); c.font = Font(bold=True, color="FFFFFF"); c.alignment = Alignment(horizontal="center", wrap_text=True)
    for k, f in enumerate(fams, 2):
        w.cell(k, 16, f)
        w.cell(k, 18, f'=COUNTIFS({R("N")},P{k},{R("K")},"GANÓ")'); w.cell(k, 19, f'=COUNTIFS({R("N")},P{k},{R("K")},"PERDIÓ")'); w.cell(k, 17, f"=R{k}+S{k}")
        w.cell(k, 20, f'=IF(Q{k}=0,"",R{k}/Q{k})')
        w.cell(k, 21, f'=IF(Q{k}=0,"",SUMPRODUCT(({R("N")}=P{k})*(({R("K")}="GANÓ")+({R("K")}="PERDIÓ"))*{R("E")})/Q{k})')
        w.cell(k, 22, f'=IF(Q{k}>={min_mercado},T{k},"")')
        w.cell(k, 23, f'=IF(Q{k}<{min_mercado},"Pocos datos (faltan "&({min_mercado}-Q{k})&")",IF(T{k}-U{k}>=0.05,"✔ rinde más de lo dicho",IF(T{k}-U{k}<=-0.05,"✘ rinde menos de lo dicho","≈ se cumple")))')
        w.cell(k, 20).number_format = "0%"; w.cell(k, 21).number_format = "0%"; w.cell(k, 22).number_format = "0%"
    n = len(fams); a, b = 2, n + 1; r = n + 3
    celda = f"Q{r}"; w.cell(r, 16, "⭐ Mercado fuerte").font = Font(bold=True, size=12, color="1F2A44")
    w.cell(r, 17, f'=IF(COUNT(V{a}:V{b})=0,"Aún sin datos: hacen falta {min_mercado} cerrados en algún mercado",INDEX(P{a}:P{b},MATCH(MAX(V{a}:V{b}),V{a}:V{b},0))&" — "&TEXT(MAX(V{a}:V{b}),"0%")&" de acierto en "&INDEX(Q{a}:Q{b},MATCH(MAX(V{a}:V{b}),V{a}:V{b},0))&" partidos")')
    w.cell(r, 17).font = Font(bold=True, color="067647"); w.cell(r + 1, 16, "Mercado más flojo").font = Font(bold=True)
    w.cell(r + 1, 17, f'=IF(COUNT(V{a}:V{b})<2,"",INDEX(P{a}:P{b},MATCH(MIN(V{a}:V{b}),V{a}:V{b},0))&" — "&TEXT(MIN(V{a}:V{b}),"0%"))')
    w.cell(r + 2, 16, "Con menos de ~30 cerrados por mercado es orientativo: puede ser suerte. Fuerte = el que más acierta (mín. 10 cerrados).").font = Font(italic=True, color="667085")
    for tipo, tit, cols, apil, y in (("col", "Aciertos y fallos por mercado", (18, 19), True, "partidos"), ("col", "Acierto real vs. lo que decía el sistema", (20, 21), False, "")):
        ch = BarChart(); ch.type = "col"; ch.title = tit; ch.height = 7.5; ch.width = 15
        if apil: ch.grouping = "stacked"; ch.overlap = 100
        for cc in cols:
            ch.add_data(Reference(w, min_col=cc, min_row=1, max_row=b), titles_from_data=True)
        ch.set_categories(Reference(w, min_col=16, min_row=a, max_row=b))
        if apil:
            ch.series[0].graphicalProperties.solidFill = "2E9E5B"; ch.series[1].graphicalProperties.solidFill = "D64545"
        else:
            ch.series[0].graphicalProperties.solidFill = "3B6FD4"; ch.series[1].graphicalProperties.solidFill = "9AA4B2"; ch.y_axis.scaling.min = 0; ch.y_axis.scaling.max = 1; ch.y_axis.number_format = "0%"
        ch.y_axis.delete = False; ch.x_axis.delete = False; ch.dataLabels = DataLabelList(); ch.dataLabels.showVal = True; ch.dataLabels.showSerName = False; ch.dataLabels.showCatName = False; ch.dataLabels.showLegendKey = False; ch.legend.position = 'b'
        w.add_chart(ch, f"P{r + 4 if apil else r + 20}")
    return f"'{nom}'!Q{r}"


def exportar_excel(analisis=None, hist=None, ruta=None, descargar=True):
    import re
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.utils import get_column_letter as L
    ruta = ruta or _ruta_excel()
    if os.path.exists("/content") and "/content/drive" not in ruta:
        print(" ⚠ Google Drive NO está montado: el historial y el Excel se borrarán al cerrar Colab. Ejecuta la celda de Drive primero.")
    manual, marcas = _leer_manual(ruta) if os.path.exists(ruta) else ([], {})
    db = _cargar(); C = db.get("consejos", []); B = db.get("boletos", []); N = EXCEL_CFG["max"]
    wb = Workbook(); HF = PatternFill("solid", fgColor="1F2A44"); HFt = Font(bold=True, color="FFFFFF"); thin = Side(style="thin", color="D0D5DD")
    VERDE, ROJO, AMBAR = PatternFill("solid", bgColor="C6EFCE", fgColor="C6EFCE"), PatternFill("solid", bgColor="FFC7CE", fgColor="FFC7CE"), PatternFill("solid", bgColor="FFEB9C", fgColor="FFEB9C")
    def cabecera(ws, cols, anchos):
        ws.append(cols)
        for i, a in enumerate(anchos, 1):
            c = ws.cell(1, i); c.fill = HF; c.font = HFt; c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); ws.column_dimensions[L(i)].width = a
        ws.row_dimensions[1].height = 32; ws.freeze_panes = "A2"
    def colorear(ws, col, desde, hasta):
        rng = f"{col}{desde}:{col}{hasta}"
        for txt, fill in (("GANÓ", VERDE), ("GANADO", VERDE), ("PERDIÓ", ROJO), ("PERDIDO", ROJO), ("PENDIENTE", AMBAR)):
            ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{txt}"'], fill=fill))
    # ── Hojas por liga (aquí marcas tú): bloques por mercado, ordenados por fecha
    _clave = lambda c: f"{c['fecha']}|{c['partido']}|{c['mercado']}"
    refs = {}; ligas = {}; usados = set(); fuertes = {}
    for c in C: ligas.setdefault(c.get("liga") or "Sin liga", []).append(c)
    hojas = []
    for liga in sorted(ligas):
        nom = "Liga · " + re.sub(r"[\[\]:*?/\\]", "", liga)[:22]; k = 2
        while nom in usados: nom = nom[:27] + f" {k}"; k += 1
        usados.add(nom); w = wb.create_sheet(nom); hojas.append(w)
        cabecera(w, ["Fecha", "Partido", "Mercado", "Nivel", "Prob. sistema", "Cuota justa", "Cuota mín.", "Mi cuota (tú)", "Sistema", "Mi marca (tú)", "Final", "Detalle", "Clave", "Familia", "Origen"], [11, 30, 34, 8, 10, 10, 10, 11, 12, 12, 12, 34, 4, 4, 13])
        w.column_dimensions["M"].hidden = True; w.column_dimensions["N"].hidden = True
        dvm = DataValidation(type="list", formula1='"✔,✘,ANULADO"', allow_blank=True); w.add_data_validation(dvm)
        fams = {}
        for c in ligas[liga]: fams.setdefault(c["familia"], []).append(c)
        for fam in sorted(fams):
            w.append([f"── {fam} ──"]); fr = w.max_row
            for j in range(1, 13):
                w.cell(fr, j).fill = PatternFill("solid", fgColor="E4E7EC")
            w.cell(fr, 1).font = Font(bold=True, color="1F2A44")
            for c in sorted(fams[fam], key=lambda x: (x["fecha"], x["partido"])):
                i = w.max_row + 1; cuo, mar = marcas.get(_clave(c), (None, None))
                w.append([c["fecha"], c["partido"], c["mercado"], c["nivel"], c["prob"], c["cuota_justa"], c["cuota_min"], cuo, _RES_TXT.get(c["resultado"], "PENDIENTE"), mar,
                          None, c.get("detalle", ""), _clave(c), fam, c.get("origen", "En vivo")])
                w.cell(i, 11).value = f'=IF(J{i}="✔","GANÓ",IF(J{i}="✘","PERDIÓ",IF(J{i}="ANULADO","ANULADO",I{i})))'
                w.cell(i, 5).number_format = "0%"; dvm.add(f"J{i}"); refs[id(c)] = f"'{nom}'!K{i}"
        colorear(w, "K", 2, w.max_row + 200); colorear(w, "I", 2, w.max_row + 200); w.auto_filter.ref = f"A1:L{w.max_row}"
        fuertes[liga] = _panel_liga(w, sorted(fams), nom)
    # ── Maestra (alimenta el Resumen): copia de los datos; el resultado final viene de las hojas de liga
    wc = wb.active; wc.title = "Consejos del sistema"
    cabecera(wc, ["Fecha", "Partido", "Liga", "Mercado", "Familia", "Nivel", "Prob. sistema", "Cuota justa", "Cuota mín.", "Resultado final", "Detalle", "Cerrado", "Ganó", "Origen"], [11, 30, 20, 34, 16, 9, 11, 10, 10, 12, 36, 9, 7, 13])
    for i, c in enumerate(sorted(C, key=lambda x: (x["fecha"], x["partido"])), 2):
        wc.append([c["fecha"], c["partido"], c["liga"], c["mercado"], c["familia"], c["nivel"], c["prob"], c["cuota_justa"], c["cuota_min"], "=" + refs[id(c)], c.get("detalle", ""),
                   f'=IF(OR(J{i}="GANÓ",J{i}="PERDIÓ"),1,0)', f'=IF(J{i}="GANÓ",1,0)', c.get("origen", "En vivo")])
        wc.cell(i, 7).number_format = "0%"
    nC = max(len(C) + 1, 2); colorear(wc, "J", 2, max(nC, 500)); wc.auto_filter.ref = f"A1:N{nC}"
    # ── Boletos y líneas
    wbo = wb.create_sheet("Boletos"); cabecera(wbo, ["ID", "Creado", "Nombre", "Tipo", "Casa", "Stake", "Cuota total", "Apostado", "Estado", "Ganancia", "Líneas"], [6, 16, 22, 11, 14, 9, 11, 10, 12, 11, 70])
    wl = wb.create_sheet("Líneas de boletos"); cabecera(wl, ["Boleto", "Fecha", "Partido", "Línea", "Familia", "Cuota", "Prob. modelo", "Resultado", "Detalle"], [8, 11, 30, 40, 14, 8, 11, 12, 36])
    for b in B:
        n = len(b["lineas"]); cerr = b["estado"] in ("GANADO", "PERDIDO")
        wbo.append([b["id"], b["creado"], b["nombre"], b["tipo"], b.get("casa", ""), b["stake"], b["cuota_total"], b["stake"] * (n if b["tipo"] == "simples" else 1) if cerr else 0, b["estado"],
                    b.get("ganancia") if b.get("ganancia") is not None else "", " | ".join(f"{x['partido']}: {x['texto']} @{x['cuota']}" for x in b["lineas"])])
        for x in b["lineas"]:
            fam = x["spec"].get("stat") or x["spec"].get("tipo", "")
            wl.append([b["id"], x["fecha"], x["partido"], x["texto"], fam, x["cuota"], x.get("prob_modelo"), _RES_TXT.get(x["resultado"], "PENDIENTE"), x.get("detalle", "")])
            wl.cell(wl.max_row, 7).number_format = "0%"
    colorear(wbo, "I", 2, max(len(B) + 1, 200)); colorear(wl, "H", 2, max(wl.max_row, 500)); wbo.auto_filter.ref = f"A1:K{max(len(B) + 1, 2)}"; wl.auto_filter.ref = f"A1:I{max(wl.max_row, 2)}"
    # ── Mis análisis (manual)
    wm = wb.create_sheet("Mis análisis"); cabecera(wm, ["Fecha", "Partido", "Mercado / línea", "Cuota", "Stake", "Resultado", "Ganancia", "Notas"], [11, 30, 32, 8, 9, 13, 11, 40])
    M = EXCEL_CFG["filas_manual"]; dv = DataValidation(type="list", formula1='"GANÓ,PERDIÓ,ANULADO,PENDIENTE"', allow_blank=True); wm.add_data_validation(dv); dv.add(f"F2:F{M + 1}")
    for i in range(2, M + 2):
        f = manual[i - 2] if i - 2 < len(manual) else [None] * 7
        wm.cell(i, 1, f[0]); wm.cell(i, 2, f[1]); wm.cell(i, 3, f[2]); wm.cell(i, 4, f[3]); wm.cell(i, 5, f[4]); wm.cell(i, 6, f[5]); wm.cell(i, 8, f[6])
        wm.cell(i, 7, f'=IF(OR(F{i}="",D{i}="",E{i}=""),"",IF(F{i}="GANÓ",E{i}*(D{i}-1),IF(F{i}="PERDIÓ",-E{i},0)))'); wm.cell(i, 7).number_format = "#,##0.00"
    colorear(wm, "F", 2, M + 1)
    # ── Resumen
    ws = wb.create_sheet("Resumen", 0); ws.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFGH", [30, 12, 12, 12, 14, 12, 46, 4]):
        ws.column_dimensions[col].width = w
    T = lambda r, t: (ws.cell(r, 1, t), setattr(ws.cell(r, 1), "font", Font(bold=True, size=13, color="1F2A44")))
    H = lambda r, cols: [(ws.cell(r, i + 1, v), setattr(ws.cell(r, i + 1), "fill", HF), setattr(ws.cell(r, i + 1), "font", HFt)) for i, v in enumerate(cols)]
    ws["A1"] = "Registro 55 — ¿está funcionando el sistema?"; ws["A1"].font = Font(bold=True, size=16, color="1F2A44")
    ws["A2"] = f"Actualizado: {datetime.now().strftime('%Y-%m-%d %H:%M')} · el veredicto GANÓ/PERDIÓ lo pone el sistema cuando termina cada partido."; ws["A2"].font = Font(italic=True, color="667085")
    rg = lambda col: f"'Consejos del sistema'!${col}$2:${col}${N}"
    T(4, "1 · Consejos del sistema"); 
    filas = [("Consejos registrados", f"=COUNTA({rg('D')})"), ("Con resultado (cerrados)", f"=SUM({rg('L')})"), ("Cumplidos", f"=SUM({rg('M')})"),
             ("Acierto real", '=IF(B6=0,"",B7/B6)'), ("Probabilidad que decía el sistema", f'=IF(B6=0,"",SUMPRODUCT({rg("L")},{rg("G")})/B6)'),
             (f"Avance hacia {EXCEL_CFG['meta_cerrados']} cerrados", f'=MIN(1,B6/{EXCEL_CFG["meta_cerrados"]})')]
    for k, (t, f) in enumerate(filas, 5):
        ws.cell(k, 1, t); ws.cell(k, 2, f)
    for k in (8, 9, 10):
        ws.cell(k, 2).number_format = "0.0%"
    ws["C5"] = f'=COUNTIF({rg("N")},"Reconstruido")&" reconstruidos (jugados antes de usar el sistema)"'; ws["C10"] = f'="("&B6&" de {EXCEL_CFG["meta_cerrados"]})"'
    ws["A11"] = "Veredicto"; ws["B11"] = (f'=IF(B6<{EXCEL_CFG["min_veredicto"]},"Aún pocos datos: faltan "&({EXCEL_CFG["min_veredicto"]}-B6)&" cerrados para opinar",'
                                         f'IF((B8-B9)/SQRT(B9*(1-B9)/B6)>=1.28,"✔ Acierta MÁS de lo que dice",IF((B8-B9)/SQRT(B9*(1-B9)/B6)<=-1.28,"✘ Acierta MENOS de lo que dice (no te fíes de las probabilidades)","≈ Se cumple lo que dice")))')
    ws["B11"].font = Font(bold=True)
    def tabla(r0, titulo, col, valores):
        T(r0, titulo); H(r0 + 1, [col, "Cerrados", "Cumplidos", "Acierto", "Prob. dicha", "Diferencia", "Veredicto"])
        for k, v in enumerate(valores, r0 + 2):
            ws.cell(k, 1, v); ca = "F" if col == "Nivel" else "E"
            ws.cell(k, 2, f"=COUNTIFS({rg(ca)},A{k},{rg('L')},1)"); ws.cell(k, 3, f"=COUNTIFS({rg(ca)},A{k},{rg('M')},1)")
            ws.cell(k, 4, f'=IF(B{k}=0,"",C{k}/B{k})'); ws.cell(k, 5, f'=IF(B{k}=0,"",SUMIFS({rg("G")},{rg(ca)},A{k},{rg("L")},1)/B{k})'); ws.cell(k, 6, f'=IF(B{k}=0,"",D{k}-E{k})')
            ws.cell(k, 7, f'=IF(B{k}<{EXCEL_CFG["min_veredicto"]},"Pocos datos (faltan "&({EXCEL_CFG["min_veredicto"]}-B{k})&")",IF((D{k}-E{k})/SQRT(E{k}*(1-E{k})/B{k})>=1.28,"✔ rinde más de lo que dice",IF((D{k}-E{k})/SQRT(E{k}*(1-E{k})/B{k})<=-1.28,"✘ rinde menos de lo que dice","≈ se cumple lo que dice")))')
            for c in (4, 5, 6):
                ws.cell(k, c).number_format = "0.0%"
        return r0 + 2 + len(valores)
    fin = tabla(13, "Por nivel de confianza", "Nivel", ["Alta", "Valor", "Media"])
    fams = sorted({c["familia"] for c in C}) or ["(aún sin consejos)"]; fin = tabla(fin + 1, "Por tipo de línea", "Familia", fams)
    r = fin + 1; T(r, "2 · Boletos armados en el sistema"); bo = lambda col: f"Boletos!${col}$2:${col}$2000"
    for k, (t, f, fmt) in enumerate([("Boletos", f"=COUNTA({bo('A')})", None), ("Ganados", f'=COUNTIF({bo("I")},"GANADO")', None), ("Perdidos", f'=COUNTIF({bo("I")},"PERDIDO")', None),
                                     ("Pendientes", f'=COUNTIF({bo("I")},"PENDIENTE")', None), ("Apostado (cerrados)", f"=SUM({bo('H')})", "#,##0.00"), ("Ganancia neta", f"=SUM({bo('J')})", "#,##0.00"),
                                     ("ROI", f'=IF(B{r + 5}=0,"",B{r + 6}/B{r + 5})', "0.0%")], r + 1):
        ws.cell(k, 1, t); ws.cell(k, 2, f); 
        if fmt: ws.cell(k, 2).number_format = fmt
    r += 9; T(r, "3 · Mis análisis (hoja manual)"); mn = lambda col: f"'Mis análisis'!${col}$2:${col}${M + 1}"
    for k, (t, f, fmt) in enumerate([("Con resultado", f'=COUNTIF({mn("F")},"GANÓ")+COUNTIF({mn("F")},"PERDIÓ")', None), ("Ganados", f'=COUNTIF({mn("F")},"GANÓ")', None),
                                     ("Acierto", f'=IF(B{r + 1}=0,"",B{r + 2}/B{r + 1})', "0.0%"), ("Apostado", f'=SUMIFS({mn("E")},{mn("F")},"GANÓ")+SUMIFS({mn("E")},{mn("F")},"PERDIÓ")', "#,##0.00"),
                                     ("Ganancia neta", f"=SUM({mn('G')})", "#,##0.00"), ("ROI", f'=IF(B{r + 4}=0,"",B{r + 5}/B{r + 4})', "0.0%")], r + 1):
        ws.cell(k, 1, t); ws.cell(k, 2, f)
        if fmt: ws.cell(k, 2).number_format = fmt
    ws.cell(r + 8, 1, "Cómo leerlo: el acierto real debe parecerse a la probabilidad que decía el sistema. Con menos de 30 cerrados es ruido; con 200 ya se puede opinar. Ganar acertando más NO basta: hay que acertar más de lo que dice la cuota (ver ROI de boletos).").alignment = Alignment(wrap_text=True)
    ws.merge_cells(start_row=r + 8, start_column=1, end_row=r + 8, end_column=7); ws.row_dimensions[r + 8].height = 48
    if fuertes:
        ws.column_dimensions["I"].width = 24; ws.column_dimensions["J"].width = 60
        ws["I4"] = "Mercado fuerte por liga"; ws["I4"].font = Font(bold=True, size=13, color="1F2A44")
        for j, t in enumerate(["Liga", "Mercado fuerte (según tus cerrados)"]):
            c = ws.cell(5, 9 + j, t); c.fill = HF; c.font = HFt
        for k, (lg, ref) in enumerate(sorted(fuertes.items()), 6):
            ws.cell(k, 9, lg); ws.cell(k, 10, "=" + ref)
    if hojas:
        rl = lambda col: ",".join(f"'{h.title}'!${col}$2:${col}$3000" for h in hojas)
        ws["A12"] = "ROI con mis cuotas (1 u por consejo)"
        num = "+".join(f"SUMPRODUCT(('{h.title}'!$K$2:$K$3000=\"GANÓ\")*ISNUMBER('{h.title}'!$H$2:$H$3000)*('{h.title}'!$H$2:$H$3000-1))-SUMPRODUCT(('{h.title}'!$K$2:$K$3000=\"PERDIÓ\")*ISNUMBER('{h.title}'!$H$2:$H$3000))" for h in hojas)
        den = "+".join(f"SUMPRODUCT((('{h.title}'!$K$2:$K$3000=\"GANÓ\")+('{h.title}'!$K$2:$K$3000=\"PERDIÓ\"))*ISNUMBER('{h.title}'!$H$2:$H$3000))" for h in hojas)
        ws["B12"] = f'=IF(({den})=0,"(escribe tus cuotas)",({num})/({den}))'; ws["B12"].number_format = "0.0%"
    wb._sheets = [wb["Resumen"]] + hojas + [wb[n] for n in ("Consejos del sistema", "Boletos", "Líneas de boletos", "Mis análisis")]
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True); wb.save(ruta)
    print(f" 📗 Excel de registro: {len(C)} consejos · {len(B)} boletos · {len(manual)} filas tuyas conservadas → {ruta}")
    if descargar:
        try:
            from google.colab import files as _files; _files.download(ruta)
        except Exception:
            pass
    return ruta

print("✅ Excel de registro listo")
