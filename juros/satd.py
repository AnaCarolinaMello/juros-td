from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

EXT_SLASH = {".java", ".js", ".jsx", ".ts", ".tsx", ".c", ".h", ".cpp", ".hpp", ".cc",
             ".cs", ".go", ".kt", ".scala", ".swift", ".php", ".rs", ".groovy", ".dart"}
EXT_HASH = {".py", ".rb", ".sh", ".pl", ".r", ".yaml", ".yml", ".ps1"}
EXT_DASH = {".sql", ".lua", ".hs"}
EXTENSOES = EXT_SLASH | EXT_HASH | EXT_DASH

MARCADORES_FORTES = re.compile(r"\b(TODO|FIXME|HACK|XXX|KLUDGE|TBD)\b")
MARCADORES_FRACOS = re.compile(
    r"\b(workaround|gambiarra|quick[ -]fix|ugly|kludge|"
    r"not (yet )?implemented|n[aã]o implementad[oa]|should be refactored|"
    r"needs? refactoring|deprecated hack|copy[- ]paste)\b",
    re.IGNORECASE,
)
RE_URL = re.compile(r"https?://\S+")


@dataclass
class ItemSATD:
    id: str
    arquivo: str
    linha: int
    marcador: str
    forca: str
    texto: str
    funcao: str | None = None
    funcao_inicio: int | None = None
    funcao_fim: int | None = None
    complexidade: int = 0
    nloc_funcao: int = 0
    trecho: str = ""
    trecho_inicio: int = 0
    metricas: dict = field(default_factory=dict)


def _parte_comentario(linha: str, ext: str, em_bloco: bool) -> tuple[str | None, bool]:
    s = linha.strip()
    if ext in EXT_SLASH:
        if em_bloco:
            fim = s.find("*/")
            if fim >= 0:
                return s[:fim].lstrip("* "), False
            return s.lstrip("* "), True
        ini = s.find("/*")
        m = re.search(r"(?<![:\"'])//", s)
        if m and (ini < 0 or m.start() < ini):
            return s[m.end():], False
        if ini >= 0:
            resto = s[ini + 2:]
            fim = resto.find("*/")
            if fim >= 0:
                return resto[:fim].lstrip("* "), False
            return resto.lstrip("* "), True
        return None, False
    marca = "#" if ext in EXT_HASH else "--"
    pos = s.find(marca)
    if pos >= 0:
        return s[pos + len(marca):], False
    return None, False


def arquivos_rastreados(repo: Path, incluir_testes: bool = True) -> list[str]:
    saida = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True,
                           text=True, check=True).stdout.splitlines()
    arquivos = [a for a in saida if Path(a).suffix.lower() in EXTENSOES]
    if not incluir_testes:
        arquivos = [a for a in arquivos if not re.search(r"(^|/)(tests?|spec)(/|$)|Test\.\w+$", a)]
    return arquivos


def extrair_satd(repo: Path, incluir_testes: bool = True, usar_fracos: bool = True) -> list[ItemSATD]:
    itens: list[ItemSATD] = []
    for rel in arquivos_rastreados(repo, incluir_testes):
        ext = Path(rel).suffix.lower()
        try:
            linhas = (repo / rel).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        em_bloco = False
        comentarios: list[tuple[int, str]] = []
        for n, linha in enumerate(linhas, start=1):
            txt, em_bloco = _parte_comentario(linha, ext, em_bloco)
            if txt is not None:
                comentarios.append((n, RE_URL.sub("<url>", txt).strip()))

        usados: set[int] = set()
        por_linha = dict(comentarios)
        for n, txt in comentarios:
            if n in usados:
                continue
            forte = MARCADORES_FORTES.search(txt)
            fraco = None if forte else (MARCADORES_FRACOS.search(txt) if usar_fracos else None)
            if not (forte or fraco):
                continue
            partes = [txt]
            k = n + 1
            while k in por_linha and len(partes) < 6:
                prox = por_linha[k]
                if not prox or MARCADORES_FORTES.search(prox) or prox.startswith("@"):
                    break
                partes.append(prox)
                usados.add(k)
                k += 1
            marcador = (forte or fraco).group(0)
            itens.append(ItemSATD(
                id=f"D{len(itens) + 1:03d}", arquivo=rel, linha=n, marcador=marcador,
                forca="forte" if forte else "fraco", texto=" ".join(p for p in partes if p)[:500],
            ))
    return itens
