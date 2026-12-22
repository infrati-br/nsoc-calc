const el=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const BRL=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});
const brl=v=>(v==null||!isFinite(v))?'—':BRL.format(v);
const num=(v,c)=>(v==null||!isFinite(v))?'—':Number(v).toLocaleString('pt-BR',{minimumFractionDigits:c||0,maximumFractionDigits:c===undefined?2:c});
const curto=v=>{const a=Math.abs(v||0);return (v<0?'-':'')+(a>=1000?'R$ '+num(a/1000,0)+' mil':'R$ '+num(a,0))};
const pc=v=>(v==null||!isFinite(v))?'—':num(v,1)+'%';
// Largura e cor das barras vem dos dados: entram depois do HTML, porque o CSP nao aceita style="" no HTML.
function aplicarBarras(raiz){
  raiz.querySelectorAll('[data-largura]').forEach(b=>{b.style.width=b.dataset.largura+'%';b.style.background=b.dataset.cor});
}
const SERV={both:'NOC e SOC',noc:'Somente NOC',soc:'Somente SOC'};
const dataDe=s=>new Date(String(s).replace(' ','T')+'Z');
const dataCurta=s=>dataDe(s).toLocaleDateString('pt-BR');

let PROPOSTAS=[], MARGEM_MIN=null;

async function api(url){
  const r=await fetch(url);
  let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok)throw new Error((j&&j.erro)||('Erro '+r.status));
  return j;
}

// Um orçamento salvo vira um registro plano, com os campos que os gráficos usam.
function registro(p){
  const r=JSON.parse(p.resultado||'{}');
  const e=r.escopo||{};
  return {
    id:p.id, cliente:p.cliente||'(sem nome)', servico:p.servico, data:p.criado_em,
    tcv:r.tcv, mensalidade:r.mensalidade, setup:r.setup, margem:r.margem, meses:r.meses,
    mensal_noc:r.mensal_noc, mensal_soc:r.mensal_soc, setup_noc:r.setup_noc, setup_soc:r.setup_soc,
    infra_noc:r.infra_noc, infra_soc:r.infra_soc, time_noc:r.time_noc, time_soc:r.time_soc,
    desc_noc:r.desc_noc_brl, desc_soc:r.desc_soc_brl, nvps:r.nvps, eps:r.eps, metricas:r.metricas,
    dispositivos:r.dispositivos,
    tier_noc:e.noc&&e.noc.tier||'', tier_soc:e.soc&&e.soc.tier||'',
    horas_noc:e.horas?e.horas.noc:null, horas_soc:e.horas?e.horas.soc:null,
    custo_nvps:r.custo_por_nvps, custo_eps:r.custo_por_eps, faixa:r.faixa_zabbix
  };
}

