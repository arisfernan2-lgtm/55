# ══════════════════════════════════════════════════════════════════════════
# CELDA 40 — CHAMPIONS LEAGUE: DATOS (históricos openfootball + temporada actual)
# ══════════════════════════════════════════════════════════════════════════
# football-data.co.uk NO tiene Champions. Fuentes: openfootball (históricos y, cuando lo suben, la temporada en curso)
# + resultados/calendario de la temporada 2026-27 incluidos aquí (fuente: UEFA.com). Si te faltan jornadas nuevas,
# añade líneas a UCL_2026_27 (formato abajo) y vuelve a correr.
UCL_BASE = "https://raw.githubusercontent.com/openfootball/champions-league/master"
UCL_SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
UCL_COUNTRY_LEAGUE = {"ENG": "E0", "ESP": "SP1", "GER": "D1", "ITA": "I1", "FRA": "F1", "NED": "N1", "POR": "P1", "BEL": "B1", "TUR": "T1", "GRE": "G1", "SCO": "SC0"}

# (fecha, hora CET, local, país, visitante, país, goles_local, goles_visitante)  → None = aún no se juega
UCL_2026_27 = [
 ("2026-09-08","","AEK Athens","GRE","LASK","AUT",1,0),("2026-09-08","","Club Brugge","BEL","Aston Villa","ENG",2,3),
 ("2026-09-08","","Borussia Dortmund","GER","Villarreal","ESP",3,2),("2026-09-08","","Porto","POR","Manchester City","ENG",0,2),
 ("2026-09-08","","Lille","FRA","Real Betis","ESP",2,3),("2026-09-08","","Real Madrid","ESP","Inter","ITA",2,1),
 ("2026-09-09","","Barcelona","ESP","Feyenoord","NED",5,1),("2026-09-09","","Stuttgart","GER","Viking","NOR",3,1),
 ("2026-09-09","","Liverpool","ENG","Atlético de Madrid","ESP",2,1),("2026-09-09","","Paris Saint-Germain","FRA","Slovan Bratislava","SVK",6,1),
 ("2026-09-09","","Sporting CP","POR","Galatasaray","TUR",3,1),("2026-09-09","","Napoli","ITA","Arsenal","ENG",0,1),
 ("2026-09-10","","Fenerbahçe","TUR","Roma","ITA",1,1),("2026-09-10","","PSV Eindhoven","NED","Shakhtar Donetsk","UKR",1,1),
 ("2026-09-10","","Como","ITA","Leipzig","GER",4,1),("2026-09-10","","Bayern München","GER","Bodø/Glimt","NOR",5,0),
 ("2026-09-10","","Manchester United","ENG","Sabah","AZE",4,0),("2026-09-10","","Slavia Praha","CZE","Lens","FRA",2,3),
 ("2026-10-13","","Lens","FRA","Sporting CP","POR",0,2),("2026-10-13","","Sabah","AZE","Slavia Praha","CZE",2,0),
 ("2026-10-13","","Arsenal","ENG","Lille","FRA",3,0),("2026-10-13","","Atlético de Madrid","ESP","Manchester United","ENG",2,0),
 ("2026-10-13","","Inter","ITA","Club Brugge","BEL",3,4),("2026-10-13","","Galatasaray","TUR","Barcelona","ESP",1,4),
 ("2026-10-13","","Leipzig","GER","PSV Eindhoven","NED",1,0),("2026-10-13","","Viking","NOR","Bayern München","GER",3,3),
 ("2026-10-13","","Villarreal","ESP","Napoli","ITA",3,1),("2026-10-14","","Feyenoord","NED","Como","ITA",3,2),
 ("2026-10-14","","LASK","AUT","Liverpool","ENG",3,6),("2026-10-14","","Roma","ITA","Real Madrid","ESP",3,4),
 ("2026-10-14","","Aston Villa","ENG","Fenerbahçe","TUR",6,0),("2026-10-14","","Shakhtar Donetsk","UKR","AEK Athens","GRE",3,1),
 ("2026-10-14","","Bodø/Glimt","NOR","Borussia Dortmund","GER",1,0),("2026-10-14","","Manchester City","ENG","Paris Saint-Germain","FRA",2,4),
 ("2026-10-14","","Real Betis","ESP","Porto","POR",3,2),("2026-10-14","","Slovan Bratislava","SVK","Stuttgart","GER",0,3),
 ("2026-10-20","","Fenerbahçe","TUR","Slavia Praha","CZE",2,2),("2026-10-20","","Sabah","AZE","Borussia Dortmund","GER",1,2),
 ("2026-10-20","","Roma","ITA","Slovan Bratislava","SVK",4,0),("2026-10-20","","Porto","POR","PSV Eindhoven","NED",0,1),
 ("2026-10-20","","Liverpool","ENG","Villarreal","ESP",4,3),("2026-10-20","","Manchester City","ENG","AEK Athens","GRE",5,1),
 ("2026-10-20","","Paris Saint-Germain","FRA","Barcelona","ESP",4,2),("2026-10-20","","Napoli","ITA","Bodø/Glimt","NOR",4,3),
 ("2026-10-20","","Stuttgart","GER","Atlético de Madrid","ESP",1,1),("2026-10-21","","Como","ITA","Manchester United","ENG",4,1),
 ("2026-10-21","","Lille","FRA","Galatasaray","TUR",2,4),("2026-10-21","","Aston Villa","ENG","Viking","NOR",3,1),
 ("2026-10-21","","Club Brugge","BEL","Lens","FRA",3,0),("2026-10-21","","Bayern München","GER","Arsenal","ENG",2,2),
 ("2026-10-21","","Inter","ITA","Shakhtar Donetsk","UKR",1,0),("2026-10-21","","Real Madrid","ESP","Leipzig","GER",4,1),
 ("2026-10-21","","Real Betis","ESP","Feyenoord","NED",1,0),("2026-10-21","","Sporting CP","POR","LASK","AUT",2,3),
 # ── Jornada 4 (jugada) ──
 ("2026-11-03","","Shakhtar Donetsk","UKR","Sporting CP","POR",0,1),
 ("2026-11-03","","Galatasaray","TUR","Stuttgart","GER",2,0),
 ("2026-11-03","","Atlético de Madrid","ESP","Bayern München","GER",0,2),
 ("2026-11-03","","Barcelona","ESP","Aston Villa","ENG",3,0),
 ("2026-11-03","","Feyenoord","NED","Inter","ITA",0,3),
 ("2026-11-03","","Bodø/Glimt","NOR","Lille","FRA",0,0),
 ("2026-11-03","","LASK","AUT","Slovan Bratislava","SVK",4,0),
 ("2026-11-03","","Manchester United","ENG","Roma","ITA",3,2),
 ("2026-11-03","","Villarreal","ESP","Paris Saint-Germain","FRA",0,6),
 ("2026-11-04","","AEK Athens","GRE","Real Madrid","ESP",2,3),
 ("2026-11-04","","Fenerbahçe","TUR","Liverpool","ENG",3,2),
 ("2026-11-04","","Borussia Dortmund","GER","Real Betis","ESP",2,1),
 ("2026-11-04","","Porto","POR","Napoli","ITA",4,1),
 ("2026-11-04","","PSV Eindhoven","NED","Club Brugge","BEL",1,2),
 ("2026-11-04","","Leipzig","GER","Manchester City","ENG",2,3),
 ("2026-11-04","","Lens","FRA","Como","ITA",1,9),
 ("2026-11-04","","Slavia Praha","CZE","Arsenal","ENG",1,2),
 ("2026-11-04","","Viking","NOR","Sabah","AZE",4,1),
 # ── Jornadas 5 y 6 (pendientes) ──
 ("2026-11-24","18:45","Bodø/Glimt","NOR","LASK","AUT",None,None),
 ("2026-11-24","18:45","Galatasaray","TUR","Aston Villa","ENG",None,None),
 ("2026-11-24","21:00","Arsenal","ENG","Borussia Dortmund","GER",None,None),
 ("2026-11-24","21:00","Como","ITA","AEK Athens","GRE",None,None),
 ("2026-11-24","21:00","Feyenoord","NED","Porto","POR",None,None),
 ("2026-11-24","21:00","Manchester City","ENG","Napoli","ITA",None,None),
 ("2026-11-24","21:00","Leipzig","GER","Lens","FRA",None,None),
 ("2026-11-24","21:00","Real Madrid","ESP","PSV Eindhoven","NED",None,None),
 ("2026-11-24","21:00","Slovan Bratislava","SVK","Real Betis","ESP",None,None),
 ("2026-11-25","18:45","Sabah","AZE","Barcelona","ESP",None,None),
 ("2026-11-25","18:45","Slavia Praha","CZE","Villarreal","ESP",None,None),
 ("2026-11-25","21:00","Atlético de Madrid","ESP","Viking","NOR",None,None),
 ("2026-11-25","21:00","Club Brugge","BEL","Liverpool","ENG",None,None),
 ("2026-11-25","21:00","Inter","ITA","Stuttgart","GER",None,None),
 ("2026-11-25","21:00","Shakhtar Donetsk","UKR","Fenerbahçe","TUR",None,None),
 ("2026-11-25","21:00","Lille","FRA","Bayern München","GER",None,None),
 ("2026-11-25","21:00","Paris Saint-Germain","FRA","Roma","ITA",None,None),
 ("2026-11-25","21:00","Sporting CP","POR","Manchester United","ENG",None,None),
 ("2026-12-08","18:45","Viking","NOR","Feyenoord","NED",None,None),
 ("2026-12-08","18:45","Villarreal","ESP","Sabah","AZE",None,None),
 ("2026-12-08","21:00","AEK Athens","GRE","Galatasaray","TUR",None,None),
 ("2026-12-08","21:00","Roma","ITA","Sporting CP","POR",None,None),
 ("2026-12-08","21:00","Aston Villa","ENG","Paris Saint-Germain","FRA",None,None),
 ("2026-12-08","21:00","Barcelona","ESP","Manchester City","ENG",None,None),
 ("2026-12-08","21:00","Bayern München","GER","Slavia Praha","CZE",None,None),
 ("2026-12-08","21:00","Manchester United","ENG","Leipzig","GER",None,None),
 ("2026-12-08","21:00","Napoli","ITA","Club Brugge","BEL",None,None),
 ("2026-12-09","18:45","Real Betis","ESP","Como","ITA",None,None),
 ("2026-12-09","18:45","Slovan Bratislava","SVK","Shakhtar Donetsk","UKR",None,None),
 ("2026-12-09","21:00","Arsenal","ENG","Real Madrid","ESP",None,None),
 ("2026-12-09","21:00","Borussia Dortmund","GER","Inter","ITA",None,None),
 ("2026-12-09","21:00","LASK","AUT","Fenerbahçe","TUR",None,None),
 ("2026-12-09","21:00","Liverpool","ENG","Porto","POR",None,None),
 ("2026-12-09","21:00","Lens","FRA","Bodø/Glimt","NOR",None,None),
 ("2026-12-09","21:00","PSV Eindhoven","NED","Atlético de Madrid","ESP",None,None),
 ("2026-12-09","21:00","Stuttgart","GER","Lille","FRA",None,None),
]

