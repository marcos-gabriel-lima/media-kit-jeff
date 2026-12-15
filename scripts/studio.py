"""Dados do YouTube Studio pela API de Analytics (precisa da autorização do dono do canal).

Variáveis de ambiente: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
Sem elas, nada aqui roda e os dados manuais do kit ficam como estão.
"""
import json, os, urllib.parse, urllib.request
from datetime import date, timedelta

IDADES = ["13-17", "18-24", "25-34", "35-44", "45-54", "55-64", "65-"]
LUSOFONOS = ["PT", "AO", "MZ", "CV", "GW", "ST", "TL"]
PAISES = {
    "BR": ("Brasil", "Brazil"), "PT": ("Portugal", "Portugal"), "US": ("EUA", "United States"),
    "AO": ("Angola", "Angola"), "MZ": ("Moçambique", "Mozambique"), "CV": ("Cabo Verde", "Cape Verde"),
    "GW": ("Guiné-Bissau", "Guinea-Bissau"), "ST": ("São Tomé e Príncipe", "São Tomé and Príncipe"),
    "TL": ("Timor-Leste", "Timor-Leste"), "MX": ("México", "Mexico"), "JP": ("Japão", "Japan"),
    "ES": ("Espanha", "Spain"), "AR": ("Argentina", "Argentina"), "IN": ("Índia", "India"),
    "GB": ("Reino Unido", "United Kingdom"), "FR": ("França", "France"), "DE": ("Alemanha", "Germany"),
    "IT": ("Itália", "Italy"), "CA": ("Canadá", "Canada"), "PY": ("Paraguai", "Paraguay"),
    "UY": ("Uruguai", "Uruguay"), "CL": ("Chile", "Chile"), "CO": ("Colômbia", "Colombia"),
    "PE": ("Peru", "Peru"), "BO": ("Bolívia", "Bolivia"), "VE": ("Venezuela", "Venezuela"),
    "ID": ("Indonésia", "Indonesia"), "PH": ("Filipinas", "Philippines"), "RU": ("Rússia", "Russia"),
    "CN": ("China", "China"), "KR": ("Coreia do Sul", "South Korea"), "IE": ("Irlanda", "Ireland"),
    "CH": ("Suíça", "Switzerland"), "NL": ("Países Baixos", "Netherlands"), "BE": ("Bélgica", "Belgium"),
    "AU": ("Austrália", "Australia"), "TR": ("Turquia", "Turkey"), "PL": ("Polônia", "Poland"),
}
MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def autorizado():
    return all(os.environ.get(v) for v in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def _token():
    corpo = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token",
    }).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", corpo, timeout=30) as r:
        return json.load(r)["access_token"]


def _relatorio(tok, **p):
    p = {"ids": "channel==MINE", **p}
    url = "https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(p)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("rows") or []


def buscar(hoje):
    """Devolve os dados brutos do Studio (mesmo formato usado no teste com --studio)."""
    tok = _token()
    dias = _relatorio(tok, startDate=str(hoje - timedelta(days=100)), endDate=str(hoje - timedelta(days=1)),
                      metrics="views", dimensions="day", sort="day")
    com_dados = [d for d, v in dias if v > 0]
    if not com_dados:
        raise RuntimeError("a API de Analytics não devolveu visualizações por dia")
    fim = date.fromisoformat(com_dados[-1])
    ini90, ini28 = fim - timedelta(days=89), fim - timedelta(days=27)
    janela = [v for d, v in dias if ini90 <= date.fromisoformat(d) <= fim]
    top = _relatorio(tok, startDate=str(ini90), endDate=str(fim), metrics="views",
                     dimensions="video", sort="-views", maxResults=4)
    demo = _relatorio(tok, startDate=str(ini28), endDate=str(fim), metrics="viewerPercentage",
                      dimensions="ageGroup,gender")
    paises = _relatorio(tok, startDate=str(ini90), endDate=str(fim), metrics="views",
                        dimensions="country", sort="-views", maxResults=25)
    idade = {a: 0.0 for a in IDADES}
    genero = {}
    for g_idade, g_gen, p in demo:
        idade[g_idade.replace("age", "")] = idade.get(g_idade.replace("age", ""), 0) + p
        genero[g_gen] = genero.get(g_gen, 0) + p
    total_p = sum(v for _, v in paises) or 1
    return {
        "inicio": str(ini90), "fim": str(fim), "v90": sum(janela), "pico": max(janela),
        "top": [[vid, v] for vid, v in top],
        "idade": idade, "genero": genero,
        "paises": [[c, v / total_p * 100] for c, v in paises],
    }


