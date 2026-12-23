let T=[], W=[], ZT=[], CT=[];
let MATRIZ={noc:[],soc:[]}, ADDS={noc:[],soc:[]};
let PAR={}, LAST={}, PASSO=1, svc='both';
const OPC_COMPL=['Simples','Médio','Complexo','IoT: ping e porta'];
const OPC_CLASSE=['Servidor ou VM','Equipamento de rede','Não conta no preço'];
const el=id=>document.getElementById(id);
const pv=k=>PAR[k]!==undefined?Number(PAR[k].valor):0;
const inp=id=>{const e=el(id);const v=e?parseFloat(e.value):NaN;return isNaN(v)||v<0?0:v};
const sel=(id,def=0)=>{const e=el(id);const v=e?parseInt(e.value,10):NaN;return isNaN(v)?def:v};
const fm=(v,a,b)=>(isFinite(v)?v:0).toLocaleString('pt-BR',{minimumFractionDigits:a,maximumFractionDigits:b===undefined?a:b});
const brl=v=>'R$ '+fm(v,2);
const brl4=v=>'R$ '+fm(v,4);
const int=v=>fm(Math.round(v),0);
const d1=v=>fm(v,1), d2=v=>fm(v,2);
const pc=v=>fm(v,1)+'%';
const gbf=v=>fm(v,v<10?2:0)+' GB';
const set=(id,t)=>{const e=el(id);if(e)e.textContent=t};
const html=(id,t)=>{const e=el(id);if(e)e.innerHTML=t};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const toast=m=>{const t=el('toast');t.textContent=m;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2600)};
const line=(l,v)=>'<div class="row"><span>'+l+'</span><b>'+v+'</b></div>';
const usaN=()=>el('usaN').checked, usaS=()=>el('usaS').checked;
const SERV={both:'NOC e SOC',noc:'Somente NOC',soc:'Somente SOC'};

function montarTabelas(){
  html('invCorpo', T.map((t,i)=>
    '<tr><td><div>'+esc(t[0])+'</div>'+(t[1]?'<small>'+esc(t[1])+'</small>':'')+'</td>'+
    '<td><input type="number" min="0" step="1" id="q'+i+'" value="'+esc(t[2])+'" aria-label="Quantidade de '+esc(t[0])+'"></td>'+
    '<td class="esq"><select id="l'+i+'" aria-label="Complexidade de '+esc(t[0])+'">'+
      OPC_COMPL.map((o,k)=>'<option value="'+k+'"'+(k===t[3]?' selected':'')+'>'+o+'</option>').join('')+'</select></td>'+
    '<td class="esq"><select id="c'+i+'" aria-label="Conta no preço: '+esc(t[0])+'">'+
      OPC_CLASSE.map((o,k)=>'<option value="'+k+'"'+(k===(t[4]===undefined?2:t[4])?' selected':'')+'>'+o+'</option>').join('')+'</select></td></tr>').join(''));
  html('wzCols', W.map((w,i)=>
    '<div><label for="wa'+i+'">'+esc(w[0])+'</label><div class="fx"><input type="number" min="0" step="1" id="wa'+i+'" value="'+esc(w[1])+'"><u>quantidade</u></div></div>').join(''));
}

const idxWifi=()=>T.findIndex(t=>t[0]==='Wi-Fi (access points)');
el('apsCtrl').addEventListener('change',()=>{const i=idxWifi();if(i>=0)el('c'+i).value=el('apsCtrl').checked?'2':'1';calc()});
el('invCorpo').addEventListener('change',e=>{if(e.target.id==='c'+idxWifi())el('apsCtrl').checked=e.target.value==='2'});

function preencherTiers(){
  ['noc','soc'].forEach(op=>{
    const s=el(op==='noc'?'tn':'ts'), atual=s.value||'1';
    s.innerHTML=MATRIZ[op].filter(r=>r[0]==='nivel').map((r,i)=>'<option value="'+i+'">'+esc(r[1])+'</option>').join('');
    s.value=atual;
  });
}
function renderAddons(op){
  const box=el(op==='noc'?'addN':'addS');
  if(!box||!MATRIZ[op].length){return}
  const t=sel(op==='noc'?'tn':'ts');
  const itens=MATRIZ[op].filter(r=>r[0]==='funcionalidade'&&r[2+t]==='addon');
  box.innerHTML=itens.length?itens.map(r=>'<label class="check st-e7309fb4"><input type="checkbox" data-addon="'+op+'" value="'+esc(r[1])+'"'+(ADDS[op].includes(r[1])?' checked':'')+'><span>'+esc(r[1])+'</span></label>').join(''):'<p class="muted">Este tier não tem add-on.</p>';
}
document.addEventListener('change',e=>{
  if(e.target.dataset&&e.target.dataset.addon){
    const op=e.target.dataset.addon, v=e.target.value;
    ADDS[op]=ADDS[op].filter(n=>n!==v);
    if(e.target.checked)ADDS[op].push(v);
  }
  if(e.target.id==='tn'){renderAddons('noc')}
  if(e.target.id==='ts'){renderAddons('soc')}
});
function resumoTier(op,t){
  const L=MATRIZ[op].filter(r=>r[0]==='funcionalidade');
  const inc=L.filter(r=>r[2+t]==='incluso').length, ad=L.filter(r=>r[2+t]==='addon').length;
  return 'Inclui '+inc+' funcionalidades. '+ad+' são add-on, cobrados à parte.';
}

