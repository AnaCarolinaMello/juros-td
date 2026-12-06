# Juros-TD: quais dívidas técnicas estão cobrando juros?

Prova de conceito para a atividade **LegacyTech: IA para Evolução de Sistemas Legados**.

O Juros-TD encontra **dívida técnica autoadmitida** (comentários `TODO`, `FIXME`, `HACK`, `XXX`,
"workaround"...) em um sistema legado e responde a uma pergunta prática: **por qual dívida começar?**
Para isso ele mede no histórico git quanto cada dívida está custando (os **juros**), usa IA (Google
Gemini) para estimar quanto custa pagá-la (o **principal**) e gera um plano de pagamento verificável.

## 1. O problema

Sistemas legados acumulam centenas de comentários do tipo `// TODO: implement this properly`. Esses
comentários são **dívida técnica autoadmitida** (SATD, *self-admitted technical debt*; Potdar & Shihab,
2014): o desenvolvedor sabia que a solução era provisória e registrou isso. Estudos mostram que boa parte
dessas dívidas permanece no código por anos (Bavota & Russo, 2016).

O problema não é encontrar esses comentários (um `grep` faz isso), e sim **priorizá-los**:

* **Nem toda dívida cobra juros.** Um `TODO` num arquivo que ninguém altera há 10 anos custa pouco.
  O mesmo `TODO` numa função complexa, alterada todo mês e cheia de correções de defeito, custa caro a
  cada mudança.
* **A lista não diz o custo de pagar.** Sem estimar o esforço (principal), a equipe não sabe o que cabe
  numa sprint.
* **Ruído.** Muitos candidatos não são dívida (ex.: o nome "TBD Networks" num crédito de autor, uma linha
  de changelog com "workaround").

**Tipos de dívida envolvidos:** a SATD atravessa a taxonomia de Alves et al. (2016): código, design,
defeito, requisito (funcionalidade incompleta), teste, documentação, build e arquitetura.
**Causas típicas:** pressão de prazo, conhecimento incompleto na época, decisões provisórias que viraram
permanentes. **Consequências:** custo crescente de manutenção, defeitos recorrentes no mesmo lugar,
medo de mudar código legado (Lehman, 1980: sistemas que evoluem ficam mais complexos se nada for feito).

## 2. A proposta

| | |
|---|---|
| **Objetivo** | Transformar a lista de SATD num backlog priorizado e justificado por evidências. |
| **Usuários** | Líderes técnicos e mantenedores de sistemas legados que precisam decidir onde investir o tempo reservado para dívida. |
| **Entrada** | Um repositório git local (qualquer linguagem com comentários `//`, `#` ou `--`). |
| **Saída** | Relatório HTML interativo, `backlog.csv` e `resultado.json`. |
| **Atividade apoiada** | Gestão de dívida técnica: identificação → medição → priorização → planejamento do pagamento → revisão. |

### Como funciona

```mermaid
flowchart LR
  A[Repositório git] --> B[1. Extração de SATD<br/>padrões em comentários]
  B --> C[2. Contexto<br/>função + complexidade<br/>lizard]
  B --> D[3. Histórico<br/>blame, churn, correções<br/>git log -M]
  C --> E[Juros 0-100<br/>só dados objetivos]
  D --> E
  E --> F[4. IA Gemini nos top-N<br/>é dívida? tipo, principal,<br/>ação, verificação]
  F --> G{Validação<br/>schema + ancoragem}
  G -- ok --> H[5. WSJF = juros/principal<br/>plano por sprint]
  G -- falhou --> I[heurística + alerta] --> H
  H --> J[Relatório HTML<br/>com revisão humana]
```

1. **Extração.** Procura marcadores fortes (`TODO`, `FIXME`, `HACK`, `XXX`, `KLUDGE`, `TBD`) e fracos
   ("workaround", "ugly", "not implemented"...) apenas dentro de comentários, ignorando URLs.
2. **Contexto.** Identifica a função onde o comentário está, sua complexidade ciclomática e recorta o
   trecho de código.
