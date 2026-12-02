"""Monta as páginas de public/ a partir de src/ (modelo + miolos) e data/*.json.

    python tools/gerar.py              escreve os index.html (e sitemap/robots)
    python tools/gerar.py --conferir   falha se algum arquivo gerado estiver desatualizado

Não edite os index.html de public/ à mão: este script sobrescreve. Edite src/ e rode de novo.
Só usa a biblioteca padrão do Python.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "src"
PUBLIC = RAIZ / "public"

PAGINA_RE = re.compile(r"\A<!--pagina (\{.*?\})-->\s*", re.S)


def esc(t: str) -> str:
    return html.escape(str(t), quote=True)


def inline(t: str) -> str:
    """Escapa e transforma `texto` em <code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(t))


def carregar(nome: str) -> dict:
    return json.loads((RAIZ / "data" / f"{nome}.json").read_text(encoding="utf-8"))


def fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ----------------------------------------------------------------- blocos dinâmicos
def bloco_botao_discord(cfg: dict, **_: object) -> str:
    convite = cfg.get("convite_discord", "").strip()
    if convite:
        return f'<a class="botao" href="{esc(convite)}" rel="noopener">Entrar no Discord</a>'
    return '<a class="botao" href="/comunidade/#entrar">Como entrar</a>'


def bloco_como_entrar(cfg: dict, **_: object) -> str:
    convite = cfg.get("convite_discord", "").strip()
    if convite:
        return f'<p><a class="botao" href="{esc(convite)}" rel="noopener">Entrar no Discord</a></p>'
    return ('<p class="aviso">O convite do Discord ainda não está publicado neste site. '
            'Se você conhece alguém da comunidade, peça o convite a essa pessoa.</p>')


def tabela(cabecalho: list[str], linhas: list[list[str]], classe: str = "") -> str:
    th = "".join(f"<th scope=\"col\">{c}</th>" for c in cabecalho)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in linhas)
    return f'<div class="tabela-rolagem"><table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def bloco_comandos_publicos(mad: dict, **_: object) -> str:
    return tabela(["Comando", "O que faz"], [[f"<code>{esc(c['comando'])}</code>", inline(c["descricao"])] for c in mad["comandos"]["publicos"]])


def bloco_comandos_equipe(mad: dict, **_: object) -> str:
    return tabela(["Comando", "O que faz"], [[f"<code>{esc(c['comando'])}</code>", inline(c["descricao"])] for c in mad["comandos"]["equipe"]])


def bloco_niveis_xp(mad: dict, **_: object) -> str:
    return tabela(["XP mínimo", "Cargo"], [[fmt(n["xp"]), esc(n["cargo"])] for n in mad["progressao"]["xp"]])


def bloco_amizade(mad: dict, **_: object) -> str:
    return tabela(["Pontos", "Nível de amizade"], [[fmt(n["pontos"]), esc(n["nivel"])] for n in mad["progressao"]["amizade"]])


def bloco_catalogo_categorias(sub: dict, **_: object) -> str:
    linhas = []
    for c in sub["categorias"]:
        pct = round(100 * c["atual"] / c["meta"])
        barra = f'<span class="barra" role="img" aria-label="{c["atual"]} de {c["meta"]}"><span class="barra-cheia" data-pct="{pct // 10 * 10}"></span></span>'
        linhas.append([esc(c["nome"].capitalize() if c["nome"].isupper() else c["nome"]), f'{c["atual"]} de {c["meta"]}', barra])
    return tabela(["Categoria", "Prontas", "Progresso"], linhas, "categorias")


def bloco_catalogo_lista(sub: dict, **_: object) -> str:
    linhas = [[f"<code>{esc(e['id'])}</code>", esc(e["nome"]), esc(e["categoria"].capitalize()), f'{e["x"]}×{e["y"]}×{e["z"]}', fmt(e["blocos"])] for e in sub["estruturas"]]
    return tabela(["Código", "Nome", "Categoria", "Tamanho (x×y×z)", "Blocos"], linhas, "filtravel")


def bloco_galeria(sub: dict, **_: object) -> str:
    itens = []
    for g in sub["galeria"]:
        itens.append(
            f'<figure><img src="{esc(g["arquivo"])}" width="{g["largura"]}" height="{g["altura"]}" loading="lazy" '
            f'alt="Imagem de conferência da estrutura: {esc(g["legenda"])}"><figcaption>{esc(g["legenda"])}</figcaption></figure>')
    return '<div class="galeria">' + "".join(itens) + "</div>"


def bloco_total(sub: dict, **_: object) -> str:
    return f'{sub["atual"]} de {sub["meta"]}'


def bloco_faltam(sub: dict, **_: object) -> str:
    return str(sub["meta"] - sub["atual"])


def bloco_categorias_vazias(sub: dict, **_: object) -> str:
    """Frase com as categorias que ainda não têm nenhuma estrutura (sai do dado; nunca fica velha)."""
    vazias = [c["nome"].lower() for c in sub["categorias"] if c["atual"] == 0]
    if not vazias:
        return "Todas as categorias já têm pelo menos uma estrutura."
    lista = vazias[0] if len(vazias) == 1 else ", ".join(vazias[:-1]) + " e " + vazias[-1]
    verbo = "ainda está vazia" if len(vazias) == 1 else "ainda estão vazias"
    return f"{'A categoria' if len(vazias) == 1 else 'As categorias'} de {esc(lista)} {verbo}."


