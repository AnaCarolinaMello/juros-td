from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .config import ErroConfiguracao, chave_configurada, mascarar

VERSAO_PROMPT = "v3"
TIPOS = ["arquitetura", "design", "codigo", "defeito", "teste", "documentacao",
         "requisito", "build_infra"]
MODELOS_PADRAO = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"]


class Analise(BaseModel):
    id: str
    e_divida: bool
    confianca: float = Field(ge=0, le=1)
    tipo: Literal["arquitetura", "design", "codigo", "defeito", "teste", "documentacao",
                  "requisito", "build_infra"]
    principal: Literal["P", "M", "G"]
    justificativa_principal: str
    resumo: str
    consequencia: str
    acao_sugerida: list[str]
    riscos_da_mudanca: str
    verificacao: list[str]
    linhas_evidencia: list[int]


class RespostaLote(BaseModel):
    analises: list[Analise]


def esquema_resposta() -> dict:
    bruto = RespostaLote.model_json_schema()
    defs = bruto.pop("$defs", {})

    def expandir(no):
        if isinstance(no, dict):
            if "$ref" in no:
                return expandir(defs[no["$ref"].split("/")[-1]])
            return {k: expandir(v) for k, v in no.items() if k != "title"}
        if isinstance(no, list):
            return [expandir(v) for v in no]
        return no
    return expandir(bruto)


INSTRUCOES = """Você é um engenheiro de software sênior especializado em manutenção e evolução
de sistemas legados. Analise candidatos a DÍVIDA TÉCNICA AUTOADMITIDA (SATD): comentários
em que um desenvolvedor sinaliza que algo está incompleto, provisório ou mal resolvido.

Para CADA candidato, responda em português:
- e_divida: true se o comentário admite uma dívida real e ainda presente no código.
  false se for falso positivo (ex.: "temporary storage" descrevendo um campo, histórico de
  changelog, comentário que documenta comportamento intencional, dívida já resolvida no trecho).
- confianca: 0 a 1.
- tipo (taxonomia de Alves et al.): arquitetura | design | codigo | defeito | teste |
  documentacao | requisito (funcionalidade incompleta) | build_infra.
- principal: esforço para PAGAR a dívida, considerando o trecho: P (horas, mudança local),
  M (1-3 dias, várias funções ou testes novos), G (semana+, mudança de API/arquitetura).
- justificativa_principal: 1 frase.
- resumo: o que é a dívida, em 1 frase.
- consequencia: que custo ou risco ela gera enquanto não é paga (os "juros"), 1-2 frases.
- acao_sugerida: 2 a 4 passos concretos de pagamento (refatoração, teste, implementação).
- riscos_da_mudanca: o que pode quebrar ao pagar (compatibilidade, API pública, etc.).
- verificacao: 2 a 3 checagens que um HUMANO deve fazer antes de aceitar a recomendação.
- linhas_evidencia: números de linha (do trecho mostrado) que sustentam sua análise.

Baseie-se apenas no código mostrado. Se faltar contexto, diga isso na verificação e reduza a
confiança. Não invente APIs nem arquivos. Os "juros" já foram medidos pelo histórico git e são
mostrados só como contexto: não os recalcule."""


def _trecho_numerado(item: dict) -> str:
    linhas = item["trecho"].split("\n")
    return "\n".join(f"{item['trecho_inicio'] + i:5d}| {l}" for i, l in enumerate(linhas))


def montar_prompt(lote: list[dict]) -> str:
    blocos = []
    for it in lote:
        m = it["metricas"]
        blocos.append(
            f"### Candidato {it['id']}\n"
            f"Arquivo: {it['arquivo']} (linha {it['linha']})\n"
            f"Função: {it.get('funcao') or '(fora de função)'} | complexidade ciclomática: "
            f"{it.get('complexidade', 0)}\n"
            f"Comentário: {it['texto']}\n"
            f"Contexto do histórico: dívida introduzida em {m['introduzida_em']}; "
            f"{m['commits_desde']} commits e {m['correcoes_desde']} correções de defeito no "
            f"arquivo desde então.\n"
            f"Trecho:\n```\n{_trecho_numerado(it)}\n```"
        )
    return INSTRUCOES + "\n\nResponda com um objeto JSON {\"analises\": [...]} com um item por " \
        "candidato, na mesma ordem, usando o mesmo id.\n\n" + "\n\n".join(blocos)


