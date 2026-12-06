"""Relatório HTML autocontido (um único arquivo, sem dependências externas)."""
from __future__ import annotations

import json

MODELO = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Juros-TD · __REPO__</title>
<style>
:root{--bg:#f7f7f5;--s1:#fff;--t1:#191919;--t2:#666;--ln:#e3e3df;--acc:#257de0;--acc2:#cce3fd;
--ok:#0a7d1f;--warn:#9a6700;--bad:#c62f30;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--s1:#191919;--t1:#efefef;--t2:#9c9c9c;--ln:#2e2e2e;
--acc:#338ced;--acc2:#0e3d7e;--ok:#3fc458;--warn:#e0a52b;--bad:#eb6263}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t1);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 20px 80px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 12px}h3{font-size:15px;margin:0 0 6px}
.sub{color:var(--t2);font-size:13.5px}.card{background:var(--s1);border:1px solid var(--ln);border-radius:10px;padding:16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-top:18px}
.kpi .v{font-size:28px;font-weight:650;font-variant-numeric:tabular-nums}.kpi .l{color:var(--t2);font-size:13px}
.grid2{display:grid;grid-template-columns:1.4fr 1fr;gap:16px}@media(max-width:860px){.grid2{grid-template-columns:1fr}}
svg text{fill:var(--t2);font-size:11.5px}svg .q{fill:var(--t2);font-size:12px;font-weight:600;opacity:.75}
.dot{fill:var(--acc);stroke:var(--s1);stroke-width:2;cursor:pointer}.dot:hover{r:9}
#tip{position:fixed;pointer-events:none;background:var(--s1);border:1px solid var(--ln);border-radius:8px;
padding:8px 10px;font-size:12.5px;max-width:320px;box-shadow:0 4px 16px rgba(0,0,0,.15);display:none;z-index:9}
table{width:100%;border-collapse:collapse;font-size:13.5px}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--ln);vertical-align:top}
th{color:var(--t2);font-weight:600;font-size:12.5px;cursor:pointer;white-space:nowrap}td.n{text-align:right;font-variant-numeric:tabular-nums}
tr.lin{cursor:pointer}tr.lin:hover td{background:color-mix(in srgb,var(--acc) 7%,transparent)}
.tag{display:inline-block;padding:1px 7px;border-radius:999px;font-size:12px;border:1px solid var(--ln);white-space:nowrap}
.filtros{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}select,input,button{font:inherit;font-size:13.5px;
padding:5px 9px;border:1px solid var(--ln);border-radius:7px;background:var(--s1);color:var(--t1)}
button{cursor:pointer}button.sel{background:var(--acc);color:#fff;border-color:var(--acc)}
.item{margin-bottom:12px}.item summary{cursor:pointer;list-style:none}.item summary::-webkit-details-marker{display:none}
.cab{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.rk{font-weight:700;color:var(--acc);min-width:34px}
pre{background:var(--bg);border:1px solid var(--ln);border-radius:8px;padding:10px;overflow:auto;font:12px/1.45 var(--mono);max-height:340px}
pre .hl{background:color-mix(in srgb,var(--acc) 22%,transparent);display:inline-block;width:100%}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:12px}@media(max-width:860px){.cols{grid-template-columns:1fr}}
.alerta{color:var(--warn);font-size:13px}.alerta::before{content:"⚠ "}
.barra{height:8px;border-radius:4px;background:var(--acc);display:inline-block;vertical-align:middle}
.comp{display:grid;grid-template-columns:170px 1fr 44px;gap:6px;align-items:center;font-size:12.5px}
.trilho{background:var(--ln);border-radius:4px;height:8px}
.sprint{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.decisao{display:flex;gap:6px;margin-top:10px;align-items:center;flex-wrap:wrap}
a{color:var(--acc)}code{font-family:var(--mono);font-size:12.5px}
ul{margin:4px 0;padding-left:20px}.muted{color:var(--t2)}
</style></head><body><main>
<div class="sub">Relatório gerado por <b id="ferr"></b></div>
<h1>Dívida técnica autoadmitida, priorizada por juros</h1>
<div class="sub" id="meta"></div>
<div class="kpis" id="kpis"></div>

<h2>Matriz juros × principal</h2>
<div class="grid2">
 <div class="card"><svg id="matriz" viewBox="0 0 640 380" width="100%" role="img"
  aria-label="Dispersão das dívidas por juros e principal"></svg>
  <div class="sub">Cada ponto é uma dívida confirmada. Juros (0–100) vêm do histórico git e da complexidade;
  o principal (P/M/G) é o esforço de pagamento estimado. Passe o mouse para ver, clique para abrir.</div></div>
 <div class="card"><h3>Dívidas confirmadas por tipo</h3><div id="tipos"></div>
  <h3 style="margin-top:18px">Origem da classificação</h3><div id="fontes"></div></div>
</div>

<h2>Plano de pagamento sugerido</h2>
<div class="sub" id="planosub" style="margin-bottom:10px"></div>
<div class="sprint" id="plano"></div>

<h2>Ranking (WSJF = juros ÷ pontos do principal)</h2>
<div class="filtros"><input id="busca" placeholder="Buscar arquivo ou texto" size="28">
<select id="ftipo"><option value="">Todos os tipos</option></select>
<select id="fquad"><option value="">Todos os quadrantes</option></select>
<button id="exportar">Exportar decisões da revisão (CSV)</button></div>
<div class="card" style="padding:0;overflow:auto"><table id="tab"><thead><tr>
<th data-k="ranking">#</th><th data-k="id">ID</th><th>Local</th><th data-k="tipo">Tipo</th>
<th data-k="juros">Juros</th><th data-k="pontos">Principal</th><th data-k="wsjf">WSJF</th><th>Quadrante</th><th>Revisão</th>
</tr></thead><tbody></tbody></table></div>

<h2>Detalhes e revisão humana</h2>
<div class="sub" style="margin-bottom:10px">Nenhuma recomendação deve ser aplicada sem revisão.
Marque cada item como aceito, ajustado ou rejeitado e exporte as decisões para o backlog da equipe.</div>
<div id="detalhes"></div>

<h2>Descartados como falso positivo</h2>
<div class="sub" style="margin-bottom:10px">Candidatos encontrados pelos padrões de texto que a classificação
considerou não serem dívida. Confira especialmente os que tinham marcador forte (TODO/FIXME).</div>
<div class="card" style="padding:0;overflow:auto"><table id="desc"><thead><tr><th>ID</th><th>Local</th>
<th>Comentário</th><th>Motivo</th></tr></thead><tbody></tbody></table></div>

<h2>IA × heurística</h2>
<div class="sub" style="margin-bottom:10px" id="divsub"></div>
<div class="card" style="padding:0;overflow:auto"><table id="div"><thead><tr><th>ID</th><th>Comentário</th>
<th>Heurística</th><th>IA</th></tr></thead><tbody></tbody></table></div>

<h2>Como os números foram calculados</h2>
<div class="card" id="metodo"></div>
</main><div id="tip"></div>
<script type="application/json" id="dados">__DADOS__</script>
<script>
const D=JSON.parse(document.getElementById('dados').textContent);
const M=D.meta, I=D.itens, byId=Object.fromEntries(I.map(x=>[x.id,x]));
const C=I.filter(x=>x.analise.e_divida).sort((a,b)=>a.ranking-b.ranking);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $=s=>document.querySelector(s);
const TIPOS={arquitetura:'Arquitetura',design:'Design',codigo:'Código',defeito:'Defeito',teste:'Teste',
 documentacao:'Documentação',requisito:'Requisito',build_infra:'Build/infra'};
const NP={P:'P (horas)',M:'M (dias)',G:'G (semana+)'};
const local=x=>`${x.arquivo.split('/').pop()}:${x.linha}`;
const linkLocal=x=>x.link?`<a href="${esc(x.link)}" target="_blank" rel="noopener">${esc(local(x))}</a>`:esc(local(x));
let decisoes={};try{decisoes=JSON.parse(localStorage.getItem('jurostd:'+M.head)||'{}')}catch(e){}
const salvar=()=>{try{localStorage.setItem('jurostd:'+M.head,JSON.stringify(decisoes))}catch(e){}};

$('#ferr').textContent=M.ferramenta;
$('#meta').innerHTML=`Projeto <b>${esc(M.repositorio)}</b>${M.remoto?` (<a href="${esc(M.remoto)}">${esc(M.remoto.replace('https://',''))}</a>)`:''}
 · commit <code>${esc(M.head.slice(0,10))}</code> · IA: <b>${esc(M.modelo)}</b>${M.top_ia?` nos ${M.top_ia} itens de maior juros`:''} · gerado em ${esc(M.gerado_em)}`;
const descartados=I.filter(x=>!x.analise.e_divida);
const pts=C.reduce((s,x)=>s+x.pontos,0);
const kp=[[I.length,'candidatos encontrados'],[C.length,'dívidas confirmadas'],[descartados.length,'descartadas'],
 [C.filter(x=>x.quadrante==='Pagar já').length,'para pagar já'],[pts,'pontos de principal no total']];
$('#kpis').innerHTML=kp.map(([v,l])=>`<div class="card kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join('');

(function(){
 const W=640,H=380,ml=44,mr=12,mt=14,mb=40,pw=W-ml-mr,ph=H-mt-mb;
 const colX={P:0,M:1,G:2},cw=pw/3;
 const y=v=>mt+ph-(v/100)*ph;
 let s='';
 for(const v of [0,25,50,75,100]) s+=`<line x1="${ml}" x2="${W-mr}" y1="${y(v)}" y2="${y(v)}" stroke="var(--ln)"/>
  <text x="${ml-8}" y="${y(v)+4}" text-anchor="end">${v}</text>`;
 s+=`<line x1="${ml+cw}" x2="${ml+cw}" y1="${mt}" y2="${mt+ph}" stroke="var(--t2)" stroke-dasharray="4 4" opacity=".5"/>
  <line x1="${ml}" x2="${W-mr}" y1="${y(50)}" y2="${y(50)}" stroke="var(--t2)" stroke-dasharray="4 4" opacity=".5"/>`;
 s+=`<text class="q" x="${ml+6}" y="${mt+14}">Pagar já</text><text class="q" x="${W-mr-6}" y="${mt+14}" text-anchor="end">Planejar refatoração</text>
  <text class="q" x="${ml+6}" y="${mt+ph-6}">Pagar quando passar por perto</text><text class="q" x="${W-mr-6}" y="${mt+ph-6}" text-anchor="end">Monitorar / aceitar</text>`;
 ['P','M','G'].forEach((k,i)=>s+=`<text x="${ml+cw*i+cw/2}" y="${H-18}" text-anchor="middle">${NP[k]}</text>`);
 s+=`<text x="${ml+pw/2}" y="${H-2}" text-anchor="middle">principal (esforço para pagar)</text>
  <text transform="translate(12,${mt+ph/2}) rotate(-90)" text-anchor="middle">juros</text>`;
 const cont={};
 for(const x of C){const k=x.analise.principal,i=cont[k]=(cont[k]||0)+1;
  const h=[...x.id].reduce((a,c)=>a*31+c.charCodeAt(0),7)%1000/1000;
  const cx=ml+cw*colX[k]+cw*(0.12+0.76*h);
  s+=`<circle class="dot" r="6" cx="${cx.toFixed(1)}" cy="${y(x.juros).toFixed(1)}" data-id="${x.id}"/>`;}
 const svg=$('#matriz');svg.innerHTML=s;const tip=$('#tip');
 svg.addEventListener('mousemove',e=>{const id=e.target.dataset&&e.target.dataset.id;if(!id){tip.style.display='none';return}
  const x=byId[id];tip.innerHTML=`<b>#${x.ranking} ${x.id}</b> · ${esc(local(x))}<br>${esc(x.analise.resumo)}<br>
  <span class="muted">juros ${x.juros} · principal ${x.analise.principal} · WSJF ${x.wsjf}</span>`;
  tip.style.display='block';tip.style.left=Math.min(e.clientX+14,innerWidth-340)+'px';tip.style.top=(e.clientY+14)+'px'});
 svg.addEventListener('mouseleave',()=>tip.style.display='none');
 svg.addEventListener('click',e=>{const id=e.target.dataset&&e.target.dataset.id;if(id)abrir(id)});
})();

function barras(alvo,pares){const max=Math.max(1,...pares.map(p=>p[1]));
 $(alvo).innerHTML=pares.map(([l,v])=>`<div class="comp" style="grid-template-columns:130px 1fr 30px">
 <span>${esc(l)}</span><span class="trilho"><span class="barra" style="width:${v/max*100}%;display:block"></span></span><span class="n">${v}</span></div>`).join('');}
const ct={};C.forEach(x=>ct[x.analise.tipo]=(ct[x.analise.tipo]||0)+1);
barras('#tipos',Object.entries(ct).sort((a,b)=>b[1]-a[1]).map(([k,v])=>[TIPOS[k]||k,v]));
const cf={};I.forEach(x=>{const f=x.analise.fonte.startsWith('ia')?'IA (validada)':'Heurística';cf[f]=(cf[f]||0)+1});
barras('#fontes',Object.entries(cf));

$('#planosub').textContent=`Capacidade reservada para dívida: ${M.capacidade} pontos por sprint (P=1, M=3, G=8). Itens alocados por ordem de WSJF.`;
$('#plano').innerHTML=D.plano.map(sp=>`<div class="card"><h3>Sprint ${sp.sprint} <span class="muted">· ${sp.pontos}/${M.capacidade} pts</span></h3>
<ul>${sp.itens.map(id=>{const x=byId[id];return `<li><a href="#" data-abrir="${id}">${id}</a> ${esc(x.analise.resumo.slice(0,90))} <span class="muted">(${x.analise.principal})</span></li>`}).join('')||'<li class="muted">—</li>'}</ul></div>`).join('');

const tipoSel=$('#ftipo'),quadSel=$('#fquad');
[...new Set(C.map(x=>x.analise.tipo))].forEach(t=>tipoSel.add(new Option(TIPOS[t]||t,t)));
[...new Set(C.map(x=>x.quadrante))].forEach(q=>quadSel.add(new Option(q,q)));
let ord={k:'ranking',d:1};
const rotDec={aceito:'✔ aceito',ajustado:'✎ ajustado',rejeitado:'✖ rejeitado'};
function tabela(){const q=$('#busca').value.toLowerCase(),t=tipoSel.value,qu=quadSel.value;
 const val=(x,k)=>k==='tipo'?x.analise.tipo:x[k];
 const L=C.filter(x=>(!t||x.analise.tipo===t)&&(!qu||x.quadrante===qu)&&(!q||(x.arquivo+' '+x.texto).toLowerCase().includes(q)))
  .sort((a,b)=>(val(a,ord.k)>val(b,ord.k)?1:-1)*ord.d);
 $('#tab tbody').innerHTML=L.map(x=>`<tr class="lin" data-abrir="${x.id}"><td class="n">${x.ranking}</td><td>${x.id}</td>
 <td>${esc(local(x))}<div class="muted" style="font-size:12px">${esc(x.analise.resumo.slice(0,110))}</div></td>
 <td><span class="tag">${TIPOS[x.analise.tipo]||x.analise.tipo}</span></td><td class="n">${x.juros}</td><td>${x.analise.principal}</td>
 <td class="n">${x.wsjf}</td><td>${esc(x.quadrante)}</td><td>${rotDec[decisoes[x.id]]||'<span class="muted">pendente</span>'}</td></tr>`).join('');}
['#busca','#ftipo','#fquad'].forEach(s=>$(s).addEventListener('input',tabela));
document.querySelectorAll('#tab th[data-k]').forEach(th=>th.addEventListener('click',()=>{const k=th.dataset.k;
 ord={k,d:ord.k===k?-ord.d:(k==='ranking'||k==='id'?1:-1)};tabela()}));
tabela();

const NOMES={commits_recentes:`commits nos últimos ${M.janela_meses} meses`,commits_desde:'commits desde a dívida',
 correcoes_desde:'correções de defeito desde',complexidade:'complexidade da função'};
function trecho(x){return x.trecho.split('\n').map((l,i)=>{const n=x.trecho_inicio+i;
 const marc=n===x.linha||(x.analise.linhas_evidencia||[]).includes(n);
 const t=`${String(n).padStart(5)}| ${esc(l)}`;return marc?`<span class="hl">${t}</span>`:t}).join('\n')}
function detalhe(x){const a=x.analise,m=x.metricas;
 const comp=Object.entries(x.juros_componentes).map(([k,v])=>{const bruto=k==='complexidade'?x.complexidade:m[k];
  return `<div class="comp"><span>${NOMES[k]}: <b>${bruto}</b></span><span class="trilho"><span class="barra" style="width:${v/M.pesos[k]*100}%;display:block"></span></span><span class="n">+${v}</span></div>`}).join('')+
 `<div class="sub">Cada barra vai até o peso máximo do sinal (${Object.entries(M.pesos).map(([k,v])=>v).join(' + ')} = 100).</div>`;
 return `<details class="card item" id="it-${x.id}"><summary><div class="cab"><span class="rk">#${x.ranking}</span><b>${x.id}</b>
 <span>${linkLocal(x)}</span><span class="tag">${TIPOS[a.tipo]||a.tipo}</span><span class="tag">juros ${x.juros}</span>
 <span class="tag">principal ${a.principal}</span><span class="tag">${esc(x.quadrante)}</span></div>
 <div style="margin-top:4px">${esc(a.resumo)}</div></summary>
 <div class="cols"><div><h3>Comentário original</h3><code>${esc(x.texto)}</code>
 <h3 style="margin-top:12px">Por que os juros são ${x.juros}</h3>${comp}
 <div class="sub" style="margin-top:6px">Introduzida em ${m.introduzida_em} (commit <code>${m.commit_introducao}</code>, há ${m.idade_anos} anos)
 · função <code>${esc(x.funcao||'—')}</code></div>
 ${m.exemplos_correcoes.length?`<div class="sub">Correções no arquivo desde então: <ul>${m.exemplos_correcoes.map(c=>`<li><code>${esc(c)}</code></li>`).join('')}</ul></div>`:''}
 </div><div><h3>Análise (${esc(a.fonte==='heuristica'?'heurística':a.fonte)}, confiança ${a.confianca})</h3>
 <p style="margin:4px 0"><b>Consequência:</b> ${esc(a.consequencia)}</p>
 <p style="margin:4px 0"><b>Principal ${a.principal}:</b> ${esc(a.justificativa_principal)}</p>
 <b>Ação sugerida</b><ol style="margin:4px 0;padding-left:20px">${a.acao_sugerida.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>
 <p style="margin:4px 0"><b>Riscos da mudança:</b> ${esc(a.riscos_da_mudanca)}</p>
 <b>Verifique antes de aceitar</b><ul>${a.verificacao.map(s=>`<li>${esc(s)}</li>`).join('')}</ul>
 ${(a.alertas||[]).map(s=>`<div class="alerta">${esc(s)}</div>`).join('')}</div></div>
 <h3 style="margin-top:12px">Trecho analisado <span class="muted">(linhas destacadas: o comentário e as evidências citadas)</span></h3>
 <pre>${trecho(x)}</pre>
 <div class="decisao">Decisão: ${['aceito','ajustado','rejeitado'].map(d=>`<button data-dec="${d}" data-id="${x.id}" class="${decisoes[x.id]===d?'sel':''}">${rotDec[d]}</button>`).join('')}</div>
 </details>`}
$('#detalhes').innerHTML=C.map(detalhe).join('');
function abrir(id){const el=document.getElementById('it-'+id);if(!el)return;el.open=true;el.scrollIntoView({behavior:'smooth',block:'start'})}
document.addEventListener('click',e=>{const t=e.target.closest('[data-abrir]');if(t){e.preventDefault();abrir(t.dataset.abrir)}
 const b=e.target.closest('[data-dec]');if(b){const id=b.dataset.id;decisoes[id]=decisoes[id]===b.dataset.dec?undefined:b.dataset.dec;salvar();
  b.parentElement.querySelectorAll('button').forEach(x=>x.classList.toggle('sel',x.dataset.dec===decisoes[id]));tabela()}});
$('#exportar').addEventListener('click',()=>{const lin=[['ranking','id','arquivo','linha','tipo','juros','principal','wsjf','decisao','resumo']];
 C.forEach(x=>lin.push([x.ranking,x.id,x.arquivo,x.linha,x.analise.tipo,x.juros,x.analise.principal,x.wsjf,decisoes[x.id]||'pendente',x.analise.resumo]));
 const csv=lin.map(r=>r.map(v=>`"${String(v).replace(/"/g,'""')}"`).join(',')).join('\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+csv],{type:'text/csv'}));a.download='decisoes_revisao.csv';a.click()});

$('#desc tbody').innerHTML=descartados.map(x=>`<tr><td>${x.id}</td><td>${linkLocal(x)}</td><td><code>${esc(x.texto.slice(0,160))}</code></td>
<td>${esc(x.analise.fonte.startsWith('ia')?x.analise.resumo:'Marcador fraco sem confirmação')}${(x.analise.alertas||[]).filter(s=>s.includes('descartou')).map(s=>`<div class="alerta">${esc(s)}</div>`).join('')}</td></tr>`).join('')||'<tr><td colspan="4" class="muted">Nenhum.</td></tr>';

const IA=I.filter(x=>x.analise.fonte.startsWith('ia'));
const DV=IA.filter(x=>x.heuristica.e_divida!==x.analise.e_divida||x.heuristica.tipo!==x.analise.tipo||x.heuristica.principal!==x.analise.principal);
$('#divsub').textContent=IA.length?`Em ${DV.length} de ${IA.length} itens analisados pela IA, a classificação diverge da heurística por regras fixas. As divergências mostram onde a IA agrega interpretação (e onde ela precisa ser conferida).`
 :'Execução sem IA: não há comparação. Rode com GEMINI_API_KEY para ver onde a IA diverge das regras fixas.';
const fmt=a=>`${a.e_divida?'dívida':'<b>não é dívida</b>'} · ${TIPOS[a.tipo]||a.tipo} · ${a.principal}`;
$('#div tbody').innerHTML=DV.map(x=>`<tr><td><a href="#" data-abrir="${x.id}">${x.id}</a></td><td><code>${esc(x.texto.slice(0,120))}</code></td>
<td>${fmt(x.heuristica)}</td><td>${fmt(x.analise)}</td></tr>`).join('')||'<tr><td colspan="4" class="muted">Sem divergências para mostrar.</td></tr>';

$('#metodo').innerHTML=`<ol style="margin:0;padding-left:20px">
<li><b>Identificação:</b> comentários com marcadores de dívida autoadmitida (TODO, FIXME, HACK, XXX, KLUDGE, TBD) e frases como “workaround”, “ugly”, “not implemented”.</li>
<li><b>Juros (0–100), só com dados objetivos:</b> percentil de cada item entre todos os candidatos em quatro sinais, com pesos 30% commits recentes no arquivo (janela de ${M.janela_meses} meses), 20% commits desde que a dívida foi introduzida (git blame), 30% commits de correção de defeito desde então e 20% complexidade ciclomática da função. Commits que tocam mais de 50 arquivos e mensagens cosméticas (javadoc, warnings, merge) são ignorados.</li>
<li><b>Principal:</b> esforço de pagamento P/M/G (1/3/8 pontos) estimado pela IA a partir do trecho de código; na falta dela, por regra de complexidade e tamanho.</li>
<li><b>Prioridade:</b> WSJF = juros ÷ pontos. O plano por sprint aloca itens nessa ordem até a capacidade reservada.</li>
<li><b>Validação da IA:</b> saída em JSON Schema, validada; linhas citadas como evidência precisam existir no trecho; respostas inválidas caem para a heurística e ficam sinalizadas.</li></ol>
<p class="sub" style="margin-bottom:0"><b>Limitações:</b> juros medidos por arquivo, não por linha; histórico anterior a migrações de repositório não é visível; “correção” é inferida pela mensagem do commit; dívidas não comentadas não são encontradas; estimativas de esforço da IA são aproximadas. Duração da análise: ${M.duracao_s}s.</p>`;
</script></body></html>"""


def gerar_html(dados: dict) -> str:
    js = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return (MODELO.replace("__REPO__", dados["meta"]["repositorio"])
            .replace("__DADOS__", js))
