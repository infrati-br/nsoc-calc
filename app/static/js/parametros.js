const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const el=id=>document.getElementById(id);
const GRUPOS={preco:'Preço por ativo e por tier (planilha)',volume:'Desconto por volume',prazo:'Prazo e setup',comercial:'Combo, alçada e horas',noc:'NOC (Zabbix)',soc:'SOC (Wazuh)',time:'Time',margem:'Impostos, margem e custo interno',infra:'Infraestrutura OCI',formula:'Fórmulas e premissas técnicas',pentest:'Pentest (teste de intrusão)'};
const AJUDA={
  tiers_noc:'Linhas de nível (tiers) no topo, depois os itens. Status: incluso, não incluso, add-on ou sim. O texto abaixo de cada tier aparece na proposta. Um tier novo também precisa de horas de implantação (setup_tier_t1..3).',
  tiers_soc:'Linhas de nível (tiers) no topo, depois os itens. Status: incluso, não incluso, add-on ou sim. O texto abaixo de cada tier aparece na proposta. Um tier novo também precisa de horas de implantação (setup_tier_t1..3).',
  inventario:'Colunas: [nome, descrição, quantidade, complexidade, classe no preço]. Complexidade: 0 = Simples, 1 = Médio, 2 = Complexo, 3 = IoT: ping e porta. Classe no preço: 0 = servidor ou VM, 1 = equipamento de rede, 2 = não conta.',
  wazuh_endpoints:'Colunas: [tipo, agentes, eventos indexados por segundo, GB por 90 dias].',
  zabbix_hw:'Colunas: [limite de métricas, nome, vCPU, RAM em GB]. Limites em ordem crescente. A primeira faixa que cabe no volume é usada.',
  zabbix_cloud:'Colunas: [limite de NVPS, nome, preço mensal em US$]. Limites em ordem crescente. Usado como referência de mercado.'
};
let PARAMS=[], ORIG={}, TABELAS=[];

function msg(id,texto,tipo){const e=el(id);e.textContent=texto;e.className='msg '+(tipo||'')}
function fmt(v){return Number(v).toLocaleString('pt-BR',{maximumFractionDigits:10})}

async function api(url,opcoes){
  const r=await fetch(url,opcoes);
  let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok)throw new Error((j&&j.erro)||('Erro '+r.status));
  return j;
}

function renderParams(){
  const grupos={};
  PARAMS.forEach(p=>{(grupos[p.grupo]=grupos[p.grupo]||[]).push(p)});
  el('indice').innerHTML=Object.keys(grupos).map(g=>
    '<li><a href="#g-'+esc(g)+'"><span>'+esc(GRUPOS[g]||g)+'</span><span class="cont" data-cont="'+esc(g)+'"></span></a></li>').join('');
  el('params').className='';
  el('params').innerHTML=Object.keys(grupos).map(g=>
    '<div class="st-c24b5a41" id="g-'+esc(g)+'"><h3 class="st-90475433">'+esc(GRUPOS[g]||g)+'</h3>'+
    '<table><thead><tr><th>Parâmetro</th><th class="n">Valor</th><th class="coluna-unidade">Unidade</th><th class="coluna-fonte">Fonte</th></tr></thead><tbody>'+
    grupos[g].map(p=>'<tr data-linha="'+esc(p.chave)+'"><td><div class="rotulo">'+esc(p.rotulo)+'</div><div class="chave">'+esc(p.chave)+'</div></td>'+
      '<td class="n"><input type="number" step="any" aria-label="'+esc(p.rotulo)+'" data-chave="'+esc(p.chave)+'" value="'+esc(p.valor)+'"><span class="era" data-era="'+esc(p.chave)+'"></span>'+(p.unidade.indexOf('R$')===0?'<span class="previa" data-previa="'+esc(p.chave)+'"></span>':'')+'</td>'+
      '<td class="unidade coluna-unidade">'+esc(p.unidade)+'</td><td class="fonte coluna-fonte">'+esc(p.fonte)+'</td>'+
      '</tr>').join('')+
    '</tbody></table></div>').join('');
  el('params').querySelectorAll('input').forEach(i=>i.addEventListener('input',()=>{atualizarPrevias();atualizarPendentes()}));
  atualizarPrevias();
  atualizarPendentes();
}