// ---------- desenho em SVG (sem bibliotecas externas) ----------
function svgBarras(itens,opts){
  // itens: [{rotulo, valor, cor, id, titulo}]. Aceita valores negativos.
  const W=520,H=opts.altura||240,P={l:84,r:12,t:14,b:58};
  const vals=itens.map(i=>i.valor||0).concat(opts.linha!=null?[opts.linha]:[]);
  const top=Math.max(0,...vals)*1.08, base=Math.min(0,...vals)*1.08;
  const span=(top-base)||1;
  const Y=v=>P.t+(H-P.t-P.b)*(top-v)/span;
  const n=Math.max(1,itens.length), larg=(W-P.l-P.r)/n;
  let s='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(opts.aria)+'">';
  for(let k=0;k<=4;k++){
    const v=base+span*k/4, y=Y(v);
    s+='<line x1="'+P.l+'" x2="'+(W-P.r)+'" y1="'+y+'" y2="'+y+'" stroke="var(--grid)"/>';
    s+='<text x="'+(P.l-6)+'" y="'+(y+4)+'" text-anchor="end">'+esc(opts.eixo(v))+'</text>';
  }
  const zero=Y(0);
  itens.forEach((it,i)=>{
    const v=it.valor||0, x=P.l+i*larg+larg*0.18, w=larg*0.64;
    const y=Math.min(Y(v),zero), h=Math.abs(Y(v)-zero);
    s+='<g'+(it.id!=null?' class="clicavel" data-id="'+it.id+'"':'')+'>';
    s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+Math.max(1,h)+'" rx="3" fill="'+(it.cor||'var(--noc)')+'"><title>'+esc(it.titulo||'')+'</title></rect>';
    s+='<text x="'+(x+w/2)+'" y="'+(H-P.b+14)+'" text-anchor="middle">'+esc(it.rotulo)+'</text>';
    s+='</g>';
  });
  if(opts.linha!=null){
    const y=Y(opts.linha);
    s+='<line x1="'+P.l+'" x2="'+(W-P.r)+'" y1="'+y+'" y2="'+y+'" stroke="var(--danger)" stroke-dasharray="5 4"/>';
    s+='<text class="st-5b701387" x="'+(W-P.r)+'" y="'+(y-5)+'" text-anchor="end">mínimo '+esc(opts.eixo(opts.linha))+'</text>';
  }
  return s+'</svg>';
}
function svgPontos(pontos,opts){
  // pontos: [{x, y, cor, titulo, id}]
  const W=520,H=opts.altura||240,P={l:84,r:12,t:14,b:34};
  const xs=pontos.map(p=>p.x), ys=pontos.map(p=>p.y);
  const x1=0, x2=Math.max(1,...xs)*1.08, y2=Math.max(1,...ys)*1.08;
  const X=v=>P.l+(W-P.l-P.r)*(v-x1)/(x2-x1), Y=v=>H-P.b-(H-P.t-P.b)*v/y2;
  let s='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(opts.aria)+'">';
  for(let k=0;k<=4;k++){
    const yv=y2*k/4, y=Y(yv);
    s+='<line x1="'+P.l+'" x2="'+(W-P.r)+'" y1="'+y+'" y2="'+y+'" stroke="var(--grid)"/>';
    s+='<text x="'+(P.l-6)+'" y="'+(y+4)+'" text-anchor="end">'+esc(opts.eixoY(yv))+'</text>';
    const xv=x2*k/4, x=X(xv);
    s+='<text x="'+x+'" y="'+(H-P.b+16)+'" text-anchor="middle">'+esc(opts.eixoX(xv))+'</text>';
  }
  pontos.forEach(p=>{
    s+='<circle cx="'+X(p.x)+'" cy="'+Y(p.y)+'" r="5.5" fill="'+p.cor+'" fill-opacity=".78" stroke="#fff" stroke-width="1.5"'+(p.id!=null?' class="clicavel" data-id="'+p.id+'"':'')+'><title>'+esc(p.titulo)+'</title></circle>';
  });
  return s+'</svg>';
}
function barrasHorizontais(linhas){
  // linhas: [{rotulo, valores:[{v,cor}]}] mostra contagem por rótulo
  const max=Math.max(1,...linhas.map(l=>l.valor));
  return linhas.map(l=>
    '<div class="st-06d95e21">'+
    '<span>'+esc(l.rotulo)+'</span>'+
    '<div class="st-9cd479cd"><div class="barra-fill" data-largura="'+(100*l.valor/max)+'" data-cor="'+l.cor+'"></div></div>'+
    '<b class="st-0c3b65cf">'+l.valor+'</b></div>').join('');
}

// ---------- seções ----------
function kpi(rotulo,valor){return '<div class="kpi"><span>'+esc(rotulo)+'</span><b>'+valor+'</b></div>'}

