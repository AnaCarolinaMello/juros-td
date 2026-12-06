from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .complexidade import enriquecer
from .historico import Historico
from .config import ErroConfiguracao, carregar_env
from .ia import Gemini, analisar, analise_heuristica
from .pontuacao import PESOS_PADRAO, calcular_juros, plano_sprints, priorizar
from .relatorio import gerar_html
from .satd import extrair_satd


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="juros", description=(
        "Prioriza dívida técnica autoadmitida (TODO/FIXME/HACK...) pelos juros medidos no "
        "histórico git, com análise assistida por IA (Gemini)."))
    p.add_argument("repo", type=Path, nargs="?", help="caminho de um repositório git local")
    p.add_argument("--saida", type=Path, default=Path("saida"), help="pasta dos resultados")
    p.add_argument("--top", type=int, default=30,
                   help="quantos itens de maior juros enviar à IA (padrão 30)")
    p.add_argument("--sem-ia", action="store_true", help="usa só a classificação heurística")
    p.add_argument("--modelo", help="modelo Gemini (padrão: GEMINI_MODEL ou lista interna)")
    p.add_argument("--lote", type=int, default=6, help="itens por requisição à IA")
    p.add_argument("--pausa", type=float, default=4.0, help="segundos entre requisições")
    p.add_argument("--capacidade", type=int, default=8, help="pontos de dívida por sprint")
    p.add_argument("--sprints", type=int, default=3, help="sprints no plano de pagamento")
    p.add_argument("--janela-meses", type=int, default=24, help="janela de 'commits recentes'")
    p.add_argument("--sem-testes", action="store_true", help="ignora código de teste")
    p.add_argument("--sem-fracos", action="store_true",
                   help="ignora marcadores fracos (workaround, ugly...) e usa só TODO/FIXME/HACK/XXX")
    p.add_argument("--env", type=Path, default=None,
                   help="arquivo com GEMINI_API_KEY e GEMINI_MODEL (padrão: .env na pasta atual)")
    p.add_argument("--checar", action="store_true",
                   help="só verifica a configuração do Gemini (chave e modelos) e sai")
    a = p.parse_args(argv)
    try:
        return _executar(p, a)
    except ErroConfiguracao as e:
        print(f"\nERRO DE CONFIGURAÇÃO: {e}", file=sys.stderr)
        print("Dica: rode 'python -m juros --checar' para diagnosticar.", file=sys.stderr)
        return 2