// ---------- Preço: mesma logica da planilha Preco_base_NOC_SOC.xlsx ----------
// Desconto por volume progressivo: cada faixa desconta so os ativos que caem nela.
function volFator(n){
  if(n<=0)return 0;
  let s=0, prev=0;
  for(let k=1;k<=4;k++){
    const d=pv('vol_desc_'+k);
    s+=Math.max(0,n-pv('vol_lim_'+k))*(d-prev)/100;
    prev=d;
  }
  return s/n;
}
// Mensalidade de tabela de um servico: tabela com volume, nunca abaixo do minimo do tier.
function servico(tab,n,minimo){
  const f=volFator(n), vol=tab*f, liquido=tab-vol, minAj=Math.max(0,minimo-liquido);
  return {n,tab,f,vol,minAj,base:liquido+minAj,minimo};
}
// Combo (so com NOC e SOC juntos) e prazo. Setup = mensalidade do servico x fator do prazo.
function comercial(s,meses,combo){
  const cb=combo?pv('desc_combo')/100:0;
  const pz=pv('prz_'+meses)/100;
  // o minimo do tier e piso do preço final: combo e prazo nunca levam abaixo dele
  const comboV=Math.min(s.base*cb, Math.max(0,s.base-s.minimo));
  const aposCombo=s.base-comboV;
  const prazoV=Math.min(aposCombo*pz, Math.max(0,aposCombo-s.minimo));
  const mensal=aposCombo-prazoV;
  return {...s,comboV,prazoV,mensal,setup:mensal*pv('setup_'+meses),cbPct:cb*100,pzPct:pz*100,fzSetup:pv('setup_'+meses)};
}
function bandsVol(box,n,un){
  const L=[0,pv('vol_lim_1'),pv('vol_lim_2'),pv('vol_lim_3'),pv('vol_lim_4')];
  const D=[0,pv('vol_desc_1'),pv('vol_desc_2'),pv('vol_desc_3'),pv('vol_desc_4')];
  const linhas=[];
  for(let k=0;k<5;k++){
    const ini=k===0?1:L[k]+1, fim=k<4?L[k+1]:null;
    const ativa=n>=ini&&(fim===null||n<=fim);
    const rot=fim===null?'acima de '+int(L[k])+' '+un:(k===0?'até '+int(fim)+' '+un:int(ini)+' a '+int(fim)+' '+un);
    linhas.push('<div class="band'+(ativa?' act':'')+'"><span>'+rot+'</span><span>'+pc(D[k])+' de desconto</span></div>');
  }
  html(box,linhas.join(''));
}
function painel(p,ativo,c,meses,tierTxt,ativosTxt){
  const campos=['ativos','tab','vol','volp','mint','min','base','prazo','prazop','combo','combop','mensal','setup','setupf'];
  if(!ativo){campos.forEach(k=>set('p'+p+k,''));set('p'+p+'tier','');set('p'+p+'ativos','');return}
  set('p'+p+'tier',tierTxt);
  set('p'+p+'ativos',ativosTxt);
  set('p'+p+'tab',brl(c.tab));
  set('p'+p+'vol','− '+brl(c.vol));
  set('p'+p+'volp',c.n?pc(c.f*100)+' de desconto médio':'sem ativos');
  set('p'+p+'min',c.minAj>0?'+ '+brl(c.minAj):'—');
  set('p'+p+'mint',c.minAj>0?'mínimo do tier de '+brl(c.minimo)+' vale para este cliente':'mínimo do tier: '+brl(c.minimo));
  set('p'+p+'base',brl(c.base));
  set('p'+p+'prazo','− '+brl(c.prazoV));
  set('p'+p+'prazop',pc(c.pzPct)+' por prazo de '+meses+' meses');
  set('p'+p+'combo',c.comboV>0?'− '+brl(c.comboV):'—');
  set('p'+p+'combop',c.cbPct>0?pc(c.cbPct)+' por levar NOC e SOC':'só vale com NOC e SOC juntos');
  set('p'+p+'mensal',brl(c.mensal));
  set('p'+p+'setup',brl(c.setup));
  set('p'+p+'setupf',c.fzSetup?'('+fm(c.fzSetup,1)+' × mensalidade do serviço)':'sem setup neste prazo');
}