function renderHistorico(regs){
  const n=regs.length;
  el('resumoBase').textContent=n?(n+' orçamento(s) salvo(s), os 50 mais recentes.'):'Nenhum orçamento salvo ainda.';
  if(!n){
    ['kpis','gTcv','gMargem','gVolume','gTiers'].forEach(id=>el(id).innerHTML='<p class="vazio">Sem dados.</p>');
    return;
  }
  const soma=(a,f)=>a.reduce((s,r)=>s+(f(r)||0),0);
  const media=(a,f)=>{const v=a.map(f).filter(x=>x!=null&&isFinite(x));return v.length?v.reduce((s,x)=>s+x,0)/v.length:null};
  const clientes=new Set(regs.map(r=>r.cliente)).size;
  el('kpis').innerHTML=
    kpi('Valor total dos contratos',brl(soma(regs,r=>r.tcv)))+
    kpi('Mensalidade média',brl(media(regs,r=>r.mensalidade)))+
    kpi('Setup médio',brl(media(regs,r=>r.setup)))+
    kpi('Margem média',pc(media(regs,r=>r.margem)))+
    kpi('Clientes diferentes',num(clientes,0));

  const ordenados=[...regs].sort((a,b)=>dataDe(a.data)-dataDe(b.data));
  el('gTcv').innerHTML=svgBarras(ordenados.map(r=>({
      rotulo:r.cliente.slice(0,10), valor:r.tcv||0, id:r.id, cor:'var(--noc)',
      titulo:r.cliente+' · '+dataCurta(r.data)+' · '+brl(r.tcv)})),
    {aria:'Valor total do contrato por orçamento',eixo:curto});

  const minimo=MARGEM_MIN;
  el('gMargem').innerHTML=svgBarras(ordenados.map(r=>({
      rotulo:r.cliente.slice(0,10), valor:r.margem||0, id:r.id,
      cor:(minimo!=null&&(r.margem||0)<minimo)?'var(--danger)':'var(--ok)',
      titulo:r.cliente+' · margem '+pc(r.margem)})),
    {aria:'Margem por orçamento',eixo:v=>pc(v),linha:minimo});

  const pts=[];
  regs.forEach(r=>{
    if(r.nvps!=null&&r.mensal_noc!=null)pts.push({x:r.nvps,y:r.mensal_noc,cor:'var(--noc)',id:r.id,titulo:r.cliente+' · NOC · '+num(r.nvps,0)+' NVPS · '+brl(r.mensal_noc)});
    if(r.eps!=null&&r.mensal_soc!=null)pts.push({x:r.eps,y:r.mensal_soc,cor:'var(--soc)',id:r.id,titulo:r.cliente+' · SOC · '+num(r.eps,0)+' EPS · '+brl(r.mensal_soc)});
  });
  el('gVolume').innerHTML=pts.length?svgPontos(pts,{aria:'Mensalidade contra volume',eixoX:v=>num(v,0),eixoY:curto}):'<p class="vazio">Sem orçamentos com volume.</p>';

  const contar=(lista,chave)=>{const m={};lista.forEach(r=>{const t=r[chave]||'(sem tier)';m[t]=(m[t]||0)+1});return m};
  const tn=contar(regs.filter(r=>r.servico!=='soc'),'tier_noc'), ts=contar(regs.filter(r=>r.servico!=='noc'),'tier_soc');
  const linhasT=[
    ...Object.entries(tn).map(([k,v])=>({rotulo:'NOC · '+k,valor:v,cor:'var(--noc)'})),
    ...Object.entries(ts).map(([k,v])=>({rotulo:'SOC · '+k,valor:v,cor:'var(--soc)'}))
  ];
  el('gTiers').innerHTML=linhasT.length?barrasHorizontais(linhasT):'<p class="vazio">Sem tiers registrados.</p>';
  aplicarBarras(el('gTiers'));
}

