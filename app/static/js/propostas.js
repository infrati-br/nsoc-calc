const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const brl=v=>v==null||isNaN(v)?'—':'R$ '+Number(v).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2});
const pc=v=>v==null||isNaN(v)?'—':Number(v).toLocaleString('pt-BR',{minimumFractionDigits:1,maximumFractionDigits:1})+'%';
const SERV={both:'NOC e SOC',noc:'NOC',soc:'SOC'};
const dataHora=s=>s?new Date(s.replace(' ','T')+'Z').toLocaleString('pt-BR'):'—';

let PROPOSTAS=[];

function linhas(filtro){
  const f=filtro.trim().toLowerCase();
  return PROPOSTAS.filter(p=>!f||(p.cliente||'').toLowerCase().includes(f)||(SERV[p.servico]||p.servico||'').toLowerCase().includes(f));
}

function render(){
  const alvo=document.getElementById('lista');
  const itens=linhas(document.getElementById('busca').value);
  document.getElementById('contagem').textContent=itens.length+' de '+PROPOSTAS.length+' proposta(s)';
  if(!PROPOSTAS.length){alvo.innerHTML='<p class="vazio">Nenhuma cotação salva ainda. Salve uma na calculadora e ela aparece aqui.</p>';return}
  if(!itens.length){alvo.innerHTML='<p class="vazio">Nenhuma proposta com esse filtro.</p>';return}
  alvo.innerHTML='<table><thead><tr><th>Nº</th><th>Cliente</th><th>Serviço</th><th class="n">Mensalidade</th><th class="n">Total do contrato</th><th class="n">Margem</th><th>Salva em</th><th>Ações</th></tr></thead><tbody>'+
    itens.map(p=>{
      const r=p.res||{};
      const margem=r.margem;
      return '<tr>'+
        '<td>'+esc(p.id)+'</td>'+
        '<td>'+esc(p.cliente)+'</td>'+
        '<td>'+esc(SERV[p.servico]||p.servico)+'</td>'+
        '<td class="n">'+brl(r.mensalidade)+'</td>'+
        '<td class="n">'+brl(r.tcv)+'</td>'+
        '<td class="n'+(margem!=null&&margem<0?' neg':'')+'">'+(margem==null?'—':pc(margem))+'</td>'+
        '<td>'+esc(dataHora(p.criado_em))+'</td>'+
        '<td class="acoes">'+
          '<button type="button" class="link" data-ver="'+esc(p.id)+'">Ver</button>'+
          '<a href="/?proposta='+encodeURIComponent(p.id)+'">Editar</a>'+
          '<button type="button" class="link perigo" data-remover="'+esc(p.id)+'">Remover</button>'+
        '</td></tr>';
    }).join('')+'</tbody></table>';
}

async function carregar(){
  try{
    const r=await fetch('/api/propostas');
    const j=await r.json();
    if(!r.ok)throw new Error(j.erro||'Falha ao carregar');
    PROPOSTAS=j.map(p=>{
      let res={};
      try{res=JSON.parse(p.resultado||'{}')}catch(e){}
      return {...p,res};
    });
    render();
  }catch(err){
    document.getElementById('lista').innerHTML='<p class="vazio">Não foi possível carregar as propostas: '+esc(err.message)+'</p>';
  }
}

const num=(x,c)=>x==null||isNaN(x)?'—':Number(x).toLocaleString('pt-BR',{minimumFractionDigits:c,maximumFractionDigits:c});
const kpi=(rotulo,valor)=>'<div class="kpi"><span>'+rotulo+'</span><b>'+valor+'</b></div>';
const setupTexto=(meses,setup,mensal)=>!setup?'Sem setup neste prazo: '+meses+' meses são isentos.':'Setup = '+(mensal?num(setup/mensal,1):'—')+' mensalidade(s) do serviço, no prazo de '+meses+' meses.';
const modal=document.getElementById('modal');

