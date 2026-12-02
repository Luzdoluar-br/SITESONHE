"""Atualiza data/*.json e as imagens do site a partir do SONHEMINE (pasta ao lado).

Rode quando o Subúrbio ou o bot mudarem; depois rode `python tools/gerar.py`.
Precisa de: ../SONHEMINE (estruturas, catálogo, render e bot) e ../ANUBIS/tools (só para ler os comandos do bot).
Nada aqui lê segredos: só código e documentação.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
SONHEMINE = RAIZ.parent / "SONHEMINE"
sys.path.insert(0, str(RAIZ.parent / "ANUBIS" / "tools"))

from guia_pdf import limpar, mapa_de_modulos  # noqa: E402

# Imagens do render de conferência do gerador (NÃO são prints do jogo). (origem em _render, nome de saída, id da estrutura ou rótulo)
GALERIA = [
    ("HOUSE_001/ne.png", "house-001", "HOUSE_001"),
    ("HOUSE_024/ne.png", "house-024", "HOUSE_024"),
    ("HOUSE_025/ne.png", "house-025", "HOUSE_025"),
    ("SHOP_001/ne.png", "shop-001", "SHOP_001"),
    ("SPEC_001/frente.png", "spec-001", "SPEC_001"),
    ("INFRA_006/topo.png", "infra-006", "INFRA_006"),
    ("vp/LIGHT_001__LIGHT_006_ne.png", "postes", "Postes LIGHT_001 a LIGHT_006"),
]

DESCRICOES = {
    "/perfil": "Mostra o seu perfil no SONHE: XP, Statz, amizade com a Madotsuki e casamento.",
    "/daily": "Resgata os Statz do dia (de 50 a 150).",
    "/casar pedir": "Pede alguém em casamento (10.000 Statz de cada lado).",
    "/casar aceitar": "Aceita um pedido de casamento pendente.",
    "/casar cancelar": "Cancela um pedido que você mandou.",
    "/casar divorciar": "Termina o seu casamento.",
    "/mines jogar": "Joga uma partida de Mines (tabuleiro 4x4, de 1 a 10 minas).",
    "/status": "Mostra se o servidor de Minecraft do SONHE está online.",
    "/vincular": "Liga a sua conta do Minecraft usando o código que você recebeu no jogo (`!vincular`).",
    "/inventario": "Vê o inventário do Minecraft de alguém vinculado (somente leitura).",
}
SO_EQUIPE = {"/enviar_diretrizes", "/enviar_painel_tickets", "/enviar_aceite"}


def estruturas() -> list[dict]:
    saida = []
    for f in sorted((SONHEMINE / "SONHE_SUBURBIO" / "ESTRUTURAS").glob("*/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        t = d["tamanho"]
        saida.append({
            "id": d["id"], "nome": d["nome"], "categoria": d["categoria"], "subcategoria": d["subcategoria"],
            "uso": d["uso"], "x": t["x"], "y": t["y"], "z": t["z"], "blocos": d["blocos"],
        })
    return saida


def categorias() -> list[dict]:
    texto = (SONHEMINE / "SONHE_SUBURBIO" / "DOCUMENTACAO" / "CATALOGO_GERAL.md").read_text(encoding="utf-8")
    achados = re.findall(r"^\|\s*([^|`]+?)\s*\|\s*`ESTRUTURAS/[^`]+`\s*\|\s*(\d+)\s*/\s*(\d+)\s*\|", texto, re.M)
    return [{"nome": n, "atual": int(a), "meta": int(m)} for n, a, m in achados]


def galeria(lista: list[dict]) -> list[dict]:
    por_id = {e["id"]: e for e in lista}
    destino = RAIZ / "public" / "img" / "suburbio"
    destino.mkdir(parents=True, exist_ok=True)
    saida = []
    for origem, nome, rotulo in GALERIA:
        im = Image.open(SONHEMINE / "_render" / origem).convert("RGB")
        im.thumbnail((1200, 1200))
        im.save(destino / f"{nome}.webp", "WEBP", quality=80, method=6)
        e = por_id.get(rotulo)
        legenda = f"{rotulo}: {e['nome']}" if e else rotulo
        saida.append({"arquivo": f"/img/suburbio/{nome}.webp", "legenda": legenda, "largura": im.width, "altura": im.height})
    return saida


def comandos() -> dict:
    publicos, equipe = [], []
    for _, _, cmds in mapa_de_modulos(SONHEMINE / "bot" / "cogs"):
        for nome, desc in cmds:
            if nome in SO_EQUIPE or limpar(desc).startswith("[Staff]"):
                if nome in SO_EQUIPE:
                    nome = "!" + nome[1:]  # são comandos de prefixo (`!`), não de barra
                equipe.append({"comando": nome, "descricao": limpar(desc).replace("[Staff]", "").strip() or "Posta a mensagem fixa do canal (uso único da equipe)."})
            else:
                publicos.append({"comando": nome, "descricao": DESCRICOES.get(nome) or limpar(desc)})
    return {"publicos": sorted(publicos, key=lambda c: c["comando"]), "equipe": sorted(equipe, key=lambda c: c["comando"])}


def progressao() -> dict:
    cfg = (SONHEMINE / "bot" / "config.py").read_text(encoding="utf-8")
    xp = [{"xp": int(a.replace("_", "")), "cargo": limpar(n)} for a, n in re.findall(r'^\s+\((\d[\d_]*),\s*ROLE_\w+,\s*"([^"]+)"\)', cfg, re.M)]
    amizade = [{"pontos": int(a), "nivel": limpar(n)} for a, n in re.findall(r'^\s+\((\d+),\s*"([^"]+)"\),?\s*$', cfg, re.M)]
    if len(xp) != 6 or len(amizade) != 5:
        raise SystemExit(f"Não achei os níveis esperados no bot/config.py (XP={len(xp)}, amizade={len(amizade)}).")
    return {"xp": xp, "amizade": amizade}


def main() -> None:
    if not SONHEMINE.exists():
        raise SystemExit("Não achei a pasta ../SONHEMINE.")
    lista = estruturas()
    cats = categorias()
    if sum(c["atual"] for c in cats) != len(lista):
        raise SystemExit(f"Catálogo diz {sum(c['atual'] for c in cats)} estruturas, mas há {len(lista)} fichas.")
    sub = {"meta": sum(c["meta"] for c in cats), "atual": len(lista), "categorias": cats, "estruturas": lista, "galeria": galeria(lista)}
    mad = {"comandos": comandos(), "progressao": progressao()}
    (RAIZ / "data").mkdir(exist_ok=True)
    for nome, dados in (("suburbio", sub), ("madotsuki", mad)):
        (RAIZ / "data" / f"{nome}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"ok: {sub['atual']}/{sub['meta']} estruturas, {len(sub['galeria'])} imagens, {len(mad['comandos']['publicos'])} comandos públicos")


if __name__ == "__main__":
    main()
