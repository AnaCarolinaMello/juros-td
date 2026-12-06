from __future__ import annotations

PESOS_PADRAO = {
    "commits_recentes": 0.30,
    "commits_desde": 0.20,
    "correcoes_desde": 0.30,
    "complexidade": 0.20,
}
PONTOS_PRINCIPAL = {"P": 1, "M": 3, "G": 8}
LIMIAR_JUROS_ALTO = 50.0

QUADRANTES = {
    ("alto", "baixo"): "Pagar já",
    ("alto", "alto"): "Planejar refatoração",
    ("baixo", "baixo"): "Pagar quando passar por perto",
    ("baixo", "alto"): "Monitorar / aceitar",
}


def _percentis(valores: list[float]) -> list[float]:
    n = len(valores)
    if n <= 1:
        return [0.5] * n
    ordem = sorted(range(n), key=lambda i: valores[i])
    pct = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and valores[ordem[j + 1]] == valores[ordem[i]]:
            j += 1
        media = (i + j) / 2 / (n - 1)
        for k in range(i, j + 1):
            pct[ordem[k]] = media
        i = j + 1
    return pct


def calcular_juros(itens: list[dict], pesos: dict | None = None) -> None:
    pesos = pesos or PESOS_PADRAO
    total = sum(pesos.values())
    colunas = {}
    for chave in pesos:
        if chave == "complexidade":
            valores = [it.get("complexidade", 0) for it in itens]
        else:
            valores = [it["metricas"].get(chave, 0) for it in itens]
        colunas[chave] = [0.0] * len(valores) if len(set(valores)) <= 1 else _percentis(valores)
    for idx, it in enumerate(itens):
        comp = {k: round(100 * pesos[k] / total * colunas[k][idx], 1) for k in pesos}
        it["juros_componentes"] = comp
        it["juros"] = round(sum(comp.values()), 1)


def priorizar(itens: list[dict]) -> list[dict]:
    for it in itens:
        an = it["analise"]
        pts = PONTOS_PRINCIPAL.get(an["principal"], 3)
        it["pontos"] = pts
        it["wsjf"] = round(it["juros"] / pts, 1)
        nivel_j = "alto" if it["juros"] >= LIMIAR_JUROS_ALTO else "baixo"
        nivel_p = "baixo" if an["principal"] == "P" else "alto"
        it["quadrante"] = QUADRANTES[(nivel_j, nivel_p)]
    confirmados = [it for it in itens if it["analise"]["e_divida"]]
    confirmados.sort(key=lambda x: (-x["wsjf"], -x["juros"]))
    for pos, it in enumerate(confirmados, start=1):
        it["ranking"] = pos
    return confirmados


def plano_sprints(priorizados: list[dict], capacidade: int = 8, sprints: int = 3) -> list[dict]:
    plano = [{"sprint": s + 1, "itens": [], "pontos": 0} for s in range(sprints)]
    for it in priorizados:
        for sp in plano:
            if sp["pontos"] + it["pontos"] <= capacidade:
                sp["itens"].append(it["id"])
                sp["pontos"] += it["pontos"]
                break
    return plano