REGRAS_TIPO = [
    ("teste", r"\btests?\b|\bjunit\b|\bassert"),
    ("documentacao", r"\bjavadoc\b|\bdocument|\bcomment"),
    ("defeito", r"\bbug\b|\bwrong\b|\bincorrect|\bbroken\b|check this|\bfix\b|reversed|\berror\b"),
    ("requisito", r"implement|complete this|not supported|\bsupport\b|\bmissing\b|\badd\b"),
    ("build_infra", r"\bbuild\b|\bmaven\b|\bgradle\b|\bjdk\b|\bjava \d"),
    ("design", r"generic|refactor|duplicat|ugly|hack|workaround|clean|serializ|design|move"),
]


def analise_heuristica(item: dict) -> dict:
    texto = item["texto"].lower()
    tipo = next((t for t, rx in REGRAS_TIPO if re.search(rx, texto)), "codigo")
    ccn, nloc = item.get("complexidade", 0), item.get("nloc_funcao", 0)
    principal = "P" if ccn <= 5 and nloc <= 30 else ("M" if ccn <= 15 else "G")
    forte = item["forca"] == "forte"
    return Analise(
        id=item["id"], e_divida=forte, confianca=0.5 if forte else 0.3, tipo=tipo,
        principal=principal,
        justificativa_principal=f"Regra fixa: complexidade {ccn}, {nloc} linhas na função.",
        resumo=item["texto"][:160],
        consequencia="Não avaliada (modo heurístico).",
        acao_sugerida=["Ler o trecho e confirmar se a dívida ainda existe."],
        riscos_da_mudanca="Não avaliados (modo heurístico).",
        verificacao=["Confirmar manualmente tipo e esforço estimados por regra fixa."],
        linhas_evidencia=[item["linha"]],
    ).model_dump() | {"fonte": "heuristica", "alertas": [] if forte else
                      ["Marcador fraco: candidato incerto, sem IA para confirmar."]}


def validar(bruto: dict, item: dict) -> tuple[dict | None, list[str]]:
    try:
        an = Analise.model_validate(bruto)
    except ValidationError as e:
        return None, [f"Resposta da IA inválida: {e.errors()[0]['msg']}"]
    alertas = []
    if an.id != item["id"]:
        return None, [f"IA respondeu id {an.id} para o item {item['id']}"]
    ini = item["trecho_inicio"]
    fim = ini + item["trecho"].count("\n")
    fora = [n for n in an.linhas_evidencia if not ini <= n <= fim]
    if fora:
        alertas.append(f"IA citou linhas fora do trecho analisado: {fora} — possível alucinação.")
    if not an.linhas_evidencia:
        alertas.append("IA não apontou linhas de evidência.")
    if an.confianca < 0.6:
        alertas.append(f"Confiança baixa da IA ({an.confianca:.2f}).")
    if not an.e_divida and item["forca"] == "forte":
        alertas.append("IA descartou um marcador forte (TODO/FIXME): confirmar o descarte.")
    return an.model_dump(), alertas