def _executar(p: argparse.ArgumentParser, a: argparse.Namespace) -> int:
    if not a.sem_ia or a.checar or a.env is not None:
        for msg in carregar_env(a.env or Path(".env"), explicito=a.env is not None):
            print(msg)
    if a.checar:
        return _checar(a.modelo)
    if a.repo is None:
        p.error("informe o caminho do repositório (ou use --checar)")
    repo = a.repo.resolve()
    if not (repo / ".git").exists():
        p.error(f"{repo} não é um repositório git")
    prov = None if a.sem_ia else Gemini(a.modelo, a.pausa)
    inicio = time.time()

    print(f"[1/5] Procurando dívida autoadmitida em {repo.name}...")
    objs = extrair_satd(repo, incluir_testes=not a.sem_testes, usar_fracos=not a.sem_fracos)
    print(f"      {len(objs)} candidatos ({sum(o.forca == 'forte' for o in objs)} com marcador forte)")
    if not objs:
        print("Nenhum candidato encontrado.")
        return 0

    print("[2/5] Medindo complexidade e contexto das funções...")
    enriquecer(repo, objs)

    print("[3/5] Minerando histórico git (churn, correções, idade da dívida)...")
    hist = Historico(repo)
    for o in objs:
        o.metricas = hist.metricas(o.arquivo, o.linha, a.janela_meses)
    itens = [asdict(o) | {"link": hist.link(o.arquivo, o.linha)} for o in objs]
    calcular_juros(itens)
    for it in itens:
        it["heuristica"] = analise_heuristica(it)

    itens.sort(key=lambda x: -x["juros"])
    selecionados = itens[: a.top]
    modelo = "nenhum (heurística)"
    if a.sem_ia:
        print("[4/5] Modo sem IA: classificação heurística")
        for it in itens:
            it["analise"] = dict(it["heuristica"])
    else:
        print(f"[4/5] Analisando os {len(selecionados)} itens de maior juros com {prov.modelo}...")
        analisar(selecionados, prov, a.saida / ".cache_ia", a.lote)
        modelo = prov.modelo
        for it in itens[a.top:]:
            it["analise"] = dict(it["heuristica"])
            it["analise"]["alertas"] = it["analise"]["alertas"] + [
                "Fora do top enviado à IA: classificação heurística."]

    print("[5/5] Priorizando e gerando relatório...")
    priorizados = priorizar(itens)
    plano = plano_sprints(priorizados, a.capacidade, a.sprints)
    meta = {
        "ferramenta": f"Juros-TD {__version__}", "repositorio": repo.name,
        "remoto": hist.remoto, "head": hist.head,
        "modelo": modelo, "top_ia": 0 if a.sem_ia else len(selecionados),
        "capacidade": a.capacidade, "janela_meses": a.janela_meses,
        "pesos": {k: round(v * 100) for k, v in PESOS_PADRAO.items()},
        "gerado_em": time.strftime("%Y-%m-%d %H:%M"),
        "duracao_s": round(time.time() - inicio, 1),
    }
    a.saida.mkdir(parents=True, exist_ok=True)
    dados = {"meta": meta, "itens": itens, "plano": plano}
    (a.saida / "resultado.json").write_text(
        json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(a.saida / "backlog.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ranking", "id", "arquivo", "linha", "tipo", "juros", "principal", "wsjf",
                    "quadrante", "resumo", "acao_sugerida", "fonte", "status"])
        for it in priorizados:
            an = it["analise"]
            w.writerow([it["ranking"], it["id"], it["arquivo"], it["linha"], an["tipo"],
                        it["juros"], an["principal"], it["wsjf"], it["quadrante"], an["resumo"],
                        " | ".join(an["acao_sugerida"]), an["fonte"], "pendente de revisão"])
    (a.saida / "relatorio.html").write_text(gerar_html(dados), encoding="utf-8")

    print(f"\nConcluído em {meta['duracao_s']}s. {len(priorizados)} dívidas confirmadas, "
          f"{len(itens) - len(priorizados)} descartadas.")
    print("Top 5 por prioridade (juros / principal):")
    for it in priorizados[:5]:
        print(f"  #{it['ranking']} {it['id']} juros={it['juros']:5.1f} "
              f"principal={it['analise']['principal']} {it['arquivo'].split('/')[-1]}:{it['linha']}"
              f" — {it['analise']['resumo'][:70]}")
    print(f"\nRelatório: {a.saida / 'relatorio.html'}")
    return 0


def _checar(modelo: str | None) -> int:
    g = Gemini(modelo, pausa=0)
    print(f"Chave: {g.chave_mascarada}, lida de {g.origem_chave}")
    print("Consultando o Google...")
    nomes = g.listar_modelos()
    print("Chave aceita pelo Google.")
    pedidos = g.modelos
    disponiveis = [m for m in pedidos if m in nomes]
    if disponiveis:
        print(f"Modelo que será usado: {disponiveis[0]}")
    else:
        print(f"Nenhum dos modelos configurados {pedidos} está disponível para esta chave.")
        sugestoes = [n for n in nomes if "flash" in n][:8] or nomes[:8]
        if sugestoes:
            print("Modelos disponíveis (use no .env como GEMINI_MODEL=...):")
            for n in sugestoes:
                print(f"  {n}")
        else:
            print("O Google não listou nenhum modelo Gemini para esta chave.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
