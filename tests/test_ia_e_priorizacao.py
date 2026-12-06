import json
import sys
import types
from dataclasses import asdict

import pytest

from juros import ia
from juros.__main__ import main
from juros.complexidade import enriquecer
from juros.historico import Historico
from juros.pontuacao import _percentis, calcular_juros, plano_sprints, priorizar
from juros.satd import extrair_satd


def _itens(repo):
    objs = extrair_satd(repo)
    enriquecer(repo, objs)
    h = Historico(repo)
    for o in objs:
        o.metricas = h.metricas(o.arquivo, o.linha)
    itens = [asdict(o) for o in objs]
    calcular_juros(itens)
    return itens


def _resposta_valida(it, **extra):
    base = dict(id=it["id"], e_divida=True, confianca=0.9, tipo="design", principal="M",
                justificativa_principal="x", resumo="r", consequencia="c",
                acao_sugerida=["a", "b"], riscos_da_mudanca="r", verificacao=["v1", "v2"],
                linhas_evidencia=[it["linha"]])
    return base | extra


class ProvedorFalso:
    modelo = "falso-1"

    def __init__(self, fabrica):
        self.fabrica, self.chamadas = fabrica, 0

    def gerar(self, prompt):
        self.chamadas += 1
        return self.fabrica(prompt)


def test_percentis_com_empates():
    assert _percentis([1, 1, 3]) == [0.25, 0.25, 1.0]


def test_juros_entre_0_e_100_e_ordem(repo_sintetico):
    itens = _itens(repo_sintetico)
    assert all(0 <= it["juros"] <= 100 for it in itens)
    todo = next(it for it in itens if it["marcador"] == "TODO")
    assert todo["juros"] == max(it["juros"] for it in itens)


def test_ia_valida_ancoragem_e_cai_para_heuristica(repo_sintetico, tmp_path):
    itens = _itens(repo_sintetico)
    a, b, c, d = itens

    def fabrica(prompt):
        return {"analises": [
            _resposta_valida(a),
            _resposta_valida(b, linhas_evidencia=[9999]),     # linha inexistente
            _resposta_valida(c, tipo="inventado"),             # enum inválido
            # d: omitido pela IA
        ]}
    prov = ProvedorFalso(fabrica)
    ia.analisar(itens, prov, tmp_path / "cache", tamanho_lote=10, log=lambda *_: None)
    assert a["analise"]["fonte"] == "ia:falso-1" and a["analise"]["alertas"] == []
    assert any("fora do trecho" in s for s in b["analise"]["alertas"])
    assert c["analise"]["fonte"] == "heuristica"
    assert any("inválida" in s for s in c["analise"]["alertas"])
    assert d["analise"]["fonte"] == "heuristica"

    for it in itens:
        it.pop("analise")
    prov2 = ProvedorFalso(lambda p: {"analises": []})
    ia.analisar(itens, prov2, tmp_path / "cache", tamanho_lote=10, log=lambda *_: None)
    assert prov2.chamadas == 1
    assert a["analise"]["fonte"] == "ia:falso-1"


def test_falha_do_servico_nao_derruba_a_execucao(repo_sintetico, tmp_path):
    itens = _itens(repo_sintetico)

    def explode(prompt):
        raise ConnectionError("sem rede")
    ia.analisar(itens, ProvedorFalso(explode), tmp_path / "c", log=lambda *_: None)
    assert all(it["analise"]["fonte"] == "heuristica" for it in itens)


def test_descartar_marcador_forte_gera_alerta(repo_sintetico, tmp_path):
    itens = _itens(repo_sintetico)
    forte = next(it for it in itens if it["forca"] == "forte")
    prov = ProvedorFalso(lambda p: {"analises": [_resposta_valida(forte, e_divida=False)]})
    ia.analisar([forte], prov, tmp_path / "c", log=lambda *_: None)
    assert any("descartou" in s for s in forte["analise"]["alertas"])


def test_priorizacao_wsjf_e_capacidade(repo_sintetico):
    itens = _itens(repo_sintetico)
    for it, p in zip(itens, ["P", "G", "M", "P"]):
        it["analise"] = ia.analise_heuristica(it) | {"principal": p, "e_divida": True}
    pri = priorizar(itens)
    assert [x["wsjf"] for x in pri] == sorted([x["wsjf"] for x in pri], reverse=True)
    plano = plano_sprints(pri, capacidade=4, sprints=2)
    assert all(sp["pontos"] <= 4 for sp in plano)
    alocados = {i for sp in plano for i in sp["itens"]}
    assert next(x["id"] for x in pri if x["pontos"] == 8) not in alocados  # G não cabe


def test_prompt_traz_trecho_numerado_e_metricas(repo_sintetico):
    it = next(x for x in _itens(repo_sintetico) if x["marcador"] == "TODO")
    p = ia.montar_prompt([it])
    assert "    2| " in p and "correções de defeito" in p and it["id"] in p


def test_esquema_sem_referencias():
    s = json.dumps(ia.esquema_resposta())
    assert "$ref" not in s and "linhas_evidencia" in s


def test_gemini_troca_de_modelo_em_404(monkeypatch):
    from google.genai import errors

    chamadas = []

    class Modelos:
        def generate_content(self, model, contents, config):
            chamadas.append(model)
            assert config.response_mime_type == "application/json"
            if model == "inexistente":
                raise errors.ClientError(404, {"error": {"message": "not found"}})
            return types.SimpleNamespace(text='{"analises": []}')

    class Cliente:
        def __init__(self, api_key):
            self.models = Modelos()

    monkeypatch.setenv("GEMINI_API_KEY", "teste")
    monkeypatch.setattr("google.genai.Client", Cliente)
    monkeypatch.setattr(ia, "MODELOS_PADRAO", ["inexistente", "gemini-reserva"])
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    g = ia.Gemini(pausa=0)
    assert g.gerar("oi") == {"analises": []}
    assert chamadas == ["inexistente", "gemini-reserva"] and g.modelo == "gemini-reserva"


def test_cli_ponta_a_ponta_sem_ia(repo_sintetico, tmp_path, capsys):
    saida = tmp_path / "out"
    assert main([str(repo_sintetico), "--sem-ia", "--saida", str(saida)]) == 0
    dados = json.loads((saida / "resultado.json").read_text())
    assert len(dados["itens"]) == 4
    html = (saida / "relatorio.html").read_text()
    assert "Juros-TD" in html and "</script>" in html
    assert (saida / "backlog.csv").read_text().count("\n") == 4


def test_sem_chave_explica_o_que_fazer(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        ia.Gemini()