function calc(){
  [0,1,2,3].forEach(i=>{const e=el('leg_lv'+i);if(e)e.textContent=fm(pv('lv'+i),0)});
  if(!ZT.length||!CT.length||!T.length)return;
  const nOn=usaN(), sOn=usaS();
  svc=nOn&&sOn?'both':nOn?'noc':sOn?'soc':'none';
  document.body.dataset.svc=svc;
  el('tn').disabled=!nOn; el('ts').disabled=!sOn;
  const tN=sel('tn'), tS=sel('ts');
  const meses=sel('mo',36);
  const loc=inp('loc'), rep=sel('rep',1), arm=sel('arm',0);
  set('tnResumo',MATRIZ.noc.length?resumoTier('noc',tN):'');
  set('tsResumo',MATRIZ.soc.length?resumoTier('soc',tS):'');

  // ----- NOC: inventario, metricas e quantidades que entram no preco -----
  const lv=[pv('lv0'),pv('lv1'),pv('lv2'),pv('lv3')], iv=Math.max(1,pv('iv'));
  let hosts=0, metrics=0, srv=0, eq=0, nao=0, det=[];
  T.forEach((t,i)=>{
    const q=inp('q'+i), n=Math.min(3,sel('l'+i,0)), c=sel('c'+i,2);
    hosts+=q; metrics+=q*lv[n];
    if(c===0)srv+=q; else if(c===1)eq+=q; else nao+=q;
    if(q>0)det.push({grupo:t[0],qtd:q,nivel:OPC_COMPL[n],classe:c});
  });
  const nvps=metrics/iv;
  const zt=ZT.find(t=>metrics<=t[0])||ZT[ZT.length-1];
  const zHist=nvps*86400*pv('hdz')*pv('zbx_bytes_valor')/1e9, zTr=metrics*24*365*pv('tdy')*pv('zbx_bytes_trend')/1e9;
  // eventos: dias x eventos/s x 86400 x (bytes por evento + tags x bytes por tag); so existem com metricas
  const zEvt=metrics>0?pv('zbx_dias_eventos')*pv('zbx_eventos_seg')*86400*(pv('zbx_bytes_evento')+pv('zbx_tags_evento')*pv('zbx_bytes_tag'))/1e9:0;
  const zDisk=zHist+zTr+zEvt, zBk=zDisk*pv('bkp')/100, zCpu=zt[2]/pv('oci_vcpu_por_ocpu'), zRam=zt[3];
  const oc=pv('oci_cpu'), orm=pv('oci_ram'), obl=pv('oci_blk'), oar=pv('oci_arc');
  const zc=[zCpu*oc, zRam*orm, zDisk*obl, zBk*oar], nInf=zc[0]+zc[1]+zc[2]+zc[3];
  el('proxOut').value=int(loc)+' proxy(ies) · R$ 0,00 de infraestrutura';

  // ----- SOC: fontes de dados (tres quantidades da planilha) -----
  const est=inp('wa0'), srvS=inp('wa1'), logS=inp('wa2');
  const ag=est+srvS+logS;
  // categoria do indexer: estacoes e servidores dividem a system-activity; syslog/API tem a sua (w[4])
  let fps=0, g90=0, wdet=[];
  const categorias=new Set();
  W.forEach((w,i)=>{const a=inp('wa'+i);fps+=a*w[2];g90+=a*w[3];if(a>0){categorias.add(w[4]||w[0]);wdet.push({tipo:w[0],agentes:a})}});
  const cats=categorias.size;
  // HA: nos do indexer (1, 2 ou 3). Sem agentes nao ha indexer, entao nao ha HA.
  const nos=ag>0?rep:1, extras=nos-1;
  const dadosBase=g90*pv('wret')/90+cats*pv('wazuh_gb_categoria')+pv('wazuh_gb_cti');
  // dados do indexer em uma copia (no principal). A copia extra (wazuh_replicas) nao fica aqui: entra no HA,
  // para nao ser contada duas vezes. Com 2 ou 3 nos, o fator de replica (1 + copias) so aparece no HA.
  const fatorRep=nos>1?1+pv('wazuh_replicas'):1;
  const wData=dadosBase;
  // disco = 1,5 x dados do indexer + espaco fixo do sistema e pacotes (50 GB); so existe com agentes
  const wDisk=ag>0?wData*pv('wazuh_fator_disco')+pv('wazuh_gb_sistema'):0;
  const aio=ag<=pv('wazuh_aio_limite'), nodeOCPU=(aio?pv('wazuh_vcpu_min'):pv('wazuh_vcpu_rec'))/pv('oci_vcpu_por_ocpu'), nodeRam=aio?pv('wazuh_ram_min'):pv('wazuh_ram_rec');
  const wCpu=nodeOCPU, wRam=nodeRam;
  const epsC=ag*pv('epa');
  const arGB=arm?epsC*pv('dias_por_mes')*86400*pv('evb')*(pv('cmp')/100)/1e9*arm:0;
  // cada no extra tem a sua vCPU, memoria e disco de sistema (50 GB); o HA cobra tambem a copia extra dos dados
  const haCpu=extras*nodeOCPU*oc, haRam=extras*nodeRam*orm;
  const haDiscoRep=nos>1?dadosBase*(fatorRep-1)*pv('wazuh_fator_disco'):0;
  const haDiscoSis=extras*pv('wazuh_gb_sistema');
  const haDiscoGB=haDiscoRep+haDiscoSis;
  const haInfra=haCpu+haRam+haDiscoGB*obl;
  const haMensal=sOn?haInfra*pv('ha_fator_preco'):0;
  const wc=[nodeOCPU*oc*nos, nodeRam*orm*nos, wDisk*obl, arGB*oar], sInf=wc[0]+wc[1]+wc[2]+wc[3];

  // ----- Time: custo e capacidade (so para a margem) -----
  const pool=pv('pool'), spN=pv('split'), spS=100-spN, occ=pv('occ')/100;
  const capN=pv('cn')/occ, capS=pv('cs')/occ;
  const poolN=pool*spN/100, poolS=pool*spS/100;
  const cNv=capN?poolN/capN:0, cEp=capS?poolS/capS:0;
  const timeN=nvps*cNv, timeS=epsC*cEp;
  set('occTxt',pv('occ')+'%');
  set('rn_p',pc(spN));set('rs_p',pc(spS));set('rt_p',pc(100));
  set('rn_c',brl(poolN));set('rs_c',brl(poolS));set('rt_c',brl(pool));
  set('rn_k',d1(capN)+' NVPS');set('rs_k',int(capS)+' EPS');
  set('rn_u',brl4(cNv)+' / NVPS');set('rs_u',brl4(cEp)+' / EPS');

  // ----- Preco da planilha -----
  const tabN=srv*pv('pn_srv_'+(tN+1))+eq*pv('pn_eq_'+(tN+1));
  const tabS=est*pv('ps_est_'+(tS+1))+srvS*pv('ps_srv_'+(tS+1))+logS*pv('ps_log_'+(tS+1));
  const combo=nOn&&sOn;
  const N=nOn?comercial(servico(tabN,srv+eq,pv('pn_min_'+(tN+1))),meses,combo):null;
  const S=sOn?comercial(servico(tabS,ag,pv('ps_min_'+(tS+1))),meses,combo):null;
  const horasH=inp('horas'), horasV=horasH*pv('hora_esp');
  const mN=N?N.mensal:0, mS=S?S.mensal:0, servs=mN+mS, P=servs+horasV+haMensal;
  const su=(N?N.setup:0)+(S?S.setup:0);
  const tcv=P*meses+su, piso=P*(1-pv('desc_vend')/100);

  // ----- Composicao do preco, passo a passo: guardada com a proposta (tela, impressao e Excel leem daqui) -----
  const arred=x=>+(+x||0).toFixed(2);
  const nivelTxt=(tab,t)=>(MATRIZ[tab].filter(r=>r[0]==='nivel')[t]||[])[1]||'';
  const faixasVol=[0,1,2,3,4].map(k=>{
    const L=[0,pv('vol_lim_1'),pv('vol_lim_2'),pv('vol_lim_3'),pv('vol_lim_4')], D=[0,pv('vol_desc_1'),pv('vol_desc_2'),pv('vol_desc_3'),pv('vol_desc_4')];
    return {ini:k===0?1:L[k]+1, fim:k<4?L[k+1]:null, desc:D[k]};
  });
  const blocoComp=(X,extra)=>X?{...extra, tabela:arred(X.tab), desc_vol_pct:+(X.f*100).toFixed(2), desc_vol:arred(X.vol),
    minimo:arred(X.minimo), ajuste_minimo:arred(X.minAj), base:arred(X.base),
    combo_pct:+(X.cbPct||0).toFixed(2), combo:arred(X.comboV), prazo_meses:meses, prazo_pct:+(X.pzPct||0).toFixed(2), prazo:arred(X.prazoV),
    mensal:arred(X.mensal), setup_fator:X.fzSetup||0, setup:arred(X.setup)}:null;
  const COMP={versao:1, faixas_volume:faixasVol,
    noc:blocoComp(N,{tier:'Tier '+(tN+1), tier_nome:nivelTxt('noc',tN), ativos:srv+eq, servidores:srv, equipamentos:eq, nao_conta:nao,
      preco_servidor:pv('pn_srv_'+(tN+1)), preco_equipamento:pv('pn_eq_'+(tN+1)),
      tab_servidores:arred(srv*pv('pn_srv_'+(tN+1))), tab_equipamentos:arred(eq*pv('pn_eq_'+(tN+1)))}),
    soc:blocoComp(S,{tier:'Tier '+(tS+1), tier_nome:nivelTxt('soc',tS), ativos:ag, estacoes:est, servidores:srvS, fontes_log:logS,
      preco_estacao:pv('ps_est_'+(tS+1)), preco_servidor:pv('ps_srv_'+(tS+1)), preco_fonte:pv('ps_log_'+(tS+1)),
      tab_estacoes:arred(est*pv('ps_est_'+(tS+1))), tab_servidores:arred(srvS*pv('ps_srv_'+(tS+1))), tab_fontes:arred(logS*pv('ps_log_'+(tS+1)))}),
    horas:{horas:horasH, valor_hora:pv('hora_esp'), mensal:arred(horasV)},
    ha:(sOn&&nos>1)?{nos, nos_extras:extras, fator_replica:fatorRep, vcpu_no:aio?pv('wazuh_vcpu_min'):pv('wazuh_vcpu_rec'), ram_no:nodeRam,
      cpu_oci:arred(haCpu), ram_oci:arred(haRam),
      disco_rep_gb:+haDiscoRep.toFixed(1), disco_rep_oci:arred(haDiscoRep*obl),
      disco_sis_gb:+haDiscoSis.toFixed(1), disco_sis_oci:arred(haDiscoSis*obl),
      custo_oci:arred(haInfra), fator_preco:pv('ha_fator_preco'), mensal:arred(haMensal)}:null,
    total:{mensal_servicos:arred(servs), mensal:arred(P), setup:arred(su), meses, tcv:arred(tcv), desc_vend_pct:pv('desc_vend'), piso:arred(piso)}};

  painel('N',nOn,N,meses,'Tier '+(tN+1)+': '+(MATRIZ.noc.filter(r=>r[0]==='nivel')[tN]||[])[1],
    int(srv)+' servidores ou VMs + '+int(eq)+' equipamentos de rede');
  painel('S',sOn,S,meses,'Tier '+(tS+1)+': '+(MATRIZ.soc.filter(r=>r[0]==='nivel')[tS]||[])[1],
    int(est)+' estações + '+int(srvS)+' servidores + '+int(logS)+' fontes de log');
  if(nOn)bandsVol('bandN',srv+eq,'ativos'); else html('bandN','');
  if(sOn)bandsVol('bandS',ag,'ativos'); else html('bandS','');

  set('invResumo','Para o preço: '+int(srv)+' servidores ou VMs, '+int(eq)+' equipamentos de rede e '+int(nao)+' que não contam. Para o monitoramento entram '+int(hosts)+' itens e '+int(metrics)+' métricas.');
  set('socResumo','Para o preço: '+int(ag)+' ativos (estações, servidores e fontes de log). Eventos por segundo estimados: '+d2(epsC)+'.');
  set('t_suf',txtSetup(meses,su,(N?N.mensal:0)+(S?S.mensal:0)));
  set('t_pr',brl(P));set('t_su',brl(su));set('t_tcv',brl(tcv));set('t_piso',brl(piso));
  set('t_serv',brl(servs));set('t_horas',brl(horasV));set('t_pr2',brl(P));
  set('t_horasd',horasH?int(horasH)+' h por mês × '+brl(pv('hora_esp'))+' a hora':'não contratadas');

  const av=[];
  if(!nOn&&!sOn)av.push('Marque ao menos um serviço no passo 1.');
  if(nOn&&srv+eq===0)av.push('NOC: informe as quantidades no passo 2. Sem ativos, vale só o mínimo do tier.');
  if(sOn&&ag===0)av.push('SOC: informe as quantidades no passo 2. Sem ativos, vale só o mínimo do tier.');
  if(N&&N.minAj>0)av.push('NOC: vale o mínimo do tier de '+brl(N.minimo)+' por mês.');
  if(S&&S.minAj>0)av.push('SOC: vale o mínimo do tier de '+brl(S.minimo)+' por mês.');
  if(srv+eq>2000||ag>2000)av.push('Acima de 2.000 ativos em um serviço: trate como projeto e valide com a diretoria.');
  html('avisos',av.map(a=>'<p class="aviso'+(a.indexOf('mínimo')>=0?' leve':'')+'">'+esc(a)+'</p>').join(''));

  // ----- Margem interna (nao vai para o cliente) -----
  const txp=Math.min(95,pv('tx')), tx=txp/100;
  // o custo de vCPU e memoria de todos os nos ja esta em sInf (wc); o HA so acrescenta o disco dele
  // (copia extra e disco de sistema dos nos extras). Assim nada entra duas vezes na margem.
  const haDiscoCusto=haDiscoGB*obl;
  const infra=(nOn?nInf:0)+(sOn?sInf+haDiscoCusto:0);
  const timeC=(nOn?timeN:0)+(sOn?timeS:0);
  const espC=horasH*pv('ch');
  const custoM=infra+timeC+espC;
  const custoSetup=(nOn?pv('setup_tier_t'+(tN+1))*pv('ch'):0)+(sOn?pv('setup_tier_t'+(tS+1))*pv('ch'):0);
  const liquida=tcv*(1-tx), custoTotal=custoM*meses+custoSetup;
  const marg=liquida?(liquida-custoTotal)/liquida*100:0;
  set('m_custo',brl(custoM));set('m_liq',brl(liquida));set('t_mg',pc(marg));set('m_min',pc(pv('margemin')));
  el('t_mg').style.color=marg<pv('margemin')?'var(--danger)':'';
  const impostosM=P*tx, margemM=P-custoM-impostosM;
  const valores=[infra,timeC+espC,impostosM,margemM];
  const nomes=['Custo de infraestrutura','Custo do time e horas','Impostos','Margem mensal, depois de infra, time e impostos'];
  valores.forEach((v,i)=>{el('bc'+(i+1)).style.width=(P?Math.max(0,v)/P*100:0)+'%'});
  html('leg',valores.map((v,i)=>'<span><i class="leg-'+i+'"></i>'+nomes[i]+' '+brl(v)+'</span>').join(''));
  set('tmsg',infra+timeC>0?'O time é '+pc(timeC/(infra+timeC)*100)+' do custo mensal de infra e time.':'');
  if(marg<pv('margemin'))el('tmsg').innerHTML+=' <span class="st-497726e8">A margem está abaixo do mínimo de '+pc(pv('margemin'))+'. Ajuste o preço, o time ou a infraestrutura antes de enviar.</span>';

  cap(['k1','k2','k3'],'kn',nOn&&capN?nvps/capN*100:0);
  cap(['j1','j2','j3'],'jn',sOn&&capS?epsC/capS*100:0);

  // ----- Dimensionamento e unidades -----
  set('z_m',int(metrics));
  set('z_t',zt[1]+' — até '+int(zt[0])+' métricas, '+int(zt[2])+' vCPU e '+int(zt[3])+' GiB');
  set('z_c',fm(zCpu,zCpu%1?1:0)+' OCPU');set('z_cc',brl(zc[0]));
  set('z_r',int(zRam)+' GB');set('z_rc',brl(zc[1]));
  set('z_d',gbf(zDisk));set('z_dc',brl(zc[2]));
  set('z_b',gbf(zBk));set('z_bc',brl(zc[3]));
  set('z_px',int(loc)+' proxy(ies)');set('z_pxc','R$ 0,00');
  set('z_tt',brl(nInf));
  set('w_a',int(ag)+' ativos · '+d2(epsC)+' eventos indexados/s');
  set('w_t',(aio?'Mínimo':'Recomendado')+' — '+int(wCpu*pv('oci_vcpu_por_ocpu'))+' vCPU e '+int(wRam)+' GiB');
  set('w_c',fm(wCpu,wCpu%1?1:0)+' OCPU');set('w_cc',brl(wc[0]));
  set('w_r',int(wRam)+' GB');set('w_rc',brl(wc[1]));
  set('w_d',gbf(wDisk));set('w_dc',brl(wc[2]));
  set('w_b',gbf(arGB));set('w_bc',brl(wc[3]));
  set('w_tt',brl(sInf));
  [0,1,2].forEach(l=>{set('u_m'+l,int(lv[l]));set('u_n'+l,d2(lv[l]/iv));set('u_c'+l,brl(lv[l]/iv*cNv))});
  set('u_se',d2(pv('epa')));set('u_sc',brl(pv('epa')*cEp));

  // ----- Custo por host e preco por tier (so interno) -----
  // Time: custo do host pelo volume que ele gera. Infra: rateada pelo inventario atual (metricas no NOC, agentes no SOC).
  const infraPorMetrica=metrics>0?nInf/metrics:null, infraPorAgente=ag>0?sInf/ag:null;
  const nivelNome=['Simples','Médio','Complexo'];
  const linhasHost=[];
  [0,1,2].forEach(l=>{
    [['Servidor, VM ou nuvem','pn_srv_'],['Equipamento de rede','pn_eq_']].forEach(([tipo,pre])=>{
      linhasHost.push({grupo:'NOC · '+nivelNome[l], tipo, qtd:int(lv[l])+' métricas',
        tempo:(lv[l]/iv)*cNv, infra:infraPorMetrica==null?null:infraPorMetrica*lv[l],
        precos:[1,2,3].map(t=>pv(pre+t))});
    });
  });
  [['Estação de trabalho','ps_est_'],['Servidor','ps_srv_'],[Composicao.DISPOSITIVOS,'ps_log_']].forEach(([tipo,pre])=>{
    linhasHost.push({grupo:'SOC', tipo, qtd:d2(pv('epa'))+' eventos/s',
      tempo:pv('epa')*cEp, infra:infraPorAgente, precos:[1,2,3].map(t=>pv(pre+t))});
  });
  const margemCor=m=>m==null?'':(m<0?' class="valor-negativo"':'');
  const linhaHtml=x=>{
    const total=x.infra==null?x.tempo:x.tempo+x.infra;
    const margens=x.precos.map(p=>p>0?(p-total)/p*100:null);
    return '<tr><td class="esq">'+esc(x.grupo)+'</td><td class="esq">'+esc(x.tipo)+'</td><td>'+x.qtd+'</td>'
      +'<td>'+brl(x.tempo)+'</td><td>'+(x.infra==null?'—':brl(x.infra))+'</td><td><b>'+brl(total)+'</b></td>'
      +x.precos.map(p=>'<td>'+brl(p)+'</td>').join('')
      +margens.map(m=>'<td'+margemCor(m)+'>'+(m==null?'—':pc(m))+'</td>').join('')+'</tr>';
  };
  html('hostTab','<table><thead><tr><th class="esq">Grupo</th><th class="esq">Host</th><th>Volume</th>'
    +'<th>Custo de time</th><th>Custo de infra</th><th>Custo total</th>'
    +'<th>Preço T1</th><th>Preço T2</th><th>Preço T3</th><th>Margem T1</th><th>Margem T2</th><th>Margem T3</th>'
    +'</tr></thead><tbody>'+linhasHost.map(linhaHtml).join('')+'</tbody></table>');
  set('hostNota','Time: cada NVPS custa '+brl4(cNv)+' por mês e cada EPS custa '+brl4(cEp)+', pelo volume que o time já atende hoje. '
    +(infraPorMetrica==null?'Sem inventário, a infraestrutura não entra: preencha o passo 2. ':'Infraestrutura: '+brl4(infraPorMetrica)+' por métrica e '+brl(infraPorAgente||0)+' por agente SOC, pelo inventário atual. ')
    +'O custo interno é o mesmo em todos os tiers: o tier muda só o preço. Margens em vermelho são negativas, antes de desconto por volume e prazo.');
  set('ociMsg','Preços OCI: OCPU '+brl(oc)+' por mês · memória '+brl(orm)+' por GB · disco em bloco '+brl4(obl)+' por GB · archive '+brl4(oar)+' por GB.');

  // ----- Dimensionamento guardado com a proposta (base do Excel) -----
  const DIM={versao:1,intervalo_s:iv,nocContratado:nOn,socContratado:sOn,
    grupos:T.map((t,i)=>({grupo:t[0],descricao:t[1]||'',qtd:inp('q'+i),nivel:OPC_COMPL[Math.min(3,sel('l'+i,0))],classe:sel('c'+i,2)})),
    zabbix:nOn?{tier:zt[1],limite_metricas:zt[0],vcpu:zt[2],ram_gb:zt[3],vcpu_oci:zCpu,disco_gb:zDisk,backup_gb:zBk,proxies:loc,
      disco_historico_gb:zHist,disco_tendencia_gb:zTr,disco_eventos_gb:zEvt,backup_pct:pv('bkp'),
      custos:{cpu:zc[0],ram:zc[1],disco:zc[2],backup:zc[3],total:nInf}}:null,
    wazuh:sOn?{modo:aio?'minimo':'recomendado',estacoes:est,servidores:srvS,fontes_log:logS,ativos:ag,eps:epsC,
      vcpu:wCpu,ram_gb:wRam,disco_gb:wDisk,arquivo_gb:arGB,replicas:nos,archive_meses:arm,ha_mensal:arred(haMensal),
      dados_indexer_gb:wData,gb_90d:g90,categorias_indexer:cats,gb_categoria:pv('wazuh_gb_categoria'),gb_cti:pv('wazuh_gb_cti'),
      gb_sistema:pv('wazuh_gb_sistema'),fator_disco:pv('wazuh_fator_disco'),retencao_dias:pv('wret'),
      endpoints:W.map((w,i)=>({tipo:w[0],agentes:inp('wa'+i),eps:inp('wa'+i)*w[2],gb_90d:inp('wa'+i)*w[3]})).filter(x=>x.agentes>0),
      custos:{cpu:wc[0],ram:wc[1],disco:wc[2],archive:wc[3],total:sInf}}:null,
    oci:{ocpu:oc,ram_gb:orm,bloco_gb:obl,archive_gb:oar}};
  // ----- Resultado guardado com a proposta -----
  const dv=(N?N.vol+N.prazoV+N.comboV:0)+(S?S.vol+S.prazoV+S.comboV:0);
  LAST={entrada:{servico:svc,cliente:el('cliente').value,meses,localidades:loc,dispositivos:det,
      agentes:wdet,archive_meses:arm,nos_indexer:rep,horas:horasH,tiers:{noc:tN+1,soc:tS+1},
      adds:ADDS,aps_controladora:el('apsCtrl').checked,classes:T.map((t,i)=>({grupo:t[0],classe:sel('c'+i,2)}))},
    resultado:{dimensionamento:DIM,dispositivos:hosts,metricas:metrics,nvps:+nvps.toFixed(2),eps:+epsC.toFixed(1),
      faixa_zabbix:zt[1],infra_noc:+(nOn?nInf:0).toFixed(2),infra_soc:+(sOn?sInf+haDiscoCusto:0).toFixed(2),
      time_noc:+(nOn?timeN:0).toFixed(2),time_soc:+(sOn?timeS:0).toFixed(2),
      custo_por_nvps:+cNv.toFixed(4),custo_por_eps:+cEp.toFixed(4),
      mensalidade:+P.toFixed(2),setup:+su.toFixed(2),piso:+piso.toFixed(2),
      mensal_noc:+mN.toFixed(2),mensal_soc:+mS.toFixed(2),setup_noc:+(N?N.setup:0).toFixed(2),setup_soc:+(S?S.setup:0).toFixed(2),
      horas_mes:+horasV.toFixed(2),horas_h:horasH,desc_noc_brl:+(N?N.vol+N.prazoV+N.comboV:0).toFixed(2),desc_soc_brl:+(S?S.vol+S.prazoV+S.comboV:0).toFixed(2),
      desc_total_brl:+dv.toFixed(2),tcv:+tcv.toFixed(2),margem:+marg.toFixed(2),meses,
      escopo:{noc:escopoSnapshot('noc',tN),soc:escopoSnapshot('soc',tS),horas:{noc:pv('setup_tier_t'+(tN+1)),soc:pv('setup_tier_t'+(tS+1)),tier_noc:tN+1,tier_soc:tS+1}},
      composicao:COMP}};
}
function cap(ids,msg,share){
  const used=pv('occ'),free=100-used,s2=Math.min(share,free),over=Math.max(0,share-free);
  el(ids[0]).style.width=used+'%';el(ids[1]).style.width=s2+'%';el(ids[2]).style.width=Math.min(over,100-used-s2)+'%';
  const t=el(msg);
  if(over>0){t.style.color='var(--danger)';t.textContent='Passa da capacidade em '+pc(over)+'. O time precisa crescer antes de assinar.'}
  else{t.style.color='var(--text-2)';t.textContent='Este cliente usa '+pc(share)+' da capacidade do time. Folga restante: '+pc(free-s2)+'.'}
}
function escopoSnapshot(op,t){
  const linhas=MATRIZ[op].filter(r=>r[0]!=='nivel').map(r=>[r[0],r[1],r[2+t]||'',r[5+t]||'',(r[0]==='funcionalidade'&&r[2+t]==='addon'&&ADDS[op].includes(r[1]))?1:0]);
  const niveis=MATRIZ[op].filter(r=>r[0]==='nivel');
  return {tier:niveis[t]?niveis[t][1]:'',itens:linhas};
}