# Europa League 2026-27 (fase de liga). Mismo formato. Fuente: UEFA.com (19-nov-2026). Añade líneas nuevas al final cuando haya jornadas.
UEL_2026_27 = [
 ("2026-09-16","21:00","Ararat-Armenia","ARM","Sparta Praha","CZE",1,4),
 ("2026-09-16","21:00","Omonia","CYP","Celta","ESP",1,0),
 ("2026-09-16","21:00","Milan","ITA","Benfica","POR",0,2),
 ("2026-09-16","21:00","Leverkusen","GER","Celje","SVN",2,0),
 ("2026-09-16","21:00","Hapoel Beer-Sheva","ISR","GNK Dinamo","CRO",0,0),
 ("2026-09-16","21:00","Olympiacos","GRE","Jagiellonia","POL",2,1),
 ("2026-09-16","21:00","Anderlecht","BEL","Lyon","FRA",1,2),
 ("2026-09-16","21:00","Sturm Graz","AUT","Rennes","FRA",0,0),
 ("2026-09-16","21:00","Sunderland","ENG","AZ Alkmaar","NED",1,0),
 ("2026-09-17","21:00","OFI Crete","GRE","Hoffenheim","GER",2,0),
 ("2026-09-17","21:00","Levski Sofia","BUL","Salzburg","AUT",0,1),
 ("2026-09-17","21:00","Beşiktaş","TUR","Marseille","FRA",4,1),
 ("2026-09-17","21:00","Celtic","SCO","Ferencváros","HUN",1,3),
 ("2026-09-17","21:00","Crystal Palace","ENG","Lech Poznań","POL",4,0),
 ("2026-09-17","21:00","Viktoria Plzeň","CZE","Union SG","BEL",0,3),
 ("2026-09-17","21:00","Juventus","ITA","N.E.C. Nijmegen","NED",5,0),
 ("2026-09-17","21:00","Lillestrøm","NOR","Torreense","POR",1,2),
 ("2026-09-17","21:00","Real Sociedad","ESP","Bournemouth","ENG",1,2),
 ("2026-10-15","21:00","Sparta Praha","CZE","Lillestrøm","NOR",1,1),
 ("2026-10-15","21:00","AZ Alkmaar","NED","Hapoel Beer-Sheva","ISR",2,1),
 ("2026-10-15","21:00","Salzburg","AUT","Milan","ITA",0,4),
 ("2026-10-15","21:00","Lech Poznań","POL","Leverkusen","GER",0,4),
 ("2026-10-15","21:00","Celje","SVN","Omonia","CYP",0,3),
 ("2026-10-15","21:00","Lyon","FRA","Crystal Palace","ENG",3,2),
 ("2026-10-15","21:00","Union SG","BEL","Real Sociedad","ESP",1,1),
 ("2026-10-15","21:00","Torreense","POR","Sunderland","ENG",1,2),
 ("2026-10-15","21:00","Bournemouth","ENG","Sturm Graz","AUT",3,0),
 ("2026-10-15","21:00","Ferencváros","HUN","Viktoria Plzeň","CZE",2,1),
 ("2026-10-15","21:00","GNK Dinamo","CRO","Anderlecht","BEL",1,0),
 ("2026-10-15","21:00","Jagiellonia","POL","Ararat-Armenia","ARM",3,1),
 ("2026-10-15","21:00","N.E.C. Nijmegen","NED","Levski Sofia","BUL",1,1),
 ("2026-10-15","21:00","Marseille","FRA","Olympiacos","GRE",0,1),
 ("2026-10-15","21:00","Celta","ESP","Juventus","ITA",1,2),
 ("2026-10-15","21:00","Benfica","POR","Celtic","SCO",4,1),
 ("2026-10-15","21:00","Rennes","FRA","OFI Crete","GRE",2,1),
 ("2026-10-15","21:00","Hoffenheim","GER","Beşiktaş","TUR",2,3),
 ("2026-10-22","21:00","Ararat-Armenia","ARM","AZ Alkmaar","NED",0,4),
 ("2026-10-22","21:00","Ferencváros","HUN","Torreense","POR",4,1),
 ("2026-10-22","21:00","GNK Dinamo","CRO","N.E.C. Nijmegen","NED",2,4),
 ("2026-10-22","21:00","Juventus","ITA","Rennes","FRA",2,2),
 ("2026-10-22","21:00","Lech Poznań","POL","Sunderland","ENG",1,1),
 ("2026-10-22","21:00","OFI Crete","GRE","Leverkusen","GER",0,2),
 ("2026-10-22","21:00","Union SG","BEL","Hapoel Beer-Sheva","ISR",4,0),
 ("2026-10-22","21:00","Sturm Graz","AUT","Marseille","FRA",1,0),
 ("2026-10-22","21:00","Bournemouth","ENG","Milan","ITA",3,0),
 ("2026-10-22","21:00","Beşiktaş","TUR","Crystal Palace","ENG",2,2),
 ("2026-10-22","21:00","Celtic","SCO","Celta","ESP",1,2),
 ("2026-10-22","21:00","Viktoria Plzeň","CZE","Levski Sofia","BUL",1,2),
 ("2026-10-22","21:00","Jagiellonia","POL","Anderlecht","BEL",0,3),
 ("2026-10-22","21:00","Lillestrøm","NOR","Real Sociedad","ESP",0,6),
 ("2026-10-22","21:00","Celje","SVN","Salzburg","AUT",2,2),
 ("2026-10-22","21:00","Olympiacos","GRE","Sparta Praha","CZE",1,0),
 ("2026-10-22","21:00","Omonia","CYP","Benfica","POR",1,4),
 ("2026-10-22","21:00","Hoffenheim","GER","Lyon","FRA",3,0),
 ("2026-11-04","21:00","Rennes","FRA","Olympiacos","GRE",0,0),
 ("2026-11-05","21:00","Milan","ITA","Ferencváros","HUN",0,2),
 ("2026-11-05","21:00","Sparta Praha","CZE","Bournemouth","ENG",1,3),
 ("2026-11-05","21:00","Crystal Palace","ENG","Hoffenheim","GER",1,1),
 ("2026-11-05","21:00","Lillestrøm","NOR","Viktoria Plzeň","CZE",0,1),
 ("2026-11-05","21:00","N.E.C. Nijmegen","NED","Omonia","CYP",3,1),
 ("2026-11-05","21:00","Levski Sofia","BUL","Jagiellonia","POL",1,0),
 ("2026-11-05","21:00","Real Sociedad","ESP","Lyon","FRA",1,1),
 ("2026-11-05","21:00","Anderlecht","BEL","Salzburg","AUT",2,0),
 ("2026-11-05","21:00","AZ Alkmaar","NED","Juventus","ITA",1,2),
 ("2026-11-05","21:00","Leverkusen","GER","Marseille","FRA",0,1),
 ("2026-11-05","21:00","Celtic","SCO","Beşiktaş","TUR",3,2),
 ("2026-11-05","21:00","Hapoel Beer-Sheva","ISR","OFI Crete","GRE",0,2),
 ("2026-11-05","21:00","Celta","ESP","Union SG","BEL",1,2),
 ("2026-11-05","21:00","Torreense","POR","Ararat-Armenia","ARM",3,2),
 ("2026-11-05","21:00","Sturm Graz","AUT","Celje","SVN",2,3),
 ("2026-11-05","21:00","Benfica","POR","Lech Poznań","POL",3,1),
 ("2026-11-05","21:00","Sunderland","ENG","GNK Dinamo","CRO",0,2),
 ("2026-11-26","18:45","Beşiktaş","TUR","Hapoel Beer-Sheva","ISR",None,None),
 ("2026-11-26","18:45","Salzburg","AUT","Ararat-Armenia","ARM",None,None),
 ("2026-11-26","18:45","Viktoria Plzeň","CZE","Benfica","POR",None,None),
 ("2026-11-26","18:45","GNK Dinamo","CRO","Leverkusen","GER",None,None),
 ("2026-11-26","18:45","Olympiacos","GRE","Milan","ITA",None,None),
 ("2026-11-26","18:45","Marseille","FRA","Levski Sofia","BUL",None,None),
 ("2026-11-26","18:45","Union SG","BEL","Lech Poznań","POL",None,None),
 ("2026-11-26","18:45","Celta","ESP","Bournemouth","ENG",None,None),
 ("2026-11-26","21:00","Sparta Praha","CZE","AZ Alkmaar","NED",None,None),
 ("2026-11-26","21:00","Crystal Palace","ENG","Real Sociedad","ESP",None,None),
 ("2026-11-26","18:45","Ferencváros","HUN","Celje","SVN",None,None),
 ("2026-11-26","21:00","Juventus","ITA","Omonia","CYP",None,None),
 ("2026-11-26","21:00","N.E.C. Nijmegen","NED","Rennes","FRA",None,None),
 ("2026-11-26","21:00","OFI Crete","GRE","Anderlecht","BEL",None,None),
 ("2026-11-26","21:00","Lyon","FRA","Lillestrøm","NOR",None,None),
 ("2026-11-26","21:00","Torreense","POR","Celtic","SCO",None,None),
 ("2026-11-26","21:00","Sunderland","ENG","Jagiellonia","POL",None,None),
 ("2026-11-26","21:00","Hoffenheim","GER","Sturm Graz","AUT",None,None),
 ("2026-12-10","18:45","AZ Alkmaar","NED","Sturm Graz","AUT",None,None),
 ("2026-12-10","18:45","Ararat-Armenia","ARM","N.E.C. Nijmegen","NED",None,None),
 ("2026-12-10","18:45","Hapoel Beer-Sheva","ISR","Juventus","ITA",None,None),
 ("2026-12-10","18:45","Jagiellonia","POL","Crystal Palace","ENG",None,None),
 ("2026-12-10","18:45","Marseille","FRA","Celta","ESP",None,None),
 ("2026-12-10","18:45","Omonia","CYP","Celtic","SCO",None,None),
 ("2026-12-10","18:45","Anderlecht","BEL","Hoffenheim","GER",None,None),
 ("2026-12-10","18:45","Rennes","FRA","GNK Dinamo","CRO",None,None),
 ("2026-12-10","18:45","Celje","SVN","Olympiacos","GRE",None,None),
 ("2026-12-10","21:00","Milan","ITA","Sunderland","ENG",None,None),
 ("2026-12-10","21:00","Bournemouth","ENG","Viktoria Plzeň","CZE",None,None),
 ("2026-12-10","21:00","Leverkusen","GER","Beşiktaş","TUR",None,None),
 ("2026-12-10","21:00","Salzburg","AUT","Sparta Praha","CZE",None,None),
 ("2026-12-10","21:00","Lech Poznań","POL","Ferencváros","HUN",None,None),
 ("2026-12-10","21:00","Lyon","FRA","Union SG","BEL",None,None),
 ("2026-12-10","21:00","Levski Sofia","BUL","Lillestrøm","NOR",None,None),
 ("2026-12-10","21:00","Real Sociedad","ESP","Torreense","POR",None,None),
 ("2026-12-10","21:00","Benfica","POR","OFI Crete","GRE",None,None),
]