3. **Histórico (juros).** Para o arquivo de cada item, seguindo renomeações:
   * `commits_recentes`: commits nos últimos 24 meses (o código ainda é mexido? *hotspot*, Tornhill 2015);
   * `commits_desde`: commits desde que a linha da dívida foi introduzida (`git blame`);
   * `correcoes_desde`: desses, quantos são correções de defeito;
   * ignora commits em massa (mais de 50 arquivos) e mensagens cosméticas ("Fix Javadoc warnings").

   **Juros** = soma ponderada dos percentis desses sinais + complexidade
   (30% recentes, 20% desde, 30% correções, 20% complexidade), de 0 a 100.
4. **IA.** Os *N* itens de maior juros (padrão 30) vão ao Gemini em lotes, com o trecho numerado e as
   métricas. A IA devolve JSON estruturado: se é dívida, tipo, principal (P/M/G), consequência, ação
   sugerida, riscos da mudança, **checklist de verificação** e linhas de evidência.
5. **Priorização.** WSJF (*weighted shortest job first*, Reinertsen 2009) = juros ÷ pontos do principal
   (P=1, M=3, G=8). Um plano guloso distribui os itens nas sprints conforme a capacidade reservada.

### Papel da IA, e por que só nesse ponto

A divisão de trabalho é a principal decisão de projeto:

| Decisão | Quem decide | Por quê |
|---|---|---|
| Quanto a dívida custa (juros) | **Histórico git + métricas** | Precisa ser reproduzível e auditável; a IA não tem acesso ao histórico e poderia inventar números. |
| Se é mesmo dívida, tipo, esforço de pagar | **IA** | Exige interpretar linguagem natural e código: onde regras fixas falham (veja a seção "IA × heurística" do relatório). |
| Aceitar a recomendação | **Pessoa** | A IA pode errar; o relatório traz botões de aceitar/ajustar/rejeitar e exporta as decisões. |

**Salvaguardas implementadas** (em `juros/ia.py`):
* saída com **JSON Schema** e validação com pydantic (tipos e enums);
* **checagem de ancoragem**: se a IA cita linhas que não existem no trecho enviado, o item recebe alerta
  de possível alucinação;
* respostas inválidas ou ausentes **caem para a heurística** e ficam sinalizadas, sem derrubar a execução;
* alerta quando a IA descarta um `TODO/FIXME` (descarte de marcador forte precisa ser conferido) ou tem
  confiança abaixo de 0,6;
* **cache por conteúdo**: a mesma entrada não é reenviada (reprodutibilidade e economia de cota);
* troca automática de modelo se o configurado não existir, e espera exponencial em limite de taxa.

### Originalidade em relação às ferramentas de referência

* **SATDBailiff / DebtViz / TagDebt** identificam, classificam e acompanham SATD. O Juros-TD parte da
  SATD, mas foca em **quanto ela custa** e **em que ordem pagar**.
* **AnaConDebt** apoia a avaliação de juros e a priorização com base em julgamento da equipe. O Juros-TD
  **mede os juros automaticamente** a partir de evidências do repositório e usa a IA só onde é preciso
  interpretar código (o principal).
* **Cada peça isolada já existe**, e a PoC se apoia nelas: Kamei et al. (2016) propuseram medir os
  juros de SATD com métricas de código ao longo do histórico; o PRESTI (Li, Soliman & Avgeriou) estima
  o esforço de pagamento de SATD a partir do texto com aprendizado profundo; o CodeScene (comercial)
  prioriza dívida cruzando saúde do código com frequência de mudança (*hotspots*); e há estudos sobre
  LLMs gerando o pagamento automático de SATD (Mastropaolo et al., 2023; Sheikhaei et al., 2025).
* O que é próprio do Juros-TD é a **combinação num fluxo de decisão**: juros de SATD medidos
  automaticamente no git (incluindo correções de defeito desde a introdução da dívida) + principal
  estimado por LLM com o código em contexto + **checagem de ancoragem** da resposta + WSJF + plano por
  sprint com capacidade + revisão humana registrada. Como o enunciado permite, a originalidade está na
  abordagem e na combinação, não num algoritmo inédito.

## 3. Instalação e uso

Requer Python 3.10+ e git.

```bash
git clone https://github.com/AnaCarolinaMello/juros-td.git
cd juros-td
pip install -r requirements.txt

# projeto legado usado na demonstração (clone completo, não use --depth)
git clone https://github.com/jfree/jfreechart.git ../jfreechart

# 1) sem IA (não precisa de chave) — linha de base heurística
python -m juros ../jfreechart --sem-ia --saida saida/sem-ia

# 2) com IA (Gemini)
cp .env.example .env
python -m juros ../jfreechart --saida saida/com-ia
```

