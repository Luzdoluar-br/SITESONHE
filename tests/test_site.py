"""Confere o site gerado: arquivos em dia, links, acessibilidade básica, política de conteúdo, honestidade e o servidor."""
from __future__ import annotations

import http.client
import re
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
sys.path.insert(0, str(RAIZ))

import gerar  # noqa: E402
import server  # noqa: E402

PUBLIC = RAIZ / "public"
PAGINAS = sorted(PUBLIC.rglob("*.html"))
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⬆]")


class Lido(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.ids: set[str] = set()
        self.h1 = 0
        self.texto: list[str] = []
        self._ignora = 0

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        a = dict(attrs)
        self.tags.append((tag, a))
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag in ("script", "style"):
            self._ignora += 1

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in ("script", "style"):
            self._ignora -= 1

    def handle_data(self, data):  # noqa: ANN001
        if not self._ignora:
            self.texto.append(data)


def ler(caminho: Path) -> Lido:
    p = Lido()
    p.feed(caminho.read_text(encoding="utf-8"))
    return p


def rota_para_arquivo(rota: str) -> Path | None:
    rota = rota.split("#", 1)[0].split("?", 1)[0]
    alvo = PUBLIC / rota.lstrip("/")
    if rota.endswith("/") or rota == "":
        alvo = alvo / "index.html"
    return alvo if alvo.is_file() else None


def test_ha_paginas():
    nomes = {str(p.relative_to(PUBLIC)).replace("\\", "/") for p in PAGINAS}
    assert {"index.html", "comunidade/index.html", "madotsuki/index.html", "suburbio/index.html", "regras/index.html", "estado/index.html", "404.html"} <= nomes


def test_arquivos_gerados_em_dia():
    velhos = [str(p.relative_to(RAIZ)) for p, t in gerar.montar().items() if not p.exists() or p.read_text(encoding="utf-8") != t]
    assert not velhos, f"rode `python tools/gerar.py`: {velhos}"


@pytest.mark.parametrize("pagina", PAGINAS, ids=lambda p: str(p.relative_to(PUBLIC)))
def test_estrutura_da_pagina(pagina):
    lido = ler(pagina)
    html = pagina.read_text(encoding="utf-8")
    assert lido.h1 == 1, "uma página precisa de exatamente um h1"
    assert re.search(r"<title>[^<]{3,}</title>", html)
    assert 'name="description"' in html and 'lang="pt-BR"' in html
    assert 'name="viewport"' in html
    assert "Content-Security-Policy" in html


@pytest.mark.parametrize("pagina", PAGINAS, ids=lambda p: str(p.relative_to(PUBLIC)))
def test_sem_inline_e_imagens_acessiveis(pagina):
    lido = ler(pagina)
    for tag, a in lido.tags:
        assert not (tag == "script" and not a.get("src")), "script inline"
        assert tag != "style", "style inline"
        assert "style" not in a, "atributo style"
        assert not any(k.startswith("on") for k in a), "manipulador inline"
        if tag == "img":
            assert a.get("alt"), f"imagem sem alt: {a.get('src')}"
            assert a.get("width") and a.get("height"), f"imagem sem tamanho: {a.get('src')}"
        if tag == "a" and a.get("href", "").startswith("http"):
            assert "noopener" in (a.get("rel") or ""), f"link externo sem rel=noopener: {a['href']}"


@pytest.mark.parametrize("pagina", PAGINAS, ids=lambda p: str(p.relative_to(PUBLIC)))
def test_links_internos_existem(pagina):
    lido = ler(pagina)
    for tag, a in lido.tags:
        ref = a.get("href") if tag in ("a", "link") else a.get("src") if tag in ("img", "script") else None
        if not ref or ref.startswith(("http://", "https://", "mailto:", "data:")):
            continue
        assert ref.startswith("/") or ref.startswith("#"), f"link relativo frágil: {ref}"
        if ref.startswith("#"):
            assert ref[1:] in lido.ids, f"âncora inexistente: {ref}"
            continue
        alvo = rota_para_arquivo(ref)
        assert alvo, f"link quebrado: {ref}"
        if "#" in ref:
            assert ref.split("#", 1)[1] in ler(alvo).ids, f"âncora inexistente: {ref}"


def test_politica_de_conteudo():
    for pagina in PAGINAS:
        bruto = pagina.read_text(encoding="utf-8")
        assert not EMOJI.search(bruto), f"emoji em {pagina.name}"
        assert "discord.gg" not in bruto and "discord.com/invite" not in bruto, "convite do Discord no HTML"
        assert not re.search(r"\bVIP\b", bruto)
    cfg = (RAIZ / "src" / "config.json").read_text(encoding="utf-8")
    assert "discord.gg" not in cfg or '"convite_discord": ""' not in cfg  # só entra convite se o dono pôr de propósito


def test_honestidade_do_suburbio():
    html = (PUBLIC / "suburbio" / "index.html").read_text(encoding="utf-8")
    assert "Nada foi testado dentro do Minecraft ainda" in html
    import json
    sub = json.loads((RAIZ / "data" / "suburbio.json").read_text(encoding="utf-8"))
    assert f'{sub["atual"]} de {sub["meta"]}' in html          # o número vem do dado, nunca fixo no teste
    assert "não prints do jogo" in html
    assert f'<strong>{sub["meta"] - sub["atual"]} estruturas</strong>' in html   # "faltam N" também bate com o dado


def test_dados_batem_com_a_tabela():
    import json
    sub = json.loads((RAIZ / "data" / "suburbio.json").read_text(encoding="utf-8"))
    assert sub["atual"] == len(sub["estruturas"]) == sum(c["atual"] for c in sub["categorias"])
    html = (PUBLIC / "suburbio" / "index.html").read_text(encoding="utf-8")
    for e in sub["estruturas"]:
        assert e["id"] in html
    for g in sub["galeria"]:
        assert (PUBLIC / g["arquivo"].lstrip("/")).is_file()


# ----------------------------------------------------------------- servidor
@pytest.fixture(scope="module")
def porta():
    srv = server.criar(0, "127.0.0.1")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def pedir(porta: int, caminho: str, metodo: str = "GET"):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
    c.request(metodo, caminho)
    r = c.getresponse()
    corpo = r.read()
    return r, corpo


def test_servidor_serve_inicio_com_cabecalhos(porta):
    r, corpo = pedir(porta, "/")
    assert r.status == 200 and b"SONHE" in corpo
    assert "default-src 'self'" in r.getheader("Content-Security-Policy")
    assert r.getheader("X-Content-Type-Options") == "nosniff"
    assert r.getheader("Cache-Control") == "no-cache"


def test_servidor_tipos_e_cache(porta):
    r, _ = pedir(porta, "/img/suburbio/house-001.webp")
    assert r.status == 200 and r.getheader("Content-Type") == "image/webp"
    assert "max-age=86400" in r.getheader("Cache-Control")
    r, _ = pedir(porta, "/css/site.css")
    assert r.getheader("Content-Type").startswith("text/css")


def test_servidor_redireciona_pasta_sem_barra(porta):
    r, _ = pedir(porta, "/comunidade")
    assert r.status in (301, 302) and r.getheader("Location").endswith("/comunidade/")


def test_servidor_404_usa_a_pagina_propria(porta):
    r, corpo = pedir(porta, "/nao-existe/")
    assert r.status == 404 and b"Esta passagem n" in corpo


def test_servidor_nao_sai_da_pasta_public(porta):
    for caminho in ("/../server.py", "/%2e%2e/server.py", "/..%2fserver.py", "/css/../../server.py"):
        r, corpo = pedir(porta, caminho)
        assert r.status in (404, 400) and b"class Manipulador" not in corpo, caminho


def test_servidor_saude(porta):
    r, corpo = pedir(porta, "/saude")
    assert r.status == 200 and corpo == b"ok"
    r, corpo = pedir(porta, "/saude", "HEAD")
    assert r.status == 200 and corpo == b""


def test_placas_do_suburbio_vem_das_estruturas():
    """A seção de placas da página inicial usa só o texto que já está nas placas das estruturas (nada de lore novo)."""
    import json
    sub = json.loads((RAIZ / "data" / "suburbio.json").read_text(encoding="utf-8"))
    html = (PUBLIC / "index.html").read_text(encoding="utf-8")
    com_placa = [e for e in sub["estruturas"] if e["estranheza"] >= 1 and e["placa"]]
    assert com_placa, "deveria haver ao menos uma estrutura com placa de estranheza >= 1"
    for e in com_placa:
        assert e["id"] in html
        for linha in e["placa"]:
            assert linha in html


def test_heroi_existe_e_e_leve():
    img = PUBLIC / "img" / "heroi.webp"
    assert img.is_file()
    assert img.stat().st_size < 200_000          # fundo da página inicial: tem que ser leve