_RE_DATE = re.compile(r"^\s+([A-Z][a-z]{2}) ([A-Z][a-z]{2}) (\d{1,2})(?: (\d{4}))?\s*$")
_RE_M = re.compile(r"^\s*(?:(\d{2}:\d{2})\s+)?(.+?)\s+\(([A-Z]{3})\)\s+v\s+(.+?)\s+\(([A-Z]{3})\)(?:\s+(\d+)-(\d+)(.*))?\s*$")
_MES = {m: i + 1 for i, m in enumerate(["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"])}

def parse_openfootball_cl(text: str) -> list:
    """Lee el formato de texto de openfootball/champions-league. Omite partidos con prórroga/penales (marcador ambiguo)."""
    cur = None; rows = []
    h = re.search(r"# Date\s+\w+ (\w+) (\d+) (\d{4})", text)
    y0 = int(h.group(3)) if h else pd.Timestamp.now().year        # año en que EMPIEZA la temporada
    for ln in text.splitlines():
        d = _RE_DATE.match(ln)
        if d:
            mo = _MES[d.group(2)]
            year = int(d.group(4)) if d.group(4) else (y0 if mo >= 7 else y0 + 1)
            cur = pd.Timestamp(year=year, month=mo, day=int(d.group(3)), tz="UTC"); continue
        m = _RE_M.match(ln)
        if m and cur is not None:
            hora, hn, hc, an, ac, gh, ga, rest = m.groups()
            if rest and ("a.e.t" in rest or "pen" in rest):
                continue
            rows.append({"date": cur, "hora": hora or "", "home": hn.strip(), "hc": hc, "away": an.strip(), "ac": ac,
                         "goals_h": None if gh is None else int(gh), "goals_a": None if ga is None else int(ga)})
    return rows