Abra `saida/com-ia/relatorio.html` no navegador.

A chave do Gemini é gratuita em <https://aistudio.google.com/apikey>. **Nunca** coloque a chave no
código nem no repositório.

Opções úteis:

| Opção | Padrão | Efeito |
|---|---|---|
| `--top N` | 30 | quantos itens de maior juros vão para a IA |
| `--lote N` | 6 | itens por requisição (30 itens = 5 requisições) |
| `--pausa S` | 4 | segundos entre requisições (limite do nível gratuito) |
| `--modelo NOME` | — | modelo Gemini; também aceita a variável `GEMINI_MODEL` |
| `--capacidade P` / `--sprints N` | 8 / 3 | pontos de dívida por sprint e nº de sprints do plano |
| `--sem-testes` | — | ignora código de teste |
| `--sem-fracos` | — | usa só `TODO/FIXME/HACK/XXX/KLUDGE/TBD` |

Sem `--modelo`, a ferramenta tenta `gemini-3.5-flash`, depois `gemini-3.1-flash-lite` e
`gemini-2.5-flash`. Se nenhum estiver disponível na sua conta, consulte a lista de modelos no AI Studio e
use `--modelo`.

### Exemplo já gerado

`exemplos/jfreechart-sem-ia/` contém a saída real da execução **sem IA** sobre o JFreeChart
(commit `98d9c90b6e`, 4.305 commits desde 2007): 105 candidatos, 85 marcadores fortes, executado em ~8 s.
Gere a versão com IA com sua chave para comparar as duas.

### Testes

```bash
python -m pytest -q
```

Os 16 testes criam um repositório git sintético com histórico conhecido (renomeação, correções,
commit em massa, commit cosmético) e verificam extração, métricas, juros, WSJF, capacidade das sprints,
validação das respostas da IA (resposta válida, linha inexistente, enum inválido, item omitido, falha de
rede), cache e a troca de modelo do Gemini (com o SDK simulado).

## 4. Fundamentação conceitual

* **Metáfora da dívida técnica** (Cunningham, 1992): atalhos geram uma dívida cujo **principal** é o
  custo de corrigi-la e cujos **juros** são o esforço extra pago em cada mudança enquanto ela existe.
  A ferramenta torna os dois explícitos e separados.
* **Definição e gestão** (Avgeriou et al., 2016; Kruchten, Nord & Ozkaya, 2019): dívida é uma
  propriedade interna que afeta a manutenibilidade e a evolução; geri-la envolve identificar, medir,
  priorizar, pagar e monitorar. O Juros-TD cobre identificação → priorização → plano.
* **Quadrante de Fowler** (2009): SATD é, por definição, dívida **deliberada** (quem escreveu sabia).
  Isso a torna o ponto de partida mais barato em legados: o próprio código diz onde está o problema.
* **Juros só existem onde há mudança**: um sistema legado estável pode conviver com sua dívida; o custo
  aparece nos *hotspots* (Tornhill, 2015). Daí o peso do histórico recente.
* **Leis de Lehman** (1980): a complexidade de um sistema em evolução cresce se não houver trabalho
  ativo para reduzi-la; o plano por sprint representa esse trabalho contínuo e com capacidade reservada.
* **Priorização por custo do atraso** (WSJF): pagar primeiro o que gera mais juros por unidade de
  esforço.

## 5. Limitações e riscos

* **Juros por arquivo, não por linha.** Um arquivo muito alterado eleva os juros de todas as dívidas
  dele, mesmo que a mudança tenha sido longe do comentário.
* **Histórico incompleto.** Em projetos migrados (o JFreeChart veio do SVN em 2007), dívidas mais antigas
  aparecem como introduzidas na data da migração.
* **"Correção" inferida pela mensagem do commit**; mensagens ruins geram falsos positivos/negativos.
* **Só encontra dívida comentada.** Dívida não admitida (código duplicado sem comentário, falta de testes)
  fica de fora; seria preciso combinar com análise estática.
