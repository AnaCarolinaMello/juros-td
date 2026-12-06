from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

RE_CORRECAO = re.compile(
    r"\b(fix(e[sd])?|bug(s|fix)?|defect|crash(es)?|incorrect|wrong|broken|regression|"
    r"npe|exception|corrig(e|ido|ir)|corre[cç][aã]o|erro|falha)\b", re.IGNORECASE)
RE_COSMETICO = re.compile(
    r"\b(warnings?|javadoc|checkstyle|typos?|whitespace|formatting|style|lint|headers?|"
    r"copyright|license|imports?|spelling|merge|conflicts?|doc|docs|compil\w*|build)\b", re.IGNORECASE)

LIMITE_COMMIT_EM_MASSA = 50


@dataclass
class Commit:
    sha: str
    timestamp: int
    mensagem: str
    em_massa: bool
    correcao: bool


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, errors="replace").stdout


def eh_correcao(mensagem: str) -> bool:
    return bool(RE_CORRECAO.search(mensagem)) and not RE_COSMETICO.search(mensagem)


class Historico:
    def __init__(self, repo: Path):
        self.repo = repo
        self.head = _git(repo, "rev-parse", "HEAD").strip()
        self.head_ts = int(_git(repo, "log", "-1", "--format=%ct").strip())
        self.remoto = self._url_remoto()
        self.commits_por_arquivo: dict[str, list[Commit]] = {}
        self._indexar()

    def _url_remoto(self) -> str | None:
        try:
            url = _git(self.repo, "remote", "get-url", "origin").strip()
        except subprocess.CalledProcessError:
            return None
        m = re.match(r"(?:https://|git@)github\.com[/:](.+?)(?:\.git)?$", url)
        return f"https://github.com/{m.group(1)}" if m else None

    def _indexar(self) -> None:
        bruto = _git(self.repo, "log", "--no-merges", "-M", "--name-status",
                     "--format=@@%H|%ct|%s")
        apelido: dict[str, str] = {}
        blocos = bruto.split("@@")[1:]
        for bloco in blocos:
            linhas = bloco.strip("\n").split("\n")
            sha, ts, msg = linhas[0].split("|", 2)
            entradas = [l.split("\t") for l in linhas[1:] if l.strip()]
            commit = Commit(sha, int(ts), msg, len(entradas) > LIMITE_COMMIT_EM_MASSA,
                            eh_correcao(msg))
            for partes in entradas:
                status = partes[0]
                if status.startswith("R") and len(partes) == 3:
                    antigo, novo = partes[1], partes[2]
                    atual = apelido.get(novo, novo)
                    apelido[antigo] = atual
                else:
                    atual = apelido.get(partes[-1], partes[-1])
                self.commits_por_arquivo.setdefault(atual, []).append(commit)

    def data_introducao(self, arquivo: str, linha: int) -> tuple[int, str]:
        saida = _git(self.repo, "blame", "-w", "-M", "--porcelain", "-L", f"{linha},{linha}",
                     "HEAD", "--", arquivo)
        sha = saida.split(" ", 1)[0]
        m = re.search(r"^author-time (\d+)", saida, re.MULTILINE)
        return (int(m.group(1)) if m else self.head_ts), sha

    def metricas(self, arquivo: str, linha: int, janela_meses: int = 24) -> dict:
        intro_ts, intro_sha = self.data_introducao(arquivo, linha)
        commits = [c for c in self.commits_por_arquivo.get(arquivo, []) if not c.em_massa]
        limite_recente = self.head_ts - janela_meses * 30 * 86400
        desde = [c for c in commits if c.timestamp > intro_ts and c.sha != intro_sha]
        return {
            "introduzida_em": datetime.fromtimestamp(intro_ts, timezone.utc).strftime("%Y-%m-%d"),
            "commit_introducao": intro_sha[:10],
            "idade_anos": round((self.head_ts - intro_ts) / (365.25 * 86400), 1),
            "commits_total_arquivo": len(commits),
            "commits_recentes": sum(1 for c in commits if c.timestamp >= limite_recente),
            "commits_desde": len(desde),
            "correcoes_desde": sum(1 for c in desde if c.correcao),
            "exemplos_correcoes": [f"{c.sha[:8]} {c.mensagem[:80]}" for c in desde if c.correcao][:3],
        }

    def link(self, arquivo: str, linha: int) -> str | None:
        if not self.remoto:
            return None
        return f"{self.remoto}/blob/{self.head}/{arquivo}#L{linha}"