function renderDetalhe(r){
  if(!r){el('detalhe').innerHTML='<p class="vazio">Escolha um orçamento.</p>';return}
  const temN=r.servico!=='soc', temS=r.servico!=='noc';
  const comp=[];
  if(temN)comp.push({rotulo:'NOC',infra:r.infra_noc,time:r.time_noc,preco:r.mensal_noc,setup:r.setup_noc,desc:r.desc_noc});
  if(temS)comp.push({rotulo:'SOC',infra:r.infra_soc,time:r.time_soc,preco:r.mensal_soc,setup:r.setup_soc,desc:r.desc_soc});
  const linhas=[
    ['Mensalidade',brl(r.mensalidade)],['Setup, pago uma vez',brl(r.setup)],
    ['Valor total do contrato',brl(r.tcv)],['Prazo',num(r.meses,0)+' meses'],['Margem',pc(r.margem)],
    ['Serviço',SERV[r.servico]||r.servico]
  ];
  const volumes=[
    temN?['Volume do NOC',num(r.nvps,0)+' NVPS · '+num(r.metricas,0)+' métricas · '+num(r.dispositivos,0)+' dispositivos']:null,
    temS?['Volume do SOC',num(r.eps,1)+' EPS']:null,
    temN?['Custo por NVPS',brl(r.custo_nvps)]:null,
    temS?['Custo por EPS',brl(r.custo_eps)]:null,
    temN?['Horas de implantação do NOC',num(r.horas_noc,0)+' h · '+r.tier_noc]:null,
    temS?['Horas de implantação do SOC',num(r.horas_soc,0)+' h · '+r.tier_soc]:null
  ].filter(Boolean);

  const maior=Math.max(1,...comp.flatMap(c=>[c.infra,c.time,c.preco,c.setup].map(v=>v||0)));
  const barra=(c,valor,cor,rotulo)=>'<div class="st-e7c46bd2"><span>'+rotulo+'</span><div class="st-9cd479cd"><div class="barra-fill" data-largura="'+(100*(valor||0)/maior)+'" data-cor="'+cor+'"></div></div><b class="st-0c3b65cf">'+brl(valor)+'</b></div>';
  const grafico=comp.map(c=>'<h3 class="'+(c.rotulo==='NOC'?'titulo-noc':'titulo-soc')+'">'+c.rotulo+'</h3>'+
    barra(c,c.infra,'#8aa9c9','Custo da infra')+
    barra(c,c.time,'#9fb0c3','Custo do time')+
    barra(c,c.preco,c.rotulo==='NOC'?'var(--noc)':'var(--soc)','Mensalidade')+
    barra(c,c.setup,'#c5a6e3','Setup')).join('');

  el('detalhe').innerHTML=
    '<div class="kpis">'+linhas.map(([a,b])=>kpi(a,esc(b))).join('')+'</div>'+
    '<div class="grade">'+
      '<div class="painel"><h3>Composição do preço</h3><p class="nota">Custos antes de markup, impostos e desconto, comparados com a mensalidade e o setup.</p>'+grafico+'</div>'+
      '<div class="painel"><h3>Volume e custo unitário</h3><table><tbody>'+volumes.map(([a,b])=>'<tr><th class="st-aa550ac6">'+esc(a)+'</th><td>'+esc(b)+'</td></tr>').join('')+'</tbody></table>'+
      '<p class="nota st-d2c171b1">Desconto aplicado: '+
      [temN?'NOC '+brl(r.desc_noc):null,temS?'SOC '+brl(r.desc_soc):null].filter(Boolean).join(' · ')+'</p></div>'+
    '</div>';
  aplicarBarras(el('detalhe'));
}

async function carregar(){
  try{
    const [lista,par]=await Promise.all([api('/api/propostas'),api('/api/parametros').catch(()=>[])]);
    const mm=par.find(p=>p.chave==='margemin');
    MARGEM_MIN=mm?mm.valor:null;
    PROPOSTAS=lista.map(registro);
    renderHistorico(PROPOSTAS);
    el('escolha').innerHTML=PROPOSTAS.map(r=>'<option value="'+r.id+'">#'+r.id+' · '+esc(r.cliente)+' · '+dataCurta(r.data)+'</option>').join('');
    renderDetalhe(PROPOSTAS[0]);
  }catch(e){
    el('resumoBase').textContent='Não foi possível carregar: '+e.message;
  }
}
el('escolha').addEventListener('change',()=>renderDetalhe(PROPOSTAS.find(r=>String(r.id)===el('escolha').value)));
document.addEventListener('click',e=>{
  const g=e.target.closest('[data-id]');
  if(!g)return;
  const id=g.getAttribute('data-id');
  el('escolha').value=id;
  renderDetalhe(PROPOSTAS.find(r=>String(r.id)===id));
  el('detalhe').scrollIntoView({behavior:'smooth',block:'start'});
});
carregar();
