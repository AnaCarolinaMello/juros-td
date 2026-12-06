from __future__ import annotations

from pathlib import Path

import lizard

from .satd import ItemSATD

MAX_LINHAS_TRECHO = 70
MARGEM = 12


def enriquecer(repo: Path, itens: list[ItemSATD]) -> None:
    por_arquivo: dict[str, list[ItemSATD]] = {}
    for it in itens:
        por_arquivo.setdefault(it.arquivo, []).append(it)

    for arquivo, lista in por_arquivo.items():
        caminho = repo / arquivo
        codigo = caminho.read_text(encoding="utf-8", errors="replace")
        linhas = codigo.splitlines()
        try:
            funcoes = lizard.analyze_file.analyze_source_code(arquivo, codigo).function_list
        except Exception:
            funcoes = []
        for it in lista:
            alvo = None
            for f in funcoes:
                if f.start_line <= it.linha <= f.end_line:
                    alvo = f
                    break
            if alvo is None:
                proximas = [f for f in funcoes if 0 < f.start_line - it.linha <= 4]
                alvo = proximas[0] if proximas else None
            if alvo is not None:
                it.funcao = alvo.name
                it.funcao_inicio, it.funcao_fim = alvo.start_line, alvo.end_line
                it.complexidade = alvo.cyclomatic_complexity
                it.nloc_funcao = alvo.nloc
            if alvo is not None and (alvo.end_line - min(alvo.start_line, it.linha)) < MAX_LINHAS_TRECHO:
                ini, fim = min(alvo.start_line, it.linha) - 2, alvo.end_line
            else:
                ini, fim = it.linha - MARGEM, it.linha + MARGEM
            ini, fim = max(1, ini), min(len(linhas), fim)
            it.trecho_inicio = ini
            it.trecho = "\n".join(linhas[ini - 1:fim])
