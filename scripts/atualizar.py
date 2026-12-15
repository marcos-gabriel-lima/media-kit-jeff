"""Atualiza os números públicos do canal no mídia kit (index.html e en.html).

Uso:
  YT_API_KEY=... python scripts/atualizar.py         busca na API do YouTube
  python scripts/atualizar.py --dados arquivo.json   usa dados salvos (teste)
  ... --studio arquivo.json                          dados do Studio salvos (teste)

Só troca o que está marcado com data-auto="...", o bloco /*auto*/ e o bloco /*studio*/.
Dados do Studio (público, 90 dias, mais vistos) vêm da API de Analytics quando existe a
autorização do dono do canal (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN); sem ela
ficam como estão. Se o Studio falhar, os números públicos seguem e o arquivo .studio-erro
avisa o workflow. Se os números públicos parecerem errados, o script para e nada é publicado.
"""
import base64, json, os, re, statistics, sys, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(RAIZ, "scripts", "config.json"), encoding="utf-8"))
BRT = timezone(timedelta(hours=-3))
MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
N = 30  # vídeos usados nas estatísticas


# ---------- busca ----------
def api(recurso, **params):
    params["key"] = os.environ["YT_API_KEY"]
    url = f"https://www.googleapis.com/youtube/v3/{recurso}?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def buscar():
    canal = CFG["canal"]
    st = api("channels", part="statistics", id=canal)["items"][0]["statistics"]
    if st.get("hiddenSubscriberCount"):
        sys.exit("ERRO: o número de inscritos está oculto no canal")
    ids = []
    for lista in ("UULF" + canal[2:], "UU" + canal[2:]):  # UULF = só vídeos longos
        try:
            itens = api("playlistItems", part="contentDetails", playlistId=lista, maxResults=50)["items"]
            ids = [i["contentDetails"]["videoId"] for i in itens]
            if ids:
                break
        except urllib.error.HTTPError:
            continue
    videos = []
    for v in api("videos", part="snippet,statistics", id=",".join(ids))["items"]:
        if v["snippet"].get("liveBroadcastContent") != "none":
            continue
        s = v["statistics"]
        videos.append({
            "id": v["id"], "titulo": v["snippet"]["title"], "data": v["snippet"]["publishedAt"],
            "views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
            "comentarios": int(s.get("commentCount", 0)),
        })
    videos.sort(key=lambda v: v["data"], reverse=True)
    dest = api("videos", part="statistics", id=CFG["destaque"])["items"]
    return {"inscritos": int(st["subscriberCount"]), "total": int(st["viewCount"]), "videos": videos,
            "shorts": buscar_shorts(canal),
            "destaque": int(dest[0]["statistics"]["viewCount"]) if dest else None}


def titulos_api(ids):
    """Títulos originais dos vídeos (para os mais vistos do Studio)."""
    if not ids or not os.environ.get("YT_API_KEY"):
        return {}
    return {v["id"]: v["snippet"]["title"] for v in api("videos", part="snippet", id=",".join(ids))["items"]}


def buscar_shorts(canal):
    """Views dos 20 Shorts mais recentes (playlist UUSH). Se falhar, o número antigo fica."""
    try:
        itens = api("playlistItems", part="contentDetails", playlistId="UUSH" + canal[2:], maxResults=50)["items"]
        ids = [i["contentDetails"]["videoId"] for i in itens]
        vs = api("videos", part="snippet,statistics", id=",".join(ids))["items"]
    except Exception as e:
        print("AVISO: não consegui buscar os Shorts:", e)
        return []
    vs.sort(key=lambda v: v["snippet"]["publishedAt"], reverse=True)
    return [int(v["statistics"].get("viewCount", 0)) for v in vs[:20]]


def miniatura(vid):
    with urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg", timeout=30) as r:
        return base64.b64encode(r.read()).decode()


# ---------- formatos ----------
def k(v, lang):  # 12600 -> 12,6 mil / 12.6K
    x = round(v / 1000, 1)
    s = f"{x:.1f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") + " mil" if lang == "pt" else s + "K"


def inteiro(v, lang):
    s = f"{v:,}"
    return s.replace(",", ".") if lang == "pt" else s


def pct(v, lang):
    s = f"{v:.1f}%"
    return s.replace(".", ",") if lang == "pt" else s