def fetch_ucl_raw() -> pd.DataFrame:
    """Todos los partidos de Champions (jugados y por jugar) de las temporadas configuradas + la tabla manual 2026-27."""
    rows = []
    for s in UCL_SEASONS:
        try:
            r = requests.get(f"{UCL_BASE}/{s}/cl.txt", timeout=25)
            if r.status_code == 200:
                rows += parse_openfootball_cl(r.text)
            elif s != UCL_SEASONS[-1]:
                print(f"  ⚠️ Champions {s}: HTTP {r.status_code}")
        except Exception as e:
            print(f"  ⚠️ Champions {s}: {e}")
    for f, hora, hn, hc, an, ac, gh, ga in UCL_2026_27:
        rows.append({"date": pd.Timestamp(f, tz="UTC"), "hora": hora, "home": hn, "hc": hc, "away": an, "ac": ac, "goals_h": gh, "goals_a": ga, "comp": "UCL"})
    for f, hora, hn, hc, an, ac, gh, ga in UEL_2026_27:
        rows.append({"date": pd.Timestamp(f, tz="UTC"), "hora": hora, "home": hn, "hc": hc, "away": an, "ac": ac, "goals_h": gh, "goals_a": ga, "comp": "UEL"})
    d = pd.DataFrame(rows)
    d["comp"] = d["comp"].fillna("UCL")
    d["_k"] = d["date"].dt.strftime("%Y-%m-%d") + "|" + d["home"].map(_norm_team) + "|" + d["away"].map(_norm_team)
    d = d.sort_values(["_k"]).drop_duplicates("_k", keep="last").drop(columns="_k")
    return d.sort_values("date").reset_index(drop=True)