// ---------- Passos ----------
function irPasso(n){
  if(n>1&&!usaN()&&!usaS()){toast('Marque ao menos um serviço no passo 1.');return}
  PASSO=Math.min(4,Math.max(1,n));
  document.querySelectorAll('[data-pane]').forEach(p=>{p.hidden=+p.dataset.pane!==PASSO});
  document.querySelectorAll('[data-passo]').forEach(b=>{const on=+b.dataset.passo===PASSO;b.classList.toggle('on',on);on?b.setAttribute('aria-current','step'):b.removeAttribute('aria-current')});
  el('antes').disabled=PASSO===1;
  el('depois').hidden=PASSO===4;
  el('depois').textContent='Próximo →';
  window.scrollTo({top:0});
}
document.querySelectorAll('[data-passo]').forEach(b=>b.addEventListener('click',()=>irPasso(+b.dataset.passo)));
el('antes').addEventListener('click',()=>irPasso(PASSO-1));
el('depois').addEventListener('click',()=>irPasso(PASSO+1));
document.addEventListener('input',e=>{if(e.target.matches('input,select'))calc()});
document.addEventListener('change',e=>{if(e.target.matches('input,select'))calc()});

// ---------- Carga ----------
async function load(){
  try{
    const rt=await fetch('/api/tabelas');const tj=await rt.json();
    if(!rt.ok)throw new Error(tj.erro||'Falha ao carregar as tabelas');
    const tab={};tj.forEach(t=>tab[t.chave]=t.dados);
    T=tab.inventario||[];W=tab.wazuh_endpoints||[];ZT=tab.zabbix_hw||[];CT=tab.zabbix_cloud||[];
    MATRIZ={noc:tab.tiers_noc||[],soc:tab.tiers_soc||[]};
    montarTabelas();preencherTiers();renderAddons('noc');renderAddons('soc');
    const r=await fetch('/api/parametros');const j=await r.json();
    if(!r.ok)throw new Error(j.erro||'Falha ao carregar');
    j.forEach(p=>{PAR[p.chave]=p});
    if([12,24,36].includes(pv('mo')))el('mo').value=String(pv('mo'));
    set('meta',j.length+' parâmetros carregados do banco · atualizado em '+
      new Date(j.reduce((a,p)=>p.atualizado_em>a?p.atualizado_em:a,'')+'Z').toLocaleString('pt-BR'));
  }catch(err){set('meta','Não foi possível carregar os parâmetros: '+err.message+'. Confira o acesso e tente de novo.')}
  calc();
  irPasso(1);
}