def data(d, lang):
    return d.strftime("%d/%m/%Y") if lang == "pt" else f"{MESES[d.month - 1]} {d.day}, {d.year}"


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def limpar_titulo(t):
    """Título do YouTube em CAIXA ALTA -> frase curta para o kit."""
    t = re.split(r"\s[|•–-]\s|\|", t)[0]
    t = re.sub(r"\(.*?(\)|$)|\[.*?(\]|$)", "", t)
    t = re.sub(r"\b[kK]{3,}\b", "", t)
    partes = [p.strip() for p in re.split(r"[!?]+", t) if p.strip()]
    t = partes[0] if partes else t
    if len(t) < 14 and len(partes) > 1:
        t = f"{t}: {partes[1]}"
    t = re.sub(r"\s+", " ", t).strip(" :,.-")
    if t.isupper() or sum(c.isupper() for c in t) > len(t) / 2:
        t = t.lower()
        t = t[0].upper() + t[1:]
        for nome in CFG["nomes"]:
            t = re.sub(rf"\b{re.escape(nome.lower())}\b", nome, t, flags=re.I)
    if len(t) > 60:
        t = t[:60].rsplit(" ", 1)[0] + "…"
    return t


# ---------- cálculo ----------
def calcular(d, agora):
    vs = d["videos"][:N]
    if d["inscritos"] < 1000 or d["total"] < 100000 or len(vs) < N:
        sys.exit(f"ERRO: dados suspeitos (inscritos={d['inscritos']}, total={d['total']}, vídeos={len(vs)})")
    views = [v["views"] for v in vs]
    mediana, media = statistics.median(views), statistics.mean(views)
    # cada vídeo conta para o primeiro jogo citado no título ("Dokev ... rival de Ananta" = Dokev)
    por_jogo = {}
    for v in vs:
        t = sem_acento(v["titulo"])
        citados = [(t.find(j["busca"]), i) for i, j in enumerate(CFG["jogos"]) if j["busca"] in t]
        if citados:
            por_jogo.setdefault(min(citados)[1], []).append(v)
    i_jogo = max(por_jogo, key=lambda i: len(por_jogo[i]))
    jogo, ids_jogo = CFG["jogos"][i_jogo], por_jogo[i_jogo]
    ult5 = d["videos"][:5]
    eng = sum(v["likes"] + v["comentarios"] for v in ult5) / max(1, sum(v["views"] for v in ult5)) * 100
    return dict(mediana=mediana, media=media, acima10=sum(v >= 10000 for v in views), jogo=jogo,
                jogo_n=len(ids_jogo), jogo_views=sum(v["views"] for v in ids_jogo), eng=eng,
                ult5=ult5, shorts=statistics.median(d["shorts"]) if len(d.get("shorts", [])) >= 10 else None)


def textos(d, c, lang, agora):
    pt = lang == "pt"
    j, n = c["jogo"], c["jogo_n"]
    if pt:
        jogo = f"{'vídeos recentes' if n != 1 else 'vídeo recente'} sobre {j['pt']}, com {k(c['jogo_views'], 'pt')} visualizações"
        ref = (f"A referência de 4 mil fica abaixo da mediana dos últimos {N} vídeos ({k(c['mediana'], 'pt')})."
               if c["mediana"] >= 4000 else f"A mediana dos últimos {N} vídeos está em {k(c['mediana'], 'pt')}.")
    else:
        jogo = f"recent {'videos cover' if n != 1 else 'video covers'} {j['en']}, totaling {k(c['jogo_views'], 'en')} views"
        ref = (f"The 4K benchmark sits below the median of the last {N} videos ({k(c['mediana'], 'en')})."
               if c["mediana"] >= 4000 else f"The median of the last {N} videos is {k(c['mediana'], 'en')}.")
    de = "de" if pt else "of"
    return {
        "date": data(agora, lang), "subs": k(d["inscritos"], lang),
        "refnote": ref, "total": inteiro(d["total"], lang), "median": k(c["mediana"], lang),
        "mean": k(c["media"], lang), "over10k": f"{c['acima10']} {de} {N}",
        "game_n": f"{n} {de} {N}", "game_txt": jogo, "eng": pct(c["eng"], lang),
        **({"shorts": k(c["shorts"], lang)} if c["shorts"] else {}),
        **({"dest": k(d["destaque"], lang)} if d.get("destaque") else {}),
    }


# ---------- escrita ----------
def esc(s):  # também vale dentro de strings JS entre aspas simples
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


