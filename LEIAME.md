# Mídia kit do Rhap

Site: https://rhap-midiakit.vercel.app (PT) e /en.html (EN), com os PDFs na raiz.

## Atualização automática
Todo dia às 6h (Brasília) o GitHub Actions roda `scripts/atualizar.py`, que busca na API do YouTube
os números públicos do canal e atualiza `index.html`, `en.html` e os dois PDFs. Se algo mudou, ele
faz commit e a Vercel publica sozinha. Para rodar na hora: aba Actions > Atualizar mídia kit > Run workflow.

Atualiza sozinho: inscritos, visualizações totais, mediana e média dos últimos 30 vídeos, quantos
passaram de 10 mil, jogo mais coberto, últimos 5 vídeos (miniatura, views, curtidas, comentários),
engajamento e as datas de atualização.

Também atualiza as visualizações do vídeo destaque (título da seção do YouTube) e a mediana dos Shorts.

Dados do YouTube Studio (90 dias, pico por dia, mais vistos, idade, gênero, países): automáticos quando
existem os segredos YT_CLIENT_ID, YT_CLIENT_SECRET e YT_REFRESH_TOKEN (autorização do dono do canal,
feita com `scripts/autorizar.py`). Sem eles, ficam como estão. Se a autorização for removida, os números
públicos continuam atualizando e o workflow falha no último passo para avisar por e-mail.

Continua manual (editar o HTML): a referência de 4 mil views, 6 vídeos por semana, formatos, marcas e textos.

Títulos dos vídeos: o robô resume o título do YouTube. Para escolher o texto (ou traduzir no inglês),
adicione o ID do vídeo em `titulos` no `scripts/config.json`.

Se a API falhar ou os números parecerem errados, o robô para e nada é publicado; o GitHub avisa por e-mail.

Segredos (Settings > Secrets and variables > Actions): `YT_API_KEY` e, para o Studio, os 3 acima.

Teste local: `python scripts/atualizar.py --dados arquivo.json [--studio studio.json]`.
