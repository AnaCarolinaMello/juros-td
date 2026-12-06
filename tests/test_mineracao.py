from juros.complexidade import enriquecer
from juros.historico import Historico, eh_correcao
from juros.satd import extrair_satd


def test_extrai_marcadores_e_ignora_url(repo_sintetico):
    itens = extrair_satd(repo_sintetico)
    por_marcador = {(i.arquivo, i.marcador) for i in itens}
    assert ("pagamento.py", "TODO") in por_marcador
    assert ("Relatorio.java", "FIXME") in por_marcador
    assert ("Relatorio.java", "HACK") in por_marcador
    assert ("Relatorio.java", "workaround") in por_marcador
    assert not any("exemplo.com" in i.texto for i in itens)
    todo = next(i for i in itens if i.marcador == "TODO")
    assert "cada tipo novo" in todo.texto
    assert len(itens) == 4


def test_sem_marcadores_fracos(repo_sintetico):
    itens = extrair_satd(repo_sintetico, usar_fracos=False)
    assert all(i.forca == "forte" for i in itens) and len(itens) == 3


def test_contexto_da_funcao(repo_sintetico):
    itens = extrair_satd(repo_sintetico)
    enriquecer(repo_sintetico, itens)
    todo = next(i for i in itens if i.marcador == "TODO")
    assert todo.funcao == "calcular"
    assert todo.complexidade >= 6
    assert "def calcular" in todo.trecho


def test_classificacao_de_mensagens():
    assert eh_correcao("Fix bug no tipo b")
    assert eh_correcao("Corrige erro de arredondamento")
    assert not eh_correcao("Fix javadoc warnings")
    assert not eh_correcao("Adiciona tipo c")


def test_historico_segue_renomeacao_e_conta_juros(repo_sintetico):
    h = Historico(repo_sintetico)
    m = h.metricas("pagamento.py", 2)
    assert m["commits_total_arquivo"] == 6
    assert m["commits_desde"] == 5
    assert m["correcoes_desde"] == 2
    assert m["introduzida_em"] == "2020-09-13"