def _clave(n):
    k = _norm_team(n); al = _ALIAS.get(k)
    return al[0].lower() if al else k


def completar_ucl_con_fd(ucl: pd.DataFrame, dias=25) -> pd.DataFrame:
    """La tabla de Champions (openfootball + tabla manual) no se actualiza a tiempo, así que los consejos de Champions nunca se cerraban.
    football-data.org (API_KEY_FD) trae los marcadores finales: se rellenan los partidos de esa tabla que aún no tienen resultado (se casan por fecha ±1 día y nombre parecido)."""
    if ucl is None or not len(ucl) or not API_KEY_FD:
        return ucl
    hoy = pd.Timestamp.now().normalize()
    data = _fd_get("https://api.football-data.org/v4/competitions/CL/matches",
                   params={"status": "FINISHED", "dateFrom": (hoy - pd.Timedelta(days=dias)).strftime("%Y-%m-%d"), "dateTo": (hoy + pd.Timedelta(days=1)).strftime("%Y-%m-%d")})
    ms = (data or {}).get("matches", [])
    if not ms:
        return ucl
    u = ucl.copy(); n = 0
    nh, na = u["home"].map(_norm_team), u["away"].map(_norm_team)
    for m in ms:
        sc = (m.get("score") or {}).get("fullTime") or {}
        if sc.get("home") is None or sc.get("away") is None:
            continue
        d = pd.to_datetime(m["utcDate"], utc=True).tz_localize(None).normalize()
        cerca = (u["date"].dt.tz_localize(None).dt.normalize() - d).abs() <= pd.Timedelta(days=1)
        h, a = _norm_team(m["homeTeam"]["name"]), _norm_team(m["awayTeam"]["name"])
        ok = cerca & nh.map(lambda x: difflib.SequenceMatcher(None, x, h).ratio() >= 0.75 or x in h or h in x) & na.map(lambda x: difflib.SequenceMatcher(None, x, a).ratio() >= 0.75 or x in a or a in x)
        if ok.any():
            i = u.index[ok][0]
            if pd.isna(u.at[i, "goals_h"]) or pd.isna(u.at[i, "goals_a"]):
                u.at[i, "goals_h"], u.at[i, "goals_a"] = int(sc["home"]), int(sc["away"]); n += 1
    if n:
        print(f" 🕒 {n} resultados de Champions completados desde football-data.org")
    return u

