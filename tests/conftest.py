import os
import subprocess
from pathlib import Path

import pytest

DIA = 86400
T0 = 1_600_000_000


def _git(repo, *args, ts=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="Dev", GIT_AUTHOR_EMAIL="dev@ex.com",
               GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="dev@ex.com")
    if ts is not None:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{ts} +0000"
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def _commit(repo, msg, ts):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg, ts=ts)


PAGAMENTO_V1 = '''def calcular(valor, tipo):
    # TODO: substituir esta cadeia de ifs por uma tabela de tarifas
    # (cada tipo novo exige mexer aqui)
    if tipo == "a":
        return valor * 1.1
    if tipo == "b":
        return valor * 1.2
    return valor
'''

RELATORIO_JAVA = '''public class Relatorio {
    // veja http://exemplo.com/TODO-nao-e-divida
    public int total(int[] xs) {
        int t = 0;
        for (int x : xs) { t += x; }  // FIXME overflow para listas grandes
        return t;
    }
    /*
     * HACK: formato fixo enquanto o cliente não define o layout
     */
    public String formato() { return "%d"; }
    // workaround for a JDK rendering bug
    public void desenhar() {}
}
'''


@pytest.fixture()
def repo_sintetico(tmp_path: Path) -> Path:
    r = tmp_path / "legado"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "pagamento_antigo.py").write_text(PAGAMENTO_V1)
    (r / "Relatorio.java").write_text(RELATORIO_JAVA)
    _commit(r, "Versão inicial", T0)

    _git(r, "mv", "pagamento_antigo.py", "pagamento.py")
    _commit(r, "Renomeia módulo", T0 + 1 * DIA)

    p = r / "pagamento.py"
    for i, msg in enumerate(["Fix bug no tipo b", "Adiciona tipo c",
                             "Corrige erro de arredondamento", "Fix javadoc warnings"]):
        txt = p.read_text().replace("    return valor\n",
                                    f'    if tipo == "x{i}":\n        return valor\n    return valor\n')
        p.write_text(txt)
        _commit(r, msg, T0 + (10 + i) * DIA)

    for i in range(55):
        (r / f"gerado_{i}.txt").write_text(str(i))
    p.write_text(p.read_text() + "\n")
    _commit(r, "Fix bug em massa: atualiza cabeçalhos", T0 + 20 * DIA)
    return r