def bloco_placas(sub: dict, **_: object) -> str:
    """Placas reais de estruturas com estranheza >= 1: o texto que está na placa de cada lote, sem explicação nenhuma."""
    achadas = [e for e in sub["estruturas"] if e.get("estranheza", 0) >= 1 and e.get("placa")]
    itens = []
    for e in achadas:
        linhas = "".join(f"<span>{esc(l)}</span>" for l in e["placa"])
        itens.append(f'<li><figure class="placa"><figcaption class="placa-id">{esc(e["id"])}</figcaption>'
                     f'<p class="placa-texto">{linhas}</p></figure></li>')
    return '<ul class="placas">' + "".join(itens) + "</ul>"


BLOCOS = {
    "faltam": bloco_faltam, "categorias_vazias": bloco_categorias_vazias, "placas": bloco_placas,
    "botao_discord": bloco_botao_discord, "como_entrar": bloco_como_entrar,
    "comandos_publicos": bloco_comandos_publicos, "comandos_equipe": bloco_comandos_equipe,
    "niveis_xp": bloco_niveis_xp, "amizade": bloco_amizade,
    "catalogo_categorias": bloco_catalogo_categorias, "catalogo_lista": bloco_catalogo_lista,
    "galeria": bloco_galeria, "total": bloco_total,
}


def expandir(texto: str, ctx: dict) -> str:
    def troca(m: re.Match) -> str:
        nome = m.group(1)
        if nome not in BLOCOS:
            raise SystemExit(f"Bloco desconhecido: {{{{@{nome}}}}}")
        return BLOCOS[nome](**ctx)
    return re.sub(r"\{\{@(\w+)\}\}", troca, texto)


# ----------------------------------------------------------------- páginas
def paginas() -> list[tuple[dict, str]]:
    saida = []
    for f in sorted((SRC / "paginas").glob("*.html")):
        bruto = f.read_text(encoding="utf-8")
        m = PAGINA_RE.match(bruto)
        if not m:
            raise SystemExit(f"{f.name}: falta o comentário <!--pagina {{...}}--> na primeira linha.")
        meta = json.loads(m.group(1))
        meta["arquivo"] = f.name
        saida.append((meta, bruto[m.end():]))
    # a ordem do menu é a destas rotas; página nova que não está aqui vai para o fim
    ordem = ["/", "/comunidade/", "/madotsuki/", "/suburbio/", "/regras/", "/estado/"]
    saida.sort(key=lambda par: ordem.index(par[0]["rota"]) if par[0]["rota"] in ordem else len(ordem))
    return saida


def menu(todas: list[dict], atual: str) -> str:
    itens = []
    for p in todas:
        if not p.get("menu"):
            continue
        ativo = ' aria-current="page"' if p["rota"] == atual else ""
        itens.append(f'<li><a href="{p["rota"]}"{ativo}>{esc(p["menu"])}</a></li>')
    return "".join(itens)


def saida_da_rota(rota: str) -> Path:
    if rota == "/":
        return PUBLIC / "index.html"
    if rota.endswith(".html"):
        return PUBLIC / rota.lstrip("/")
    return PUBLIC / rota.strip("/") / "index.html"


def montar() -> dict[Path, str]:
    cfg = json.loads((SRC / "config.json").read_text(encoding="utf-8"))
    sub, mad = carregar("suburbio"), carregar("madotsuki")
    base = (SRC / "base.html").read_text(encoding="utf-8")
    ctx = {"cfg": cfg, "sub": sub, "mad": mad}
    lista = paginas()
    metas = [m for m, _ in lista]
    site_url = cfg.get("site_url", "").rstrip("/")
    arquivos: dict[Path, str] = {}
    for meta, corpo in lista:
        titulo = meta["titulo"] if meta["rota"] == "/" else f'{meta["titulo"]} · {cfg["nome"]}'
        canonico = f'<link rel="canonical" href="{esc(site_url + meta["rota"])}">' if site_url and not meta["rota"].endswith(".html") else ""
        og_url = f'<meta property="og:url" content="{esc(site_url + meta["rota"])}">' if canonico else ""
        pagina = (base.replace("{{conteudo}}", expandir(corpo, ctx))
                  .replace("{{titulo}}", esc(titulo)).replace("{{descricao}}", esc(meta["descricao"]))
                  .replace("{{canonico}}", canonico).replace("{{og_url}}", og_url)
                  .replace("{{menu}}", menu(metas, meta["rota"]))
                  .replace("{{classe}}", meta.get("classe", ""))
                  .replace("{{nome}}", esc(cfg["nome"]))
                  .replace("{{repo_site}}", esc(cfg["repo_site"])).replace("{{repo_projeto}}", esc(cfg["repo_projeto"]))
                  .replace("{{noindex}}", '<meta name="robots" content="noindex">' if meta.get("noindex") else ""))
        arquivos[saida_da_rota(meta["rota"])] = pagina
    indexaveis = [m for m in metas if not m.get("noindex") and not m["rota"].endswith(".html")]
    if site_url:
        urls = "".join(f"  <url><loc>{esc(site_url + m['rota'])}</loc></url>\n" for m in indexaveis)
        arquivos[PUBLIC / "sitemap.xml"] = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'
    robots = "User-agent: *\nAllow: /\n" + (f"Sitemap: {site_url}/sitemap.xml\n" if site_url else "")
    arquivos[PUBLIC / "robots.txt"] = robots
    return arquivos


def main() -> int:
    arquivos = montar()
    if "--conferir" in sys.argv:
        velhos = [str(p.relative_to(RAIZ)) for p, t in arquivos.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        if velhos:
            print("Desatualizados (rode: python tools/gerar.py):", *velhos, sep="\n  ")
            return 1
        print(f"ok: {len(arquivos)} arquivos em dia")
        return 0
    for p, t in arquivos.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8", newline="\n")
    print(f"ok: {len(arquivos)} arquivos escritos em public/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