def alinear_nombres_ucl(raw: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """Pasa los nombres de Champions a los de football-data (misma entidad = misma fila de rating). Equipos de ligas fuera de las 8
    (Galatasaray, Brujas, Shakhtar…) conservan su nombre y forman el grupo 'OTROS'."""
    for k, v in {"atletico madrid": ("Ath Madrid",), "leipzig": ("RB Leipzig",), "real betis": ("Betis",), "sporting cp": ("Sp Lisbon",),
                 "psv": ("PSV Eindhoven",), "inter": ("Inter",), "borussia dortmund": ("Dortmund",), "bayern munchen": ("Bayern Munich",),
                 "eintracht frankfurt": ("Ein Frankfurt",), "olympique marseille": ("Marseille",), "benfica": ("Benfica",),
                 "sport lisboa benfica": ("Benfica",), "newcastle united": ("Newcastle",), "tottenham hotspur": ("Tottenham",),
                 "lille osc": ("Lille",), "racing club lens": ("Lens",), "sport lisboa e benfica": ("Benfica",),
                 "fc internazionale milano": ("Inter",), "internazionale milano": ("Inter",), "sporting clube de portugal": ("Sp Lisbon",),
                 "psv eindhoven": ("PSV Eindhoven",), "sl benfica": ("Benfica",)}.items():
        _ALIAS.setdefault(_norm_team(k), v)
    mapa = {}
    for cc, lg in UCL_COUNTRY_LEAGUE.items():
        nombres = set(raw.loc[raw["hc"] == cc, "home"]) | set(raw.loc[raw["ac"] == cc, "away"])
        if not nombres:
            continue
        known = history.loc[history["league_code"] == lg, ["home", "away"]].stack().unique()
        reps = {}
        for n in sorted(nombres):
            reps.setdefault(_clave(n), n)                # "Arsenal" y "Arsenal FC" son el mismo club
        m1 = _map_league(set(reps.values()), known)
        mapa[cc] = {n: m1[reps[_clave(n)]] for n in nombres if reps[_clave(n)] in m1}
    def f(n, cc):
        return mapa.get(cc, {}).get(n, re.sub(r"\s+", " ", n).strip())
    out = raw.copy()
    out["home_raw"], out["away_raw"] = out["home"], out["away"]
    out["home"] = [f(n, c) for n, c in zip(raw["home"], raw["hc"])]
    out["away"] = [f(n, c) for n, c in zip(raw["away"], raw["ac"])]
    sin = sorted({n for n, c in zip(raw["home"], raw["hc"]) if c in mapa and n not in mapa[c]} |
                 {n for n, c in zip(raw["away"], raw["ac"]) if c in mapa and n not in mapa[c]})
    if sin:
        print(f"  ℹ️ Champions: equipos de ligas cubiertas sin emparejar con el histórico (quedan con su nombre): {sin}")
    return out

print("✅ Datos de Champions listos")