// Mostra o valor em R$ no padrão brasileiro (R$ 1.234,56), ao lado do campo.
function previaBrl(v,unidade){
  const n=Number(v);
  if(v===''||!isFinite(n))return '';
  return 'R$ '+n.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:4})+unidade.slice(2);
}
function atualizarPrevias(){
  PARAMS.forEach(p=>{
    if(p.unidade.indexOf('R$')!==0)return;
    const i=el('params').querySelector('input[data-chave="'+p.chave+'"]');
    const s=el('params').querySelector('[data-previa="'+p.chave+'"]');
    if(i&&s)s.textContent=previaBrl(i.value,p.unidade);
  });
}

function pendentes(){
  return [...el('params').querySelectorAll('input[data-chave]')]
    .filter(i=>Number(i.value)!==Number(ORIG[i.dataset.chave]) && i.value!=='')
    .map(i=>({chave:i.dataset.chave,antes:ORIG[i.dataset.chave],depois:Number(i.value),input:i}));
}

function atualizarPendentes(){
  const lista=pendentes();
  const marcados=new Set(lista.map(p=>p.chave));
  el('params').querySelectorAll('input[data-chave]').forEach(i=>{
    const linha=i.closest('tr'), era=el('params').querySelector('[data-era="'+i.dataset.chave+'"]');
    const mudou=marcados.has(i.dataset.chave);
    i.classList.toggle('mudou',mudou);
    linha.classList.toggle('mudou',mudou);
    era.textContent=mudou?'era '+fmt(ORIG[i.dataset.chave]):'';
  });
  document.querySelectorAll('[data-cont]').forEach(c=>{
    const g=c.dataset.cont;
    const n=lista.filter(p=>PARAMS.find(q=>q.chave===p.chave).grupo===g).length;
    c.textContent=n?String(n):'';
  });
  const n=lista.length;
  el('salvarParams').disabled=n===0;
  el('salvarParams').textContent=n?'Salvar '+n+(n>1?' alterações':' alteração'):'Salvar alterações';
  el('barraPendente').hidden=n===0;
  el('contagemPendente').textContent=n+' valor'+(n>1?'es':'')+' alterado'+(n>1?'s':'')+' — ainda não gravado'+(n>1?'s':'');
  el('listaPendente').innerHTML=lista.map(p=>{
    const meta=PARAMS.find(q=>q.chave===p.chave);
    return '<li><span>'+esc(meta.rotulo)+'</span><span>'+fmt(p.antes)+' → '+fmt(p.depois)+' '+esc(meta.unidade)+'</span></li>';
  }).join('');
}

function descartar(){
  el('params').querySelectorAll('input[data-chave]').forEach(i=>{i.value=ORIG[i.dataset.chave]});
  atualizarPrevias();
  atualizarPendentes();
  msg('msgParams','Alterações descartadas.','');
}

async function salvarParams(){
  const mudancas=pendentes().map(p=>({chave:p.chave,valor:p.depois}));
  if(!mudancas.length)return;
  try{
    const j=await api('/api/parametros',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify(mudancas)});
    msg('msgParams',j.alterados+' parâmetro(s) gravado(s) e registrado(s) no histórico.','ok');
    await carregar();
  }catch(e){msg('msgParams',e.message,'erro')}
}