class Gemini:
    def __init__(self, modelo: str | None = None, pausa: float = 4.0):
        from google import genai
        chave, self.origem_chave = chave_configurada()
        self.chave_mascarada = mascarar(chave)
        self.cliente = genai.Client(api_key=chave)
        self.modelos = [modelo] if modelo else (
            [os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") else list(MODELOS_PADRAO))
        self.modelo = self.modelos[0]
        self.pausa = pausa

    def gerar(self, prompt: str) -> dict:
        from google.genai import errors, types
        config = types.GenerateContentConfig(
            temperature=0.2, response_mime_type="application/json",
            response_json_schema=esquema_resposta())
        tentativa = 0
        while True:
            try:
                resp = self.cliente.models.generate_content(
                    model=self.modelo, contents=prompt, config=config)
                time.sleep(self.pausa)
                return json.loads(resp.text)
            except errors.APIError as e:
                traduzido = self._erro_de_chave(e)
                if traduzido:
                    raise traduzido from e
                if e.code == 404 and len(self.modelos) > 1:
                    self.modelos.pop(0)
                    self.modelo = self.modelos[0]
                    print(f"  modelo indisponível, tentando {self.modelo}")
                    continue
                if e.code in (429, 500, 503) and tentativa < 5:
                    espera = 2 ** tentativa * 10
                    print(f"  limite/erro temporário ({e.code}); aguardando {espera}s")
                    time.sleep(espera)
                    tentativa += 1
                    continue
                raise


    def _erro_de_chave(self, e) -> ErroConfiguracao | None:
        texto = str(e)
        if e.code in (400, 401, 403) and ("API key" in texto or "API_KEY" in texto
                                          or "PERMISSION_DENIED" in texto):
            return ErroConfiguracao(
                f"O Google recusou a chave {self.chave_mascarada} (lida de {self.origem_chave}): "
                f"{getattr(e, 'message', None) or texto[:200]}\n"
                "Confira se copiou a chave inteira, sem espaços ou aspas, em "
                "https://aistudio.google.com/apikey, e se não há uma chave antiga definida no terminal.")
        return None

    def listar_modelos(self) -> list[str]:
        from google.genai import errors
        try:
            modelos = list(self.cliente.models.list())
        except errors.APIError as e:
            raise (self._erro_de_chave(e) or e) from e
        nomes = []
        for m in modelos:
            acoes = getattr(m, "supported_actions", None) or []
            if "gemini" in (m.name or "") and (not acoes or "generateContent" in acoes):
                nomes.append(m.name.removeprefix("models/"))
        return nomes


def _chave_cache(modelo: str, item: dict) -> str:
    base = json.dumps([VERSAO_PROMPT, modelo, item["arquivo"], item["texto"], item["trecho"]])
    return hashlib.sha256(base.encode()).hexdigest()[:24]


def analisar(itens: list[dict], provedor, pasta_cache: Path, tamanho_lote: int = 6,
             log=print) -> None:
    pasta_cache.mkdir(parents=True, exist_ok=True)
    pendentes = []
    for it in itens:
        arq = pasta_cache / f"{_chave_cache(provedor.modelo, it)}.json"
        if arq.exists():
            dados = json.loads(arq.read_text(encoding="utf-8"))
            it["analise"] = dados
        else:
            pendentes.append(it)
    log(f"  {len(itens) - len(pendentes)} itens vindos do cache, {len(pendentes)} a analisar")

    for i in range(0, len(pendentes), tamanho_lote):
        lote = pendentes[i:i + tamanho_lote]
        log(f"  lote {i // tamanho_lote + 1}: {', '.join(x['id'] for x in lote)}")
        try:
            resposta = provedor.gerar(montar_prompt(lote))
            brutos = {a.get("id"): a for a in resposta.get("analises", []) if isinstance(a, dict)}
        except ErroConfiguracao:
            raise
        except Exception as e:
            log(f"  falha na IA ({type(e).__name__}: {e}); usando heurística no lote")
            brutos = {}
        for it in lote:
            analise, alertas = (validar(brutos[it["id"]], it) if it["id"] in brutos
                                else (None, ["IA não devolveu análise para este item."]))
            if analise is None:
                analise = analise_heuristica(it)
                analise["alertas"] = alertas + analise["alertas"]
            else:
                analise |= {"fonte": f"ia:{provedor.modelo}", "alertas": alertas}
                arq = pasta_cache / f"{_chave_cache(provedor.modelo, it)}.json"
                arq.write_text(json.dumps(analise, ensure_ascii=False, indent=1), encoding="utf-8")
            it["analise"] = analise
