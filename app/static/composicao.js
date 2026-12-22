/* Composicao do preco, dimensionamento e custo: um so texto para a tela (propostas) e a impressao (calculadora).
   Os numeros vem do campo `composicao` e `dimensionamento` do resultado guardado com a proposta. */
(function (global) {
  const NAO = 'não registrado nesta cotação (reabra e salve de novo)';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const brl = v => 'R$ ' + Number(v || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const menos = v => '− ' + brl(v);
  const pct = v => Number(v || 0).toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + '%';
  const pct1 = v => Number(v || 0).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
  const inteiro = v => Number(v || 0).toLocaleString('pt-BR', { maximumFractionDigits: 0 });
  const numero = (v, c = 2) => Number(v || 0).toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c });
  const DISPOSITIVOS = 'Dispositivos de rede (Syslog e API, sem agente)';

  // linha de tabela: passo, como e calculado, valor
  const linha = (rotulo, como, valor, cls) =>
    '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td>' + rotulo + '</td><td>' + como + '</td><td class="n">' + valor + '</td></tr>';
  const cabecalho = '<thead><tr><th>Passo</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead>';

  function contador() {
    let n = 0;
    return () => ++n;
  }

  function blocoServico(titulo, X, tipo, meses) {
    const passo = contador();
    const preco = (q, p) => inteiro(q) + ' × ' + brl(p) + ' (preço do ' + esc(X.tier) + ')';
    const l = [];
    if (tipo === 'noc') {
      l.push(linha(passo() + '. Servidores ou VMs', preco(X.servidores, X.preco_servidor), brl(X.tab_servidores)));
      l.push(linha(passo() + '. Equipamentos de rede', preco(X.equipamentos, X.preco_equipamento), brl(X.tab_equipamentos)));
      if (X.nao_conta > 0) l.push(linha('Não conta no preço', inteiro(X.nao_conta) + ' itens monitorados, sem cobrança', '—'));
    } else {
      l.push(linha(passo() + '. Estações de trabalho', preco(X.estacoes, X.preco_estacao), brl(X.tab_estacoes)));
      l.push(linha(passo() + '. Servidores', preco(X.servidores, X.preco_servidor), brl(X.tab_servidores)));
      l.push(linha(passo() + '. ' + DISPOSITIVOS, preco(X.fontes_log, X.preco_fonte), brl(X.tab_fontes)));
    }
    l.push(linha('Valor de tabela', 'soma dos itens acima, antes de qualquer desconto', brl(X.tabela), 'sub'));
    l.push(linha(passo() + '. Desconto por volume',
      pct(X.desc_vol_pct) + ' de desconto médio sobre ' + inteiro(X.ativos) + ' ativos. Cada faixa desconta só os ativos dela (veja a tabela de faixas).',
      X.desc_vol > 0 ? menos(X.desc_vol) : 'sem desconto'));
    l.push(linha(passo() + '. Mínimo do tier',
      X.ajuste_minimo > 0
        ? 'o valor ficou abaixo do mínimo de ' + brl(X.minimo) + ' por mês, então sobe até esse mínimo'
        : 'mínimo de ' + brl(X.minimo) + ' por mês. O valor já passou dele, então não sobe',
      X.ajuste_minimo > 0 ? '+ ' + brl(X.ajuste_minimo) : '—'));
    l.push(linha('Base após volume e mínimo', 'valor de tabela − desconto por volume + ajuste de mínimo', brl(X.base), 'sub'));
    if (X.combo_pct > 0) {
      l.push(linha(passo() + '. Desconto combo NOC + SOC', pct(X.combo_pct) + ' por levar os dois serviços juntos', menos(X.combo)));
    }
    l.push(linha(passo() + '. Desconto por prazo',
      pct(X.prazo_pct) + ' por contrato de ' + inteiro(meses) + ' meses' + (X.prazo_pct > 0 ? '' : ' (sem desconto nesse prazo)'),
      X.prazo > 0 ? menos(X.prazo) : '—'));
    l.push(linha('Mensalidade do ' + (tipo === 'noc' ? 'NOC' : 'SOC'), 'base − combo − desconto por prazo', brl(X.mensal), 'tot'));
    l.push(linha(passo() + '. Setup, pago uma vez',
      X.setup_fator > 0
        ? numero(X.setup_fator, X.setup_fator % 1 ? 1 : 0) + ' mensalidade(s) do serviço, no prazo de ' + inteiro(meses) + ' meses'
        : 'sem setup neste prazo',
      brl(X.setup)));
    // tier_nome ja traz o numero do tier (ex.: 'Tier 2 - Flex Managed')
    return '<h3>' + esc(titulo) + ' · ' + esc(X.tier_nome || X.tier) + '</h3>' +
      '<table class="comp">' + cabecalho + '<tbody>' + l.join('') + '</tbody></table>';
  }

  function blocoFaixas(F, C) {
    const dentro = (x, f) => x != null && x >= f.ini && (f.fim === null || x <= f.fim);
    const marca = (x, f) => (dentro(x, f) ? '<b>← ' + inteiro(x) + ' ativos aqui</b>' : '');
    const n = C.noc ? C.noc.ativos : null, s = C.soc ? C.soc.ativos : null;
    const linhas = F.map(f => {
      const rot = f.fim === null ? 'acima de ' + inteiro(f.ini - 1) + ' ativos'
        : (f.ini === 1 ? 'de 1 a ' + inteiro(f.fim) + ' ativos' : 'de ' + inteiro(f.ini) + ' a ' + inteiro(f.fim) + ' ativos');
      const ativa = dentro(n, f) || dentro(s, f);
      return '<tr' + (ativa ? ' class="act"' : '') + '><td>' + rot + '</td><td class="n">' + pct(f.desc) + '</td><td>' + marca(n, f) + '</td><td>' + marca(s, f) + '</td></tr>';
    }).join('');
    return '<h3>Faixas de volume</h3><p class="explica">Quanto mais ativos, maior o desconto médio. O desconto de cada faixa vale só para os ativos dentro dela.</p>' +
      '<table class="comp"><thead><tr><th>Faixa de ativos</th><th class="n">Desconto</th><th>NOC</th><th>SOC</th></tr></thead><tbody>' + linhas + '</tbody></table>';
  }

  // HA do SOC: cada parcela aparece sozinha, do custo na OCI ao valor cobrado
  function blocoHA(H) {
    const nosExtras = H.nos_extras;
    const l = [];
    l.push(linha('Nós do indexer', H.nos + ' nós no total: 1 principal e ' + nosExtras + ' extra(s)', inteiro(H.nos) + ' nós'));
    l.push(linha('Nós extras: vCPU', nosExtras + ' nó(s) × ' + numero(H.vcpu_no, 0) + ' vCPU por nó, convertidas em OCPU', brl(H.cpu_oci)));
    l.push(linha('Nós extras: memória', nosExtras + ' nó(s) × ' + numero(H.ram_no, 0) + ' GB por nó', brl(H.ram_oci)));
    l.push(linha('Cópia extra dos dados (disco)', '+' + numero(H.disco_rep_gb, 1) + ' GB de réplica dos índices, pelo custo do disco', brl(H.disco_rep_oci)));
    l.push(linha('Disco de sistema dos nós extras', nosExtras + ' nó(s) × ' + numero(H.disco_sis_gb / (nosExtras || 1), 0) + ' GB de sistema e pacotes, pelo custo do disco', brl(H.disco_sis_oci)));
    l.push(linha('Custo do HA na OCI, por mês', 'soma das parcelas acima', brl(H.custo_oci), 'sub'));
    l.push(linha('Valor do HA cobrado, por mês', 'custo do HA × ' + numero(H.fator_preco, 2) + (H.fator_preco === 1 ? ' (repasse ao custo)' : ''), brl(H.mensal), 'tot'));
    return '<h3>Alta disponibilidade (HA) · SOC</h3>' +
      '<p class="explica">Com mais de um nó, o SOC ganha HA. O valor do HA entra na mensalidade total, em linha própria, e não passa pelos descontos.</p>' +
      '<table class="comp"><thead><tr><th>Parcela</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead><tbody>' + l.join('') + '</tbody></table>';
  }

  function blocoTotal(C, interno) {
    const T = C.total, passo = contador();
    const l = [];
    l.push(linha('Mensalidade dos serviços', 'soma das mensalidades do NOC e do SOC (passos acima)', brl(T.mensal_servicos)));
    if (C.horas && C.horas.horas > 0) {
      l.push(linha('Horas de especialista', numero(C.horas.horas, C.horas.horas % 1 ? 1 : 0) + ' h por mês × ' + brl(C.horas.valor_hora) + ' a hora', brl(C.horas.mensal)));
    }
    if (C.ha) {
      l.push(linha('Alta disponibilidade (HA), SOC', 'custo dos nós extras e da cópia dos dados (bloco HA acima)', brl(C.ha.mensal)));
    }
    l.push(linha('Mensalidade total, por mês', 'serviços + horas + HA', brl(T.mensal), 'tot'));
    l.push(linha('Setup, pago uma vez', 'soma dos setups do NOC e do SOC', brl(T.setup)));
    l.push(linha('Valor total do contrato', brl(T.mensal) + ' × ' + inteiro(T.meses) + ' meses + ' + brl(T.setup) + ' de setup', brl(T.tcv), 'tot'));
    if (interno) {
      l.push(linha('Piso de negociação', 'mensalidade total com o desconto máximo do vendedor, de ' + pct(T.desc_vend_pct), brl(T.piso)));
    }
    return '<h3>Total da proposta</h3><table class="comp"><thead><tr><th>Item</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead><tbody>' + l.join('') + '</tbody></table>';
  }

  // Tela e impressao: passo a passo do preco. Sem custo, sem margem.
  function composicaoHTML(R, opts) {
    const interno = !!(opts && opts.interno);
    const C = R && R.composicao;
    if (!C) return '<p class="aviso">Passo a passo do preço ' + NAO + '.</p>';
    let h = '<p class="explica">Como o valor foi montado: cada ativo entra pelo preço do seu tier. Depois saem os descontos, nesta ordem: volume, ajuste de mínimo, combo NOC + SOC e prazo. Por fim, somamos NOC, SOC e horas para chegar à mensalidade e ao valor do contrato.</p>';
    if (C.noc) h += blocoServico('NOC · Zabbix', C.noc, 'noc', C.total.meses);
    if (C.soc) h += blocoServico('SOC · Wazuh', C.soc, 'soc', C.total.meses);
    if (C.ha) h += blocoHA(C.ha);
    if (C.horas && C.horas.horas > 0) {
      h += '<h3>Horas de especialista</h3><table class="comp"><thead><tr><th>Item</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead><tbody>' +
        linha('Horas por mês', numero(C.horas.horas, C.horas.horas % 1 ? 1 : 0) + ' h × ' + brl(C.horas.valor_hora) + ' a hora', brl(C.horas.mensal)) +
        '</tbody></table><p class="explica">Entram na mensalidade todo mês. Não entram no setup.</p>';
    }
    h += blocoTotal(C, interno);
    if (C.faixas_volume) h += '<div class="bloco">' + blocoFaixas(C.faixas_volume, C) + '</div>';
    return h;
  }

  // Tabela para conferir na planilha: cada entrada e cada resultado, com a célula correspondente
  function validacaoHTML(R) {
    const C = R && R.composicao;
    if (!C || !C.total) return '<p class="aviso">Tabela de validação ' + NAO + '.</p>';
    const T = C.total;
    const H = C.horas || { horas: 0, mensal: 0 };
    const tierNum = t => { const m = /Tier (\d)/.exec(t || ''); return m ? m[1] : '—'; };
    const L = (campo, celula, valor, cls) =>
      '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td>' + campo + '</td><td>' + celula + '</td><td class="n">' + valor + '</td></tr>';
    let h = '<h3>Tabela de validação manual</h3>';
    h += '<p class="explica">Para conferir na planilha <i>Preco_base_NOC_SOC.xlsx</i>, aba Calculadora: digite as entradas nas células indicadas e compare os resultados com a coluna do app. Os valores são os desta cotação salva.</p>';
    h += '<table class="comp"><thead><tr><th>Campo ou conta</th><th>Célula na planilha</th><th class="n">Valor no app</th></tr></thead><tbody>';
    h += L('Prazo do contrato, em meses', 'B6', inteiro(T.meses), 'sub');
    if (C.noc) {
      const X = C.noc;
      h += L('Tier do NOC (1, 2 ou 3)', 'B9', tierNum(X.tier), 'sub');
      h += L('Servidores e VMs', 'B10', inteiro(X.servidores));
      h += L('Equipamentos de rede', 'B11', inteiro(X.equipamentos));
      h += L('Ativos do NOC', 'B23', inteiro(X.ativos));
      h += L('Preço de tabela, por mês', 'B24', brl(X.tabela));
      h += L('Desconto por volume', 'B25', pct(X.desc_vol_pct));
      h += L('Mensalidade de tabela, após volume e mínimo', 'B26', brl(X.base));
      h += L('Desconto NOC + SOC', 'B27', pct(X.combo_pct));
      h += L('Desconto por prazo', 'B28', pct(X.prazo_pct));
      h += L('Mensalidade do NOC', 'B29', brl(X.mensal), 'tot');
      h += L('Setup do NOC', 'B33', brl(X.setup));
    }
    if (C.soc) {
      const X = C.soc;
      h += L('Tier do SOC (1, 2 ou 3)', 'B14', tierNum(X.tier), 'sub');
      h += L('Estações de trabalho', 'B15', inteiro(X.estacoes));
      h += L('Servidores do SOC', 'B16', inteiro(X.servidores));
      h += L('Outras fontes de log', 'B17', inteiro(X.fontes_log));
      h += L('Ativos do SOC', 'C23', inteiro(X.ativos));
      h += L('Preço de tabela, por mês', 'C24', brl(X.tabela));
      h += L('Desconto por volume', 'C25', pct(X.desc_vol_pct));
      h += L('Mensalidade de tabela, após volume e mínimo', 'C26', brl(X.base));
      h += L('Desconto por prazo', 'C28', pct(X.prazo_pct));
      h += L('Mensalidade do SOC', 'C29', brl(X.mensal), 'tot');
      h += L('Setup do SOC', 'C33', brl(X.setup));
    }
    h += L('Horas de especialista por mês', 'B19', numero(H.horas, H.horas % 1 ? 1 : 0));
    h += L('Horas de especialista, valor mensal', 'D30', brl(H.mensal));
    const baseP = (T.mensal_servicos || 0) + (H.mensal || 0);
    h += L('Mensalidade base (serviços + horas)', 'D31', brl(baseP), 'sub');
    h += L('Setup, pago uma vez', 'D33', brl(T.setup));
    // Total da planilha (D31 × B6 + D33) sem arredondar a mensalidade: sai do total salvo, sem a parte do HA
    const haMensal = C.ha ? (C.ha.mensal || 0) : 0;
    const totalPlanilha = (T.tcv || 0) - haMensal * (T.meses || 0);
    h += L('Total do contrato no prazo (D31 × B6 + D33)', 'D34', brl(totalPlanilha), 'tot');
    if (C.ha) {
      h += L('HA (não existe na planilha; entra só no app)', '—', brl(C.ha.mensal));
      h += L('Mensalidade total no app, com HA', '—', brl(T.mensal), 'sub');
      h += L('Total do contrato no app, com HA', '—', brl(T.tcv), 'tot');
    }
    h += '</tbody></table>';
    h += '<p class="explica">Se cada linha da planilha bater com a coluna do app, a proposta está conferida. Diferença acima de R$ 0,50 indica entrada digitada errada ou parâmetro diferente.</p>';
    return h;
  }

  // Interno: custo, margem e dimensionamento de infraestrutura
  function custoHTML(R) {
    const soma = (a, b) => (a == null && b == null) ? null : (a || 0) + (b || 0);
    const v = x => x == null ? '—' : brl(x);
    const infraN = R.infra_noc, infraS = R.infra_soc;
    const margem = R.margem == null ? '—' : pct1(R.margem);
    return '<h3>Custo e margem (uso interno)</h3><table class="comp"><thead><tr><th>Item (mensal, exceto setup)</th><th class="n">NOC</th><th class="n">SOC</th><th class="n">Total</th></tr></thead><tbody>' +
      '<tr><td>Infraestrutura: vCPU, memória, disco e backup/arquivo</td><td class="n">' + v(infraN) + '</td><td class="n">' + v(infraS) + '</td><td class="n">' + v(soma(infraN, infraS)) + '</td></tr>' +
      '<tr><td>Custo do time (NVPS e EPS, uso compartilhado)</td><td class="n">' + v(R.time_noc) + '</td><td class="n">' + v(R.time_soc) + '</td><td class="n">' + v(soma(R.time_noc, R.time_soc)) + '</td></tr>' +
      '<tr><td>Descontos aplicados (volume, combo e prazo)</td><td class="n">' + v(R.desc_noc_brl) + '</td><td class="n">' + v(R.desc_soc_brl) + '</td><td class="n">' + v(R.desc_total_brl) + '</td></tr>' +
      '<tr class="tot"><td>Margem sobre a receita líquida</td><td></td><td></td><td class="n">' + margem + '</td></tr>' +
      '</tbody></table>' +
      '<p class="explica">Margem = (valor líquido de impostos − custo total) ÷ valor líquido. Abaixo do alerta, revise o preço, o time ou a infraestrutura.</p>';
  }

  // Interno: como o dimensionamento saiu (disco por componente, sizing e preco OCI)
  function dimensionamentoHTML(R) {
    const d = R.dimensionamento;
    if (!d) return '<p class="aviso">Dimensionamento ' + NAO + '.</p>';
    const z = d.zabbix, w = d.wazuh;
    let h = '<h3>Dimensionamento de infraestrutura</h3>';
    if (z) {
      h += '<table class="comp"><thead><tr><th>Zabbix (NOC)</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead><tbody>' +
        linha('Faixa de hardware', 'pelo número de métricas monitoradas', esc(z.tier)) +
        linha('vCPU e memória', 'tabela de hardware da faixa', numero(z.vcpu, 0) + ' vCPU · ' + numero(z.ram_gb, 0) + ' GB') +
        linha('OCPU equivalentes na OCI', 'vCPU ÷ fator de vCPU por OCPU', numero(z.vcpu_oci, 1) + ' OCPU') +
        linha('Disco do histórico', 'itens × frequência de coleta × tamanho do registro, pelos dias guardados', numero(z.disco_historico_gb, 1) + ' GB') +
        linha('Disco de tendências', 'itens × 24 × 365 × tamanho da tendência, pelos anos guardados', numero(z.disco_tendencia_gb, 1) + ' GB') +
        linha('Disco de eventos', 'dias × eventos por segundo × 86.400 × bytes por evento e por tag', numero(z.disco_eventos_gb, 1) + ' GB') +
        linha('Disco total', 'histórico + tendências + eventos', numero(z.disco_gb, 1) + ' GB', 'sub') +
        linha('Backup', 'disco total × ' + numero(z.backup_pct, 0) + '%', numero(z.backup_gb, 1) + ' GB') +
        '</tbody></table>';
    }
    if (w) {
      // valor que nao foi gravado nesta cotacao (proposta salva antes da versao atual) aparece explicado, nao como zero
      const v = (x, f) => (x === undefined || x === null) ? '<span class="muted">não registrado nesta cotação (reabra e salve de novo)</span>' : f(x);
      const tipos = Array.isArray(w.endpoints) ? w.endpoints : [];
      const gbTotal = tipos.length ? tipos.reduce((s, t) => s + (+t.gb_90d || 0), 0) : w.gb_90d;
      let porTipo = '';
      tipos.forEach(t => {
        const ag = +t.agentes || 0;
        const unitEps = ag ? (+t.eps || 0) / ag : 0;
        const unitGb = ag ? (+t.gb_90d || 0) / ag : 0;
        porTipo += linha(esc(t.tipo) + ': EPS', ag + ' agentes × ' + numero(unitEps, 2) + ' EPS por agente', numero(t.eps, 1) + ' EPS') +
          linha(esc(t.tipo) + ': GB por 90 dias', ag + ' agentes × ' + numero(unitGb, 2) + ' GB por agente (90 dias)', numero(t.gb_90d, 1) + ' GB');
      });
      h += '<table class="comp"><thead><tr><th>Wazuh (SOC)</th><th>Como é calculado</th><th class="n">Valor</th></tr></thead><tbody>' +
        linha('Modo', w.modo === 'minimo' ? 'até o limite de ativos da configuração mínima' : 'acima do limite: configuração recomendada', w.modo === 'minimo' ? 'Mínimo' : 'Recomendado') +
        porTipo +
        linha('Eventos indexados por segundo, total', 'soma do EPS de todos os tipos', v(w.eps, x => numero(x, 1) + ' EPS'), 'sub') +
        linha('Dados em 90 dias, total', 'soma dos GB por 90 dias de todos os tipos', v(gbTotal, x => numero(x, 1) + ' GB'), 'sub') +
        linha('Dados do indexer (uma cópia)', 'dados em 90 dias × retenção ÷ 90 + ' + v(w.gb_categoria, x => numero(x, 0)) + ' GB por categoria (' + v(w.categorias_indexer, x => inteiro(x)) + ') + ' + v(w.gb_cti, x => numero(x, 0)) + ' GB de CTI', v(w.dados_indexer_gb, x => numero(x, 1) + ' GB')) +
        linha('Disco do nó principal', 'dados × ' + v(w.fator_disco, x => numero(x, 1)) + ' + ' + v(w.gb_sistema, x => numero(x, 0)) + ' GB de sistema e pacotes', v(w.disco_gb, x => numero(x, 1) + ' GB'), 'sub') +
        linha('Nós do indexer', w.replicas > 1 ? 'cluster com HA: ' + inteiro(w.replicas - 1) + ' nó(s) extra(s); a cópia extra dos dados e o disco de cada nó extra entram no HA' : 'nó único, sem HA', inteiro(w.replicas) + ' nó(s)') +
        linha('vCPU e memória por nó', 'tabela do Wazuh para o modo escolhido (cada nó)', numero(w.vcpu, 1) + ' vCPU · ' + numero(w.ram_gb, 0) + ' GB') +
        linha('Arquivo (archive)', 'EPS × dias por mês × tamanho do evento × compressão × meses', v(w.arquivo_gb, x => numero(x, 1) + ' GB')) +
        '</tbody></table>';
    }
    return h;
  }

  // Estilo unico, usado pela tela de propostas e pela folha de impressao.
  const CSS = [
    '.comp{width:100%;border-collapse:collapse;font-size:10pt;margin:4px 0 6px}',
    '.comp th,.comp td{padding:5px 7px;border-bottom:1px solid #e3e8ee;text-align:left;vertical-align:top}',
    '.comp th{font-size:9pt;color:#555;font-weight:600;background:#f3f6f9}',
    '.comp .n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}',
    '.comp tr,.bloco{break-inside:avoid}',
    '.comp tr.sub td{background:#f7f9fb;font-weight:600}',
    '.comp tr.tot td{font-weight:700;border-top:1.2px solid #333}',
    '.comp tr.act td{background:#eef5fc}',
    '.explica{font-size:9.5pt;color:#444;margin:4px 0 8px;line-height:1.35}',
    '.folha h3,#modalCorpo h3{font-size:10.5pt;margin:12px 0 4px;color:#0b1d33;break-after:avoid}',
    '@media print{.comp,.comp tr{break-inside:avoid}}'
  ].join('');
  const estilo = document.createElement('style');
  estilo.textContent = CSS;
  document.head.appendChild(estilo);

  global.Composicao = { composicaoHTML, custoHTML, dimensionamentoHTML, validacaoHTML, brl, pct, pct1, NAO, DISPOSITIVOS };
})(window);