function abrirModal(id){
  const p=PROPOSTAS.find(x=>String(x.id)===String(id));
  if(!p)return;
  const r=p.res||{}, s=p.servico, temN=s!=='soc', temS=s!=='noc';
  document.getElementById('modalTitulo').textContent='Proposta #'+p.id+' · '+(p.cliente||'');
  const linhas=[
    temN&&['NOC, monitoramento (Zabbix)',r.mensal_noc,r.setup_noc],
    temS&&['SOC, segurança (Wazuh)',r.mensal_soc,r.setup_soc],
    r.horas_mes>0&&['Horas de especialista, por mês',r.horas_mes,null]
  ].filter(Boolean).map(x=>'<tr><td>'+esc(x[0])+'</td><td class="n">'+brl(x[1])+'</td><td class="n">'+(x[2]==null?'—':brl(x[2]))+'</td></tr>').join('');
  document.getElementById('modalCorpo').innerHTML=
    '<p class="lead">'+esc(SERV[s]||s)+' · '+esc(r.meses||'')+' meses · salva em '+esc(dataHora(p.criado_em))+'</p>'+
    '<div class="kpis">'+kpi('Mensalidade, por mês',brl(r.mensalidade))+kpi('Setup, uma vez',brl(r.setup)+'<small class="muted st-119c66d4">'+esc(setupTexto(r.meses,r.setup,(r.mensal_noc||0)+(r.mensal_soc||0)))+'</small>')+kpi('Total do contrato',brl(r.tcv))+kpi('Piso de negociação',brl(r.piso))+'</div>'+
    Composicao.composicaoHTML(r,{interno:true})+
    Composicao.dimensionamentoHTML(r)+
    Composicao.custoHTML(r)+
    Composicao.validacaoHTML(r)+
    '<p class="nota st-d6f2af6e">Esta janela é interna: custo e margem não aparecem na impressão do cliente.</p>';
  document.getElementById('modalAcoes').innerHTML=
    '<a class="btn pri" href="/?proposta='+encodeURIComponent(p.id)+'">Editar na calculadora</a>'+
    '<a class="btn" href="/?imprimir='+encodeURIComponent(p.id)+'&amp;modo=exec" target="_blank" rel="noopener">Imprimir PDF (cliente)</a>'+
    '<a class="btn" href="/?imprimir='+encodeURIComponent(p.id)+'&amp;modo=full" target="_blank" rel="noopener">Imprimir PDF (interno)</a>'+
    '<a class="btn" href="/api/propostas/'+encodeURIComponent(p.id)+'/xlsx?modo=cliente">Excel cliente</a>'+
    '<a class="btn" href="/api/propostas/'+encodeURIComponent(p.id)+'/xlsx?modo=interno">Excel interno</a>'+
    '<button type="button" class="btn perigo" data-remover="'+esc(p.id)+'">Remover</button>';
  modal.hidden=false;
  document.getElementById('fechar').focus();
}
function fecharModal(){modal.hidden=true}

async function removerProposta(id){
  const p=PROPOSTAS.find(x=>String(x.id)===String(id));
  const nome=p?'#'+p.id+' ('+(p.cliente||'')+')':'#'+id;
  if(!confirm('Remover a cotação '+nome+'? Isso não pode ser desfeito.'))return;
  try{
    const r=await fetch('/api/propostas/'+encodeURIComponent(id),{method:'DELETE',headers:{'X-Requested-With':'calc'}});
    const j=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(j.erro||'Falha ao remover');
    PROPOSTAS=PROPOSTAS.filter(x=>String(x.id)!==String(id));
    fecharModal();
    render();
  }catch(err){
    alert('Não foi possível remover: '+err.message);
  }
}

document.getElementById('lista').addEventListener('click',e=>{
  const v=e.target.closest('[data-ver]'); if(v){abrirModal(v.dataset.ver);return}
  const rm=e.target.closest('[data-remover]'); if(rm)removerProposta(rm.dataset.remover);
});
document.getElementById('modalAcoes').addEventListener('click',e=>{
  const rm=e.target.closest('[data-remover]'); if(rm)removerProposta(rm.dataset.remover);
});
document.getElementById('fechar').addEventListener('click',fecharModal);
modal.addEventListener('click',e=>{if(e.target===modal)fecharModal()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.hidden)fecharModal()});
document.getElementById('busca').addEventListener('input',render);
carregar();