// ---------- Salvar, abrir e imprimir ----------
el('salvarProp').addEventListener('click',async()=>{
  const cli=el('cliente').value.trim();
  if(!cli){toast('Informe o cliente antes de salvar.');el('cliente').focus();irPasso(1);return}
  if(!usaN()&&!usaS()){toast('Marque ao menos um serviço.');return}
  const par={};Object.keys(PAR).forEach(k=>{par[k]=pv(k)});
  const r=await fetch('/api/propostas',{method:'POST',headers:{'content-type':'application/json'},
    body:JSON.stringify({cliente:cli,servico:svc,entrada:LAST.entrada,parametros:par,resultado:LAST.resultado})});
  const j=await r.json();toast('Cotação '+j.id+' salva com a cópia dos parâmetros.');
});
const vv=(x,f)=>(x==null||isNaN(x))?'—':(f?f(x):brl(x));
const numPt=(x,c)=>x==null?'—':Number(x).toLocaleString('pt-BR',{minimumFractionDigits:c,maximumFractionDigits:c});
const somaOp=(a,b)=>(a==null&&b==null)?null:(a||0)+(b||0);
const txtSetup=(meses,setup,mensal)=>!setup?'Sem setup neste prazo: '+meses+' meses são isentos.':
  'Setup = '+(mensal?fm(setup/mensal,1):'—')+' mensalidade(s) do serviço, no prazo de '+meses+' meses.';
