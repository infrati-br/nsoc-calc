const el=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const STATUS={incluso:'Incluso',nao:'Não incluso',addon:'Add-on',sim:'Sim'};
const GRUPO={funcionalidade:'Funcionalidades',suporte:'Suporte',relatorio:'Relatórios'};
let DADOS={noc:[],soc:[]};

async function api(url,opcoes){
  const r=await fetch(url,opcoes);
  let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok)throw new Error((j&&j.erro)||('Erro '+r.status));
  return j;
}

// ---------- comparação (leitura) ----------
function chipStatus(s){
  if(!s)return '';
  return '<span class="chip '+esc(s)+'">'+esc(STATUS[s]||s)+'</span>';
}
function comparacao(op){
  const linhas=DADOS[op];
  const niveis=linhas.filter(l=>l[0]==='nivel').map(l=>l[1]);
  if(!linhas.length)return '<p class="muted">Matriz não carregada.</p>';
  let h='<table><thead><tr><th>Item</th>'+niveis.map((n,i)=>'<th>'+esc(n)+'</th>').join('')+'</tr></thead><tbody>';
  let grupoAtual=null;
  linhas.forEach(l=>{
    if(l[0]==='nivel')return;
    if(l[0]!==grupoAtual){
      grupoAtual=l[0];
      h+='<tr class="grupo"><td colspan="'+(niveis.length+1)+'">'+esc(GRUPO[l[0]]||l[0])+'</td></tr>';
    }
    h+='<tr><td>'+esc(l[1])+'</td>';
    [2,3,4].slice(0,niveis.length).forEach((k,i)=>{
      const txt=l[5+i]||'';
      const mostra=txt&&txt.toLowerCase()!==(STATUS[l[k]]||'').toLowerCase();
      h+='<td>'+chipStatus(l[k])+(mostra?'<span class="texto">'+esc(txt)+'</span>':'')+'</td>';
    });
    h+='</tr>';
  });
  return h+'</tbody></table>';
}

async function carregar(){
  try{
    const tj=await api('/api/tabelas');
    const tab={};tj.forEach(t=>tab[t.chave]=t.dados);
    DADOS={noc:tab.tiers_noc||[],soc:tab.tiers_soc||[]};
    ['noc','soc'].forEach(op=>{el('cmp-'+op).innerHTML=comparacao(op)});
  }catch(e){
    ['noc','soc'].forEach(op=>el('cmp-'+op).innerHTML='<p class="muted">Não foi possível carregar: '+esc(e.message)+'</p>');
  }
}
carregar();