* **Pesos definidos por julgamento**, não calibrados com dados de custo real da equipe.
* **Riscos da IA:** pode descartar dívida real, errar o esforço ou sugerir uma refatoração que quebra a
  API pública. Por isso a IA nunca define os juros, toda saída é validada e o relatório exige revisão
  humana. **Privacidade:** o trecho de código é enviado ao serviço do Google; para código confidencial,
  use `--sem-ia` ou um modelo local.

### Implementado × não implementado

| Implementado | Planejado (não implementado) |
|---|---|
| Extração de SATD multilinguagem | Juros por linha/função com `git log -L` |
| Métricas de histórico seguindo renomeações | Integração com issues (bugs ligados a cada arquivo) |
| Juros, WSJF, quadrantes, plano por sprint | Calibração dos pesos com dados históricos de esforço |
| Análise com Gemini, validação, cache, fallback | Outros provedores de IA (OpenAI, Ollama) |
| Relatório HTML com revisão e exportação | Acompanhamento da evolução entre execuções (tendência dos juros) |
| CSV/JSON para backlog | Bot de pull request que avisa quando uma mudança toca uma dívida de juros alto |

## 6. Serviços e modelos de IA utilizados

* **Google Gemini API** via SDK oficial `google-genai`, modelo padrão `gemini-3.5-flash` (configurável).
* Bibliotecas: `lizard` (complexidade ciclomática), `pydantic` (validação). Nenhum modelo foi treinado.

## Estrutura

```
juros/
  satd.py          extração de comentários de dívida
  complexidade.py  função, complexidade e trecho (lizard)
  historico.py     mineração do git: blame, churn, correções, renomeações
  pontuacao.py     juros, WSJF, quadrantes, plano por sprint
  ia.py            prompt, Gemini, validação, cache, heurística
  relatorio.py     relatório HTML autocontido
  __main__.py      linha de comando
tests/             testes com repositório git sintético
exemplos/          saída real sobre o JFreeChart (sem IA)
docs/roteiro_video.md
```

## Referências

* Alves, N. S. R. et al. (2016). Identification and management of technical debt: A systematic mapping study. *Information and Software Technology*, 70.
* Avgeriou, P., Kruchten, P., Ozkaya, I., Seaman, C. (2016). Managing Technical Debt in Software Engineering (Dagstuhl Seminar 16162). *Dagstuhl Reports*, 6(4).
* Bavota, G., Russo, B. (2016). A large-scale empirical study on self-admitted technical debt. *MSR 2016*.
* Cunningham, W. (1992). The WyCash Portfolio Management System. *OOPSLA '92 Experience Report*.
* Fowler, M. (2009). *Technical Debt Quadrant*. martinfowler.com.
* Kamei, Y., Maldonado, E. S., Shihab, E., Ubayashi, N. (2016). Using analytics to quantify interest of self-admitted technical debt. *TDA 2016 (APSEC)*, CEUR-WS vol. 1771.
* Li, Y., Soliman, M., Avgeriou, P. PRESTI: Predicting repayment effort of self-admitted technical debt using textual information. arXiv:2309.06020.
* Mastropaolo, A. et al. (2023). Towards automatically addressing self-admitted technical debt: How far are we? arXiv:2308.08943.
* Sheikhaei, M. S., Tian, Y., Wang, S., Xu, B. (2025). Understanding the effectiveness of LLMs in automated self-admitted technical debt repayment. arXiv:2501.09888.
* Tornhill, A. CodeScene: priorização de dívida técnica por hotspots. <https://codescene.io/docs/guides/technical/hotspots.html>
* Kruchten, P., Nord, R., Ozkaya, I. (2019). *Managing Technical Debt: Reducing Friction in Software Development*. Addison-Wesley.
* Lehman, M. M. (1980). Programs, life cycles, and laws of software evolution. *Proceedings of the IEEE*, 68(9).
* Maldonado, E. S., Shihab, E. (2015). Detecting and quantifying different types of self-admitted technical debt. *MTD 2015*.
* Potdar, A., Shihab, E. (2014). An exploratory study on self-admitted technical debt. *ICSME 2014*.
* Reinertsen, D. (2009). *The Principles of Product Development Flow*. Celeritas.
* Tornhill, A. (2015). *Your Code as a Crime Scene*. Pragmatic Bookshelf.