def aplicar(html, t, c, d, lang, thumbs, st=None, nomes=None):
    if st:
        t = {**t, **studio.textos(st, lang, k, inteiro)}
    for chave, valor in t.items():
        padrao = re.compile(rf'(<(\w+)[^>]*\bdata-auto="{chave}"[^>]*>)(.*?)(</\2>)', re.S)
        html, qtd = padrao.subn(lambda m: m.group(1) + esc(valor) + m.group(4), html)
        if qtd == 0:
            sys.exit(f"ERRO: marcador data-auto=\"{chave}\" não encontrado")
    html, qtd = re.subn(r'(<meta property="og:description" content="[^"]*?)\d+(?:[.,]\d)?(?: mil|K)( (?:inscritos|subscribers))',
                        lambda m: m.group(1) + t["subs"] + m.group(2), html)
    assert qtd == 1, "og:description"
    if st:
        if lang == "pt":
            og = (r'(público )[\d,]+%( no Brasil e )\d+%( maior)', t["br"], t["adult"])
        else:
            og = (r'(, )[\d.]+%( of viewers in Brazil, )\d+%( aged 18)', t["br"], t["adult"])
        html, qtd = re.subn(og[0], lambda m: m.group(1) + og[1] + m.group(2) + og[2] + m.group(3), html)
        assert qtd == 1, "og:description (Studio)"
        titulo = lambda vid: (CFG["titulos"].get(vid, {}).get(lang)
                              or limpar_titulo((nomes or {}).get(vid, vid)))
        html, qtd = re.subn(r"/\*studio\*/.*?/\*/studio\*/", lambda m: studio.bloco(st, lang, titulo), html, flags=re.S)
        assert qtd == 1, "bloco /*studio*/"
    linhas = []
    for v in c["ult5"]:
        titulo = CFG["titulos"].get(v["id"], {}).get(lang) or limpar_titulo(v["titulo"])
        linhas.append([v["id"], titulo, v["views"], v["likes"], v["comentarios"]])
    bloco = ("/*auto*/const TH=" + json.dumps(thumbs) + ";\nconst vids="
             + json.dumps(linhas, ensure_ascii=False).replace("</", "<\\/") + ";/*/auto*/")
    html, qtd = re.subn(r"/\*auto\*/.*?/\*/auto\*/", lambda m: bloco, html, flags=re.S)
    assert qtd == 1, "bloco /*auto*/"
    return html


def main():
    agora = datetime.now(BRT)
    if "--dados" in sys.argv:
        d = json.load(open(sys.argv[sys.argv.index("--dados") + 1], encoding="utf-8"))
    else:
        d = buscar()
    c = calcular(d, agora)
    st, erro = None, os.path.join(RAIZ, ".studio-erro")
    if os.path.exists(erro):
        os.remove(erro)
    if "--studio" in sys.argv:
        st = json.load(open(sys.argv[sys.argv.index("--studio") + 1], encoding="utf-8"))
    elif studio.autorizado():
        try:
            st = studio.buscar(agora.date())
            studio.validar(st)
        except Exception as e:
            print("AVISO: dados do Studio não atualizados:", e)
            open(erro, "w", encoding="utf-8").write(str(e))
            st = None
    else:
        print("Studio: sem autorização do canal, dados de público e 90 dias continuam manuais.")
    nomes = titulos_api([vid for vid, _ in st["top"] if vid not in CFG["titulos"]]) if st and "--dados" not in sys.argv else {}
    arquivos = {"pt": os.path.join(RAIZ, "index.html"), "en": os.path.join(RAIZ, "en.html")}
    atual = open(arquivos["pt"], encoding="utf-8").read()
    velhas = json.loads(re.search(r"/\*auto\*/const TH=(\{.*?\});", atual, re.S).group(1))
    precisa = list(dict.fromkeys(CFG["miniaturas_fixas"] + [v["id"] for v in c["ult5"]]))
    thumbs = {i: velhas[i] if i in velhas else miniatura(i) for i in precisa}
    for lang, f in arquivos.items():
        html = open(f, encoding="utf-8").read()
        novo = aplicar(html, textos(d, c, lang, agora), c, d, lang, thumbs, st, nomes)
        open(f, "w", encoding="utf-8", newline="").write(novo)
    t = textos(d, c, "pt", agora)
    print(f"inscritos {t['subs']} | total {t['total']} | mediana {t['median']} | média {t['mean']} | "
          f"+10 mil {t['over10k']} | {t['game_n']} {c['jogo']['pt']} | engajamento {t['eng']}")
    if st:
        ts = studio.textos(st, "pt", k, inteiro)
        print(f"Studio {ts['range']} | 90 dias {ts['v90']} | pico {ts['peak']} | Brasil {ts['br']} | "
              f"18+ {ts['adult']} | masculino {ts['male']}")
    if c["mediana"] < 4000:
        print("AVISO: a mediana caiu abaixo da referência de 4 mil views do kit. Vale revisar esse número.")


if __name__ == "__main__":
    main()