const fmtData=s=>(s?new Date(s):new Date()).toLocaleDateString('pt-BR');
function folha(d,modo){
  const exec=modo==='exec', s=d.servico||'both';
  const temN=s!=='soc', temS=s!=='noc';
  const linhas=[
    temN&&['NOC, monitoramento de infraestrutura (Zabbix)',d.mensal_noc,d.setup_noc],
    temS&&['SOC, segurança e detecção (Wazuh)',d.mensal_soc,d.setup_soc],
    d.horas_mes>0&&['Horas de especialista, por mês',d.horas_mes,null]
  ].filter(Boolean).map(r=>'<tr><td>'+r[0]+'</td><td class="n">'+vv(r[1])+'</td><td class="n">'+vv(r[2])+'</td></tr>').join('');
  let h='<div class="folha">'+
    '<div class="topo"><img src="'+el('logoBase').src+'" alt="Infrati"><div class="t"><h1>Proposta comercial</h1><div class="s">Monitoramento gerenciado NOC e SOC</div></div></div>'+
    '<div class="meta">'+
      '<div><b>Cliente</b><br>'+esc(d.cliente||'não informado')+'</div>'+
      '<div><b>Prazo do contrato</b><br>'+vv(d.meses,x=>x+' meses')+'</div>'+
      '<div><b>Serviços</b><br>'+(SERV[s]||'—')+'</div>'+
      '<div><b>Data</b><br>'+fmtData(d.data)+'</div>'+
    '</div>'+
    '<div class="kpis">'+
      '<div class="kpi"><span>Mensalidade, por mês</span><b>'+vv(d.mensalidade)+'</b></div>'+
      '<div class="kpi"><span>Setup, pago uma vez</span><b>'+vv(d.setup)+'</b><small>'+txtSetup(d.meses,d.setup,(d.mensal_noc||0)+(d.mensal_soc||0))+'</small></div>'+
      '<div class="kpi"><span>Valor total do contrato</span><b>'+vv(d.tcv)+'</b></div>'+
    '</div>'+
    '<h2>Composição de preço</h2>'+
    '<table><thead><tr><th>Serviço</th><th class="n">Mensalidade</th><th class="n">Setup, uma vez</th></tr></thead><tbody>'+linhas+
    '<tr class="tot"><td>Total</td><td class="n">'+vv(d.mensalidade)+'</td><td class="n">'+vv(d.setup)+'</td></tr></tbody></table>';
  h+='<h2>Como o valor foi montado</h2>'+Composicao.composicaoHTML(d,{interno:!exec});
  if(d.escopo)h+=escopoFolha(d,exec,temN,temS);
  if(!exec){
    h+='<h2>Escopo e dimensionamento</h2>'+
    '<table><tbody>'+
      (temN?'<tr><td>Itens monitorados (NOC)</td><td class="n">'+numPt(d.dispositivos,0)+'</td></tr>'+
            '<tr><td>Métricas monitoradas</td><td class="n">'+numPt(d.metricas,0)+'</td></tr>'+
            '<tr><td>Volume NOC (NVPS)</td><td class="n">'+numPt(d.nvps,2)+'</td></tr>'+
            '<tr><td>Faixa do Zabbix</td><td class="n">'+esc(d.faixa_zabbix||'—')+'</td></tr>':'')+
      (temS?'<tr><td>Volume SOC (EPS)</td><td class="n">'+numPt(d.eps,1)+'</td></tr>':'')+
    '</tbody></table>'+
    Composicao.dimensionamentoHTML(d)+
    Composicao.custoHTML(d)+
    Composicao.validacaoHTML(d)+
    '<p class="aviso">Versão interna. Não entregue ao cliente.</p>';
  }
  h+='<div class="rod">Valores em reais (R$), com impostos inclusos. '+(exec?'Visão do cliente: resumo comercial sem custos internos.':'Versão interna com custos e margem.')+
    ' Cotação gerada em '+fmtData(d.data)+'.</div></div>';
  return h;
}
function escopoFolha(d,exec,temN,temS){
  const E=d.escopo; let h='';
  const linha=x=>{const st=x[2],tx=x[3],sel=x[4];let sit;
    if(st==='addon')sit=sel?'Add-on contratado · cobrado à parte':'Add-on · cobrado à parte, não contratado';
    else if(st==='nao')sit='Não incluso';
    else sit=tx&&tx!=='Incluso'?tx:'Incluso';
    return '<tr><td>'+esc(x[1])+'</td><td>'+esc(sit)+'</td></tr>'};
  const bloco=(op,titulo)=>{
    const itens=E[op].itens;
    const grupo=(t,lbl)=>{const L=itens.filter(x=>x[0]===t);return L.length?'<tr><td colspan="2"><b>'+lbl+'</b></td></tr>'+L.map(linha).join(''):''};
    return '<h2>Escopo de atividades: '+titulo+' · '+esc(E[op].tier)+'</h2>'+
      '<table><thead><tr><th>Atividade</th><th>Situação neste tier</th></tr></thead><tbody>'+
      grupo('funcionalidade','Funcionalidades')+grupo('suporte','Suporte')+grupo('relatorio','Relatórios')+'</tbody></table>'};
  if(temN&&E.noc)h+=bloco('noc','NOC');
  if(temS&&E.soc)h+=bloco('soc','SOC');
  h+='<p class="aviso">Add-ons são cobrados à parte e não estão incluídos na mensalidade nem no setup desta proposta.</p>';
  return h;
}
function imprimir(d,modo){el('folha').innerHTML=folha(d,modo);window.print();}
function dadosAtuais(){return {...LAST.resultado,cliente:el('cliente').value.trim(),servico:svc,data:null}}
el('imprimirExec').addEventListener('click',()=>imprimir(dadosAtuais(),'exec'));
el('imprimirFull').addEventListener('click',()=>imprimir(dadosAtuais(),'full'));

