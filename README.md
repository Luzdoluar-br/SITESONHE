# SITESONHE · site do SONHE

Site estático da comunidade SONHE (HTML, CSS e um JS minúsculo). Sem banco, sem cookies, sem rastreio e sem dados ao vivo: o que está na pasta `public/` é o que vai ao ar.

Páginas: início, comunidade, Madotsuki (bot e comandos), Subúrbio (mundo e biblioteca de estruturas), regras e estado do projeto. O texto diz com clareza o que está pronto e o que **não foi testado** (o Subúrbio tem 23 de 300 estruturas e nada foi testado dentro do Minecraft).

> Tudo do SONHE fica em `SONHEMINE` (projeto) e `SITESONHE` (este site). Não misture com os outros projetos.

## Estrutura
```
public/            o site pronto (o servidor serve esta pasta)
  index.html, comunidade/, madotsuki/, suburbio/, regras/, estado/, 404.html   GERADOS: não edite à mão
  css/site.css, js/site.js, favicon.svg, img/suburbio/*.webp                   editáveis
src/
  base.html        a casca (cabeçalho, rodapé, CSP)
  paginas/*.html   o miolo de cada página (1ª linha: <!--pagina {...}--> com rota, título e descrição)
  config.json      nome, convite do Discord, endereço do site, links do GitHub
data/              suburbio.json e madotsuki.json (gerados a partir do SONHEMINE)
tools/gerar.py             monta public/ a partir de src/ e data/
tools/atualizar_dados.py   lê o SONHEMINE (pasta ao lado) e atualiza data/ e as imagens
server.py          servidor da biblioteca padrão do Python (usado no Railway)
tests/test_site.py 32 testes: links, acessibilidade, política de conteúdo, honestidade, servidor
```

## Editar
1. Mude o texto em `src/paginas/*.html` (ou o estilo em `public/css/site.css`).
2. `python tools/gerar.py` (reescreve os `index.html`; `--conferir` só confere se estão em dia).
3. `python -m pytest -q` (precisa de `pip install -r requirements-dev.txt`).

Os blocos `{{@comandos_publicos}}`, `{{@catalogo_lista}}`, `{{@galeria}}` etc. são preenchidos a partir de `data/`.

### Quando o Subúrbio ou a Madotsuki mudarem
`python tools/atualizar_dados.py` (precisa de `../SONHEMINE` e `../ANUBIS/tools`), depois `python tools/gerar.py`.

## Colocar o convite do Discord
O site **não inventa convite**. Quando você quiser publicar o link, ponha em `src/config.json`:
```json
"convite_discord": "<o link>",
"site_url": "https://<endereço do site>"
```
e rode `python tools/gerar.py`. Com o convite, os botões «Entrar no Discord» aparecem; com `site_url`, o site ganha `canonical` e `sitemap.xml`. Sem eles, o site mostra «Como entrar» e pede para falar com alguém da comunidade.

## Subir no Railway
1. New Project → Deploy from GitHub → este repositório.
2. Não precisa de variáveis. O `railway.json` já inicia com `python server.py` e usa `/saude` como health check.
3. Em Settings → Networking, gere o domínio público.
4. Rodar local: `python server.py` (porta 8000, ou a de `PORT`).

O servidor manda cabeçalhos de segurança (CSP restrita a `'self'`, `nosniff`, sem frames), nunca sai da pasta `public/` e responde 404 com a página própria.

## Limites
- Estático: não mostra status ao vivo do servidor de Minecraft nem quem está online (isso exigiria uma API do bot).
- Os links do rodapé e de «Baixar e testar» apontam para os repositórios `SITESONHE` e `SONHEMINE` no GitHub.
- As imagens do Subúrbio vêm do renderizador de conferência do gerador, **não são prints do jogo**.