const MATRIZ_CHAVES=['tiers_noc','tiers_soc'];
const TIPOS_MATRIZ={nivel:'Nível (nome do tier)',funcionalidade:'Funcionalidade',suporte:'Suporte',relatorio:'Relatório'};
const STATUS_MATRIZ={incluso:'Incluso',nao:'Não incluso',addon:'Add-on',sim:'Sim'};
function opcoes(mapa,atual){return Object.entries(mapa).map(([v,r])=>'<option value="'+v+'"'+(v===atual?' selected':'')+'>'+esc(r)+'</option>').join('')}
function linhaMatriz(l){
  const nivel=l[0]==='nivel';
  const st=i=>'<td><select data-campo="s'+i+'"'+(nivel?' disabled':'')+'>'+(l[i+1]?opcoes(STATUS_MATRIZ,l[i+1]):opcoes(STATUS_MATRIZ,''))+'</select></td>';
  const tx=i=>'<td><input data-campo="t'+i+'" value="'+esc(l[5+i]||'')+'"'+(nivel?' disabled':'')+'></td>';
  return '<tr data-linha'+(nivel?' class="nivel"':'')+'>'+
    '<td><select data-campo="tipo">'+opcoes(TIPOS_MATRIZ,l[0])+'</select></td>'+
    '<td><input data-campo="nome" value="'+esc(l[1]||'')+'"></td>'+
    (nivel?'<td></td><td></td><td></td><td></td><td></td><td></td>':st(1)+st(2)+st(3)+tx(0)+tx(1)+tx(2))+
    '<td class="acoes"><button type="button" data-acao="subir" title="Subir">↑</button><button type="button" data-acao="descer" title="Descer">↓</button><button type="button" data-acao="remover" title="Remover">Remover</button></td></tr>';
}
function blocoMatriz(t){
  const cab='<tr><th>Tipo</th><th>Nome</th><th>Status T1</th><th>Status T2</th><th>Status T3</th><th>Texto T1</th><th>Texto T2</th><th>Texto T3</th><th></th></tr>';
  return '<table class="matriz" data-matriz="'+esc(t.chave)+'"><thead>'+cab+'</thead><tbody>'+t.dados.map(linhaMatriz).join('')+'</tbody></table>'+
    '<div class="matriz-barra"><select data-novo-tipo><option value="funcionalidade">Funcionalidade</option><option value="suporte">Suporte</option><option value="relatorio">Relatório</option><option value="nivel">Nível (tier)</option></select>'+
    '<button class="botao" type="button" data-acao="adicionar" data-chave="'+esc(t.chave)+'">Adicionar linha</button></div>';
}
function lerMatriz(chave){
  const tab=el('tabelas').querySelector('table[data-matriz="'+chave+'"]');
  return [...tab.querySelectorAll('tbody tr[data-linha]')].map(tr=>{
    const v=c=>tr.querySelector('[data-campo="'+c+'"]').value;
    const tipo=v('tipo');
    if(tipo==='nivel')return ['nivel',v('nome').trim(),'','','','','',''];
    return [tipo,v('nome').trim(),v('s1'),v('s2'),v('s3'),v('t0').trim(),v('t1').trim(),v('t2').trim()];
  });
}
el('tabelas').addEventListener('click',e=>{
  const b=e.target.closest('button[data-acao]');if(!b)return;
  const tr=b.closest('tr[data-linha]');
  if(b.dataset.acao==='remover'&&tr){tr.remove();return}
  if(b.dataset.acao==='subir'&&tr&&tr.previousElementSibling){tr.parentNode.insertBefore(tr,tr.previousElementSibling);return}
  if(b.dataset.acao==='descer'&&tr&&tr.nextElementSibling){tr.parentNode.insertBefore(tr.nextElementSibling,tr);return}
  if(b.dataset.acao==='adicionar'){
    const chave=b.dataset.chave, tipo=b.parentElement.querySelector('[data-novo-tipo]').value;
    const tab=el('tabelas').querySelector('table[data-matriz="'+chave+'"]');
    const linha=tipo==='nivel'?['nivel','Novo tier','','','','','',''] :[tipo,'Nova linha',tipo==='funcionalidade'?'incluso':'sim','nao','nao','','',''];
    tab.querySelector('tbody').insertAdjacentHTML('beforeend',linhaMatriz(linha));
  }
});

