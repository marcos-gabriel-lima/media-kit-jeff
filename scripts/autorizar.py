"""Pega a autorização do dono do canal para o robô ler os dados do YouTube Studio.

Roda no computador do Gabriel, uma vez só. Nada aqui é publicado.

1. Salve o JSON do cliente OAuth (tipo "App para computador") baixado do Google Cloud em
   ../segredos/cliente.json (pasta FORA do repositório).
2. python scripts/autorizar.py link
   -> mostra o link para mandar ao Jeff.
3. O Jeff abre, entra com a conta do canal, clica em Avançado > Acessar e Permitir.
   O navegador dele vai para uma página que "não abre" (127.0.0.1). Ele copia o endereço
   inteiro dessa página e manda para você (vale por poucos minutos).
4. python scripts/autorizar.py trocar "ENDEREÇO-QUE-O-JEFF-MANDOU"
   -> confere se é o canal certo e grava ../segredos/para-o-github.txt com os 3 segredos.
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
SEGREDOS = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "segredos")
CFG = json.load(open(os.path.join(AQUI, "config.json"), encoding="utf-8"))
REDIRECT = "http://127.0.0.1:8080"
ESCOPOS = "https://www.googleapis.com/auth/yt-analytics.readonly https://www.googleapis.com/auth/youtube.readonly"


def cliente():
    caminho = os.path.join(SEGREDOS, "cliente.json")
    if not os.path.exists(caminho):
        sys.exit(f"Não achei {caminho}. Baixe o JSON do cliente OAuth no Google Cloud e salve com esse nome.")
    c = json.load(open(caminho, encoding="utf-8"))
    c = c.get("installed") or c.get("web") or c
    return c["client_id"], c["client_secret"]


def link():
    cid, _ = cliente()
    print("https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": ESCOPOS,
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true",
    }))


def trocar(colado):
    cid, segredo = cliente()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(colado.strip()).query)
    if "error" in q:
        sys.exit(f"O Google devolveu erro: {q['error'][0]} (o Jeff pode ter negado a permissão).")
    codigo = (q.get("code") or [colado.strip()])[0]
    corpo = urllib.parse.urlencode({"code": codigo, "client_id": cid, "client_secret": segredo,
                                    "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode()
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", corpo, timeout=30) as r:
            tok = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Não deu para trocar o código ({e.code}): {e.read().decode()[:200]}. "
                 "O código vale poucos minutos e só funciona uma vez: gere o link de novo.")
    if "refresh_token" not in tok:
        sys.exit("O Google não mandou o refresh token. Gere o link de novo e peça para o Jeff autorizar outra vez.")
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    with urllib.request.urlopen(urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers=h), timeout=30) as r:
        canais = json.load(r).get("items", [])
    ids = [c["id"] for c in canais]
    if CFG["canal"] not in ids:
        nomes = ", ".join(c["snippet"]["title"] for c in canais) or "nenhum canal"
        sys.exit(f"Autorização de outra conta ({nomes}). O Jeff precisa escolher a conta/canal do Rhap.")
    os.makedirs(SEGREDOS, exist_ok=True)
    with open(os.path.join(SEGREDOS, "para-o-github.txt"), "w", encoding="utf-8") as f:
        f.write("Crie estes 3 segredos em github.com/marcos-gabriel-lima/media-kit-jeff/settings/secrets/actions\n\n"
                f"YT_CLIENT_ID\n{cid}\n\nYT_CLIENT_SECRET\n{segredo}\n\nYT_REFRESH_TOKEN\n{tok['refresh_token']}\n")
    print(f"OK: autorização do canal {canais[ids.index(CFG['canal'])]['snippet']['title']} confirmada.")
    print("Os 3 segredos estão em segredos/para-o-github.txt (não mande esse arquivo para ninguém).")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "link":
        link()
    elif len(sys.argv) >= 3 and sys.argv[1] == "trocar":
        trocar(sys.argv[2])
    else:
        print(__doc__)