let PROPS={};
el('verProp').addEventListener('click',async()=>{
  const r=await fetch('/api/propostas');const j=await r.json();
  PROPS=Object.fromEntries(j.map(p=>[p.id,p]));
  el('listaProp').innerHTML=j.length?'<table><thead><tr><th>#</th><th class="esq">Cliente</th><th class="esq">Serviço</th>'+
    '<th class="n">Mensalidade</th><th class="n">Total</th><th class="n">Margem</th><th class="esq">Salva em</th><th class="esq">Ações</th></tr></thead><tbody>'+
    j.map(p=>{const res=JSON.parse(p.resultado);return '<tr><td>'+p.id+'</td><td class="esq">'+esc(p.cliente)+'</td><td class="esq">'+
      (SERV[p.servico]||esc(p.servico))+'</td><td class="n">'+vv(res.mensalidade)+'</td><td class="n">'+vv(res.tcv)+'</td><td class="n">'+
      (res.margem==null?'—':pc(res.margem))+'</td><td class="esq">'+new Date(p.criado_em.replace(' ','T')+'Z').toLocaleString('pt-BR')+
      '</td><td class="esq"><div class="btns"><button class="pri" data-carregar="'+p.id+'">Abrir para revisar</button> <button data-id="'+p.id+'" data-modo="exec">Visão do cliente</button> <button data-id="'+p.id+'" data-modo="full">Versão interna</button> <button data-del="'+p.id+'">Excluir</button></div></td></tr>'}).join('')+'</tbody></table>'
    :'<p class="muted">Nenhuma cotação salva ainda. Ao salvar, ela aparece aqui para reabrir, revisar ou imprimir.</p>';
});
async function carregarProposta(id){
  const r=await fetch('/api/propostas/'+id); const p=await r.json();
  if(p.erro){toast(p.erro);return}
  if(el('cliente').value.trim()&&!confirm('Abrir a cotação #'+id+' substitui o que está na tela. Continuar?'))return;
  const ent=JSON.parse(p.entrada), res=JSON.parse(p.resultado), escopoP=res.escopo||{};
  const snap=JSON.parse(p.parametros||'{}');
  el('usaN').checked=p.servico!=='soc';
  el('usaS').checked=p.servico!=='noc';
  el('cliente').value=p.cliente||'';
  el('mo').value=[12,24,36].includes(ent.meses||res.meses)?String(ent.meses||res.meses):'36';
  el('loc').value=ent.localidades??1;
  el('rep').value=String(ent.nos_indexer??1);
  el('arm').value=String(ent.archive_meses??12);
  el('horas').value=String(ent.horas??0);
  const det=ent.dispositivos||[], classes=ent.classes||[];
  T.forEach((t,i)=>{const d=det.find(x=>x.grupo===t[0]);const c=classes.find(x=>x.grupo===t[0]);
    el('q'+i).value=d?d.qtd:0; el('l'+i).value=String(d?Math.max(0,OPC_COMPL.indexOf(d.nivel)):0);
    el('c'+i).value=String(c?c.classe:(t[4]===undefined?2:t[4]))});
  {const wi=idxWifi();el('apsCtrl').checked=ent.aps_controladora!==undefined?!!ent.aps_controladora:(wi>=0&&el('c'+wi).value==='2')}
  const ag=ent.agentes||[];
  // propostas gravadas antes da migracao 011 trazem o nome antigo ("Syslog e API, sem agente"): aceita os dois
  const nomeAntigo=n=>String(n).replace(/^Dispositivos de rede \((.*)\)$/,'$1');
  W.forEach((w,i)=>{const a=ag.find(x=>x.tipo===w[0]||nomeAntigo(w[0])===x.tipo||nomeAntigo(x.tipo)===w[0]); el('wa'+i).value=a?a.agentes:0});
  el('tn').value=String((escopoP.horas?.tier_noc||2)-1);
  el('ts').value=String((escopoP.horas?.tier_soc||2)-1);
  ADDS.noc=(escopoP.noc?.itens||[]).filter(x=>x[4]).map(x=>x[1]);
  ADDS.soc=(escopoP.soc?.itens||[]).filter(x=>x[4]).map(x=>x[1]);
  renderAddons('noc');renderAddons('soc');
  calc();
  const difs=Object.keys(snap).filter(k=>PAR[k]&&Number(snap[k])!==Number(PAR[k].valor));
  const data=new Date(p.criado_em.replace(' ','T')+'Z').toLocaleString('pt-BR');
  el('bannerTxt').innerHTML='<b>Cotação #'+id+' aberta</b> · '+esc(p.cliente)+' · salva em '+data+
    (difs.length?'<br><span class="st-81fa6ce4">'+difs.length+' parâmetro(s) mudaram desde essa cotação. Os valores mostrados usam os parâmetros atuais: '+
      difs.map(k=>esc(PAR[k].rotulo||k)).join(', ')+'.</span>':
      '<br><span class="muted">Os parâmetros são os mesmos de quando foi salva.</span>')+
    '<br><span class="muted">Salvar cria uma nova cotação; a original fica como está.</span>';
  el('bannerProp').hidden=false;
  irPasso(1);
  el('cliente').focus();
  toast('Cotação #'+id+' aberta para revisão.');
}
el('bannerNova').addEventListener('click',()=>{
  if(!confirm('Começar uma cotação nova? Os dados da tela serão apagados.'))return;
  location.reload();
});
el('listaProp').addEventListener('click',async e=>{
  const c=e.target.closest('button[data-carregar]');
  if(c){carregarProposta(c.dataset.carregar);return}
  const x=e.target.closest('button[data-del]');
  if(x){
    const id=x.dataset.del, p=PROPS[id];
    if(!confirm('Excluir a cotação #'+id+' de '+(p?p.cliente:'')+'? Esta ação não pode ser desfeita.'))return;
    const r=await fetch('/api/propostas/'+id,{method:'DELETE',headers:{'x-requested-with':'calc'}});
    const j=await r.json();
    if(j.excluidas){toast('Cotação #'+id+' excluída.');el('verProp').click();}
    else toast(j.erro||'Não foi possível excluir a cotação.');
    return;
  }
  const b=e.target.closest('button[data-modo]');if(!b)return;
  const p=PROPS[b.dataset.id];if(!p)return;
  imprimir({...JSON.parse(p.resultado),cliente:p.cliente,servico:p.servico,data:p.criado_em.replace(' ','T')+'Z'},b.dataset.modo);
});

const QS=new URLSearchParams(location.search), IMP=QS.get('imprimir');
if(IMP&&/^[1-9][0-9]{0,11}$/.test(IMP)){
  // Imprime a proposta salva como ela foi gravada (sem recalcular com os parametros atuais).
  fetch('/api/propostas/'+IMP).then(r=>r.json()).then(p=>{
    if(p.erro){document.body.insertAdjacentHTML('afterbegin','<p class="st-287f770e">'+esc(p.erro)+'</p>');return}
    const d={...JSON.parse(p.resultado),cliente:p.cliente,servico:p.servico,data:p.criado_em.replace(' ','T')+'Z'};
    const go=()=>imprimir(d,QS.get('modo')==='full'?'full':'exec');
    el('logoBase').complete?go():el('logoBase').addEventListener('load',go,{once:true});
  });
} else {
  load().then(()=>{const q=QS.get('proposta');if(q&&/^[1-9][0-9]{0,11}$/.test(q))carregarProposta(q)});
}