function renderTabelas(){
  el('tabelas').className='';
  el('tabelas').innerHTML='<p class="ajuda">Os tiers de implementação (NOC e SOC) são editados aqui. A página <a href="/tiers">Tiers e escopo</a> mostra a comparação, sem edição.</p>'+TABELAS.map(t=>
    '<div class="bloco" data-tab="'+esc(t.chave)+'">'+
    '<div class="cab"><h3>'+esc(t.rotulo)+'</h3></div>'+
    '<div class="meta">'+esc(t.chave)+'. Fonte: '+esc(t.fonte)+'</div>'+
    '<p class="ajuda">'+esc(AJUDA[t.chave]||'')+'</p>'+
    (MATRIZ_CHAVES.includes(t.chave)?blocoMatriz(t):'<textarea spellcheck="false" aria-label="JSON da tabela '+esc(t.rotulo)+'">'+esc(JSON.stringify(t.dados,null,1))+'</textarea>')+
    '<div class="linha-acao"><div class="msg" data-msg="'+esc(t.chave)+'"></div>'+
    '<button class="botao" data-salvar="'+esc(t.chave)+'" type="button">Salvar tabela</button></div></div>').join('');
  el('tabelas').querySelectorAll('button[data-salvar]').forEach(b=>b.addEventListener('click',()=>salvarTabela(b.dataset.salvar)));
}

async function salvarTabela(chave){
  const bloco=el('tabelas').querySelector('[data-tab="'+chave+'"]');
  const saida=bloco.querySelector('[data-msg]');
  let dados;
  if(MATRIZ_CHAVES.includes(chave)){
    dados=lerMatriz(chave);
    if(dados.some(l=>!l[1])){saida.textContent='Preencha o nome de todas as linhas.';saida.className='msg erro';return}
  }else{
    const area=bloco.querySelector('textarea');
    try{dados=JSON.parse(area.value)}catch(e){saida.textContent='JSON inválido: '+e.message;saida.className='msg erro';return}
  }
  try{
    const j=await api('/api/tabelas/'+encodeURIComponent(chave),{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify({dados})});
    await carregar();
    const novo=el('tabelas').querySelector('[data-tab="'+chave+'"] [data-msg]');
    novo.textContent=j.alterada?'Tabela gravada e registrada no histórico.':'Nenhuma alteração.';
    novo.className='msg ok';
  }catch(e){saida.textContent=e.message;saida.className='msg erro'}
}

async function carregarAuditoria(){
  try{
    const linhas=await api('/api/auditoria');
    el('auditoria').className='';
    el('auditoria').innerHTML=linhas.length?'<table class="historico"><thead><tr><th>Quando (UTC)</th><th>Quem</th><th>Parâmetro</th><th class="n">Antes</th><th class="n">Depois</th></tr></thead><tbody>'+
      linhas.map(l=>'<tr><td>'+esc(l.em)+'</td><td>'+esc(l.usuario)+'</td><td><div class="rotulo">'+esc(l.rotulo||l.chave)+'</div><div class="chave">'+esc(l.chave)+'</div></td>'+
      '<td class="n valor">'+esc(l.valor_anterior)+'</td><td class="n valor">'+esc(l.valor_novo)+'</td></tr>').join('')+'</tbody></table>':'<p class="vazio">Nenhuma alteração registrada.</p>';
  }catch(e){el('auditoria').textContent=e.message}
}

async function carregar(){
  try{
    PARAMS=await api('/api/parametros');
    ORIG={};PARAMS.forEach(p=>ORIG[p.chave]=p.valor);
    renderParams();
    TABELAS=await api('/api/tabelas');
    renderTabelas();
    carregarAuditoria();
  }catch(e){msg('msgParams','Não foi possível carregar: '+e.message,'erro')}
}

el('salvarParams').addEventListener('click',salvarParams);
el('descartarParams').addEventListener('click',descartar);
carregar();