def validar(s):
    soma_idade = sum(s["idade"].values())
    if s["v90"] < 1000 or len(s["top"]) < 2 or not s["paises"] or not 95 <= soma_idade <= 105:
        raise RuntimeError(f"dados do Studio suspeitos (v90={s['v90']}, idade={soma_idade:.1f}%)")


# ---------- textos ----------
def _pct(v, lang, casas=1):
    s = f"{v:.{casas}f}%"
    return s.replace(".", ",") if lang == "pt" else s


def _lista(nomes, lang):
    if len(nomes) == 1:
        return nomes[0]
    return ", ".join(nomes[:-1]) + (" e " if lang == "pt" else " and ") + nomes[-1]


def _periodo(a, b, lang):
    if lang == "pt":
        return f"{a:%d/%m} a {b:%d/%m/%Y}" if a.year == b.year else f"{a:%d/%m/%Y} a {b:%d/%m/%Y}"
    ma, mb = MESES[a.month - 1], MESES[b.month - 1]
    return (f"{ma} {a.day} – {mb} {b.day}, {b.year}" if a.year == b.year
            else f"{ma} {a.day}, {a.year} – {mb} {b.day}, {b.year}")


def textos(s, lang, k, inteiro):
    pt = lang == "pt"
    pa = dict((c, p) for c, p in s["paises"])
    maior = max(IDADES, key=lambda a: s["idade"].get(a, 0))
    if maior == "65-":
        faixa = "A maior faixa tem 65 anos ou mais." if pt else "The largest age group is 65 and over."
    else:
        a, b = maior.split("-")
        faixa = f"A maior faixa tem de {a} a {b} anos." if pt else f"The largest age group is {a} to {b}."
    luso = [(c, pa[c]) for c in LUSOFONOS if pa.get(c, 0) >= 0.05]
    luso.sort(key=lambda x: -x[1])
    frase = faixa
    if luso:
        soma = sum(p for _, p in luso)
        nomes = _lista([PAISES[c][0 if pt else 1] for c, _ in luso], lang)
        frase += (f" Fora do Brasil, mais {_pct(soma, lang)} vêm de {nomes}, também de língua portuguesa." if pt
                  else f" Outside Brazil, another {_pct(soma, lang)} watch from {nomes}, also Portuguese-speaking.")
    g = s["genero"]
    return {
        "br": _pct(pa.get("BR", 0), lang), "adult": _pct(100 - s["idade"].get("13-17", 0), lang, 0),
        "range": _periodo(date.fromisoformat(s["inicio"]), date.fromisoformat(s["fim"]), lang),
        "v90": inteiro(s["v90"], lang), "peak": k(s["pico"], lang), "pub": frase,
        "male": _pct(g.get("male", 0), lang, 0), "female": _pct(g.get("female", 0), lang, 0),
    }


def bloco(s, lang, titulo):
    """Bloco JS com os mais vistos, idade e países. titulo(id) devolve o rótulo do vídeo."""
    pt = lang == "pt"
    top = [[titulo(vid), vid, round(v / 1000, 1)] for vid, v in s["top"]]
    rot = {"65-": "65+"}
    age = [[rot.get(a, a.replace("-", "–")), round(s["idade"].get(a, 0), 1)] for a in IDADES]
    geo = [[PAISES.get(c, (c, c))[0 if pt else 1], round(p, 1)] for c, p in s["paises"][:7]]
    j = lambda x: json.dumps(x, ensure_ascii=False).replace("</", "<\\/")
    return f"/*studio*/const top={j(top)};\nconst age={j(age)};\nconst geo={j(geo)};/*/studio*/"
