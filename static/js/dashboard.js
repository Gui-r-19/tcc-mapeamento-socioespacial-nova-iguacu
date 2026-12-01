"use strict";

const CORES = ['#dceee3', '#b2d5bd', '#73af96', '#358571', '#0e5b4f'];
const COR_SELECAO = '#c66a3d';
const POR_PAGINA = 12;
const estado = {
  mapa: null, camada: null, feicoes: new Map(), bairros: new Map(), dados: new Map(),
  indicadores: [], campo: null, selecionado: null, ano: null, carregado: false,
  modo: 'explorar', comparacao: {a: '', b: ''}, chaveComparacao: null,
  grafico: null, linhasPagina: [], pagina: 1, busca: '', ordem: 'desc',
  rankingTodos: false, rankingSujo: true, escala: null,
  buscaExplorar: {resultados: [], ativo: -1},
  toqueAtivo: false, mapaEnquadrado: false, vistaMapa: null, ajustandoMapa: false,
};
const ui = Object.fromEntries([
  'filtros-consulta', 'busca-explorar-container', 'busca-explorar',
  'resultados-busca-explorar', 'sugestoes-bairro', 'busca-sem-resultados',
  'mensagem-busca-explorar', 'ver-bairro-mapa', 'ver-bairro-indicadores', 'titulo-detalhes',
  'dimensao', 'indicador', 'status', 'ano-referencia', 'total-bairros', 'indicador-mapa',
  'indicador-grafico', 'mapa', 'ajuda-mapa', 'recentralizar', 'alternar-toque',
  'legenda', 'detalhes', 'aviso-selecao', 'comparar-bairro', 'bairro-a', 'bairro-b',
  'trocar-bairros', 'mensagem-comparacao', 'comparacao-vazia', 'comparacao-resultado',
  'tabela-comparacao', 'nome-bairro-a', 'nome-bairro-b', 'ordem-ranking',
  'busca-bairro', 'limpar-busca', 'ver-todos', 'ranking-resumo', 'ranking-completo',
  'titulo-resumo', 'resumo-pagina', 'msg-grafico', 'chart-inner', 'grafico',
  'ranking-texto', 'ranking-consulta', 'ranking-bairro', 'explorar-ranking',
  'selecao-grafico', 'lista-ranking', 'pagina-anterior', 'pagina-proxima', 'pagina-ranking',
].map(id => [id, document.getElementById(id)]));
const abas = [...document.querySelectorAll('[role="tab"]')];
const modoToque = window.matchMedia('(max-width: 767px), (pointer: coarse)');

function elemento(tag, classe, texto) {
  const no = document.createElement(tag);
  if (classe) no.className = classe;
  if (texto !== undefined) no.textContent = texto;
  return no;
}

function formatar(valor, unidade, casas = 2) {
  if (!Number.isFinite(valor)) return '—';
  if (unidade === 'R$') {
    return valor.toLocaleString('pt-BR', {
      style: 'currency', currency: 'BRL', maximumFractionDigits: casas,
    });
  }
  return valor.toLocaleString('pt-BR', {maximumFractionDigits: casas}) + (unidade === '%' ? '%' : '');
}

function indicadorAtual() {
  return estado.indicadores.find(item => item.campo === estado.campo);
}

function normalizarNome(nome) {
  return nome.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR').trim();
}

function fecharBuscaExplorar() {
  ui['resultados-busca-explorar'].hidden = true;
  ui['busca-explorar'].setAttribute('aria-expanded', 'false');
  ui['busca-explorar'].removeAttribute('aria-activedescendant');
  estado.buscaExplorar.ativo = -1;
  ui['mensagem-busca-explorar'].textContent = '';
}

function pesquisarBairros() {
  const termo = normalizarNome(ui['busca-explorar'].value);
  if (!termo || !estado.carregado || estado.modo !== 'explorar') {
    fecharBuscaExplorar();
    return;
  }
  const resultados = [...estado.bairros.entries()]
    .filter(([, bairro]) => normalizarNome(bairro.nome_bairro).includes(termo))
    .sort((a, b) => a[1].nome_bairro.localeCompare(b[1].nome_bairro, 'pt-BR') || a[0].localeCompare(b[0]));
  estado.buscaExplorar = {resultados: resultados.map(([codigo]) => codigo), ativo: -1};
  ui['sugestoes-bairro'].replaceChildren();
  resultados.forEach(([codigo, bairro], indice) => {
    const opcao = elemento('li', 'neighborhood-option');
    opcao.id = `sugestao-bairro-${indice}`;
    opcao.dataset.codigo = codigo;
    opcao.setAttribute('role', 'option');
    opcao.setAttribute('aria-selected', 'false');
    opcao.append(elemento('span', '', bairro.nome_bairro), elemento('small', '', `Código: ${codigo}`));
    ui['sugestoes-bairro'].append(opcao);
  });
  ui['busca-sem-resultados'].hidden = resultados.length > 0;
  ui['sugestoes-bairro'].hidden = resultados.length === 0;
  ui['sugestoes-bairro'].scrollTop = 0;
  ui['resultados-busca-explorar'].hidden = false;
  ui['busca-explorar'].setAttribute('aria-expanded', 'true');
  ui['busca-explorar'].removeAttribute('aria-activedescendant');
  ui['mensagem-busca-explorar'].textContent = resultados.length ?
    `${resultados.length} ${resultados.length === 1 ? 'bairro encontrado' : 'bairros encontrados'}. Use as setas e Enter para selecionar.` :
    'Nenhum bairro encontrado. Tente outra parte do nome.';
}

function moverSugestao(direcao) {
  if (ui['resultados-busca-explorar'].hidden) pesquisarBairros();
  const busca = estado.buscaExplorar;
  if (ui['resultados-busca-explorar'].hidden || !busca.resultados.length) return;
  busca.ativo = busca.ativo < 0 ? (direcao > 0 ? 0 : busca.resultados.length - 1) :
    (busca.ativo + direcao + busca.resultados.length) % busca.resultados.length;
  const opcoes = [...ui['sugestoes-bairro'].children];
  opcoes.forEach((opcao, indice) => opcao.setAttribute('aria-selected', String(indice === busca.ativo)));
  const ativa = opcoes[busca.ativo];
  ui['busca-explorar'].setAttribute('aria-activedescendant', ativa.id);
  // Role apenas a lista; scrollIntoView também poderia deslocar a página.
  const lista = ui['sugestoes-bairro'];
  const topo = ativa.offsetTop - lista.offsetTop;
  if (topo < lista.scrollTop) lista.scrollTop = topo;
  else if (topo + ativa.offsetHeight > lista.scrollTop + lista.clientHeight) {
    lista.scrollTop = topo + ativa.offsetHeight - lista.clientHeight;
  }
}

function localizarBairro(codigo) {
  if (!estado.bairros.has(codigo)) return;
  selecionar(codigo);
  const camada = estado.feicoes.get(codigo);
  if (estado.mapa && camada?.getBounds().isValid()) {
    // A camada inclui todas as partes de Polygon e MultiPolygon.
    estado.mapa.fitBounds(camada.getBounds(), {padding: [24, 24], maxZoom: 15, animate: false});
    estado.mapaEnquadrado = true;
    memorizarVistaMapa();
  }
}

function linhasOrdenadas(ordem = 'desc') {
  const campo = estado.campo;
  return [...estado.dados.values()]
    .filter(linha => estado.bairros.has(linha.codigo_bairro) && Number.isFinite(linha[campo]))
    .map(linha => ({...linha, nome: estado.bairros.get(linha.codigo_bairro).nome_bairro}))
    .sort((a, b) => {
      const diferenca = ordem === 'asc' ? a[campo] - b[campo] : b[campo] - a[campo];
      return diferenca || a.nome.localeCompare(b.nome, 'pt-BR');
    });
}

function criarEscala(valores) {
  if (!valores.length) return null;
  const minimo = Math.min(...valores);
  const maximo = Math.max(...valores);
  if (minimo === maximo) return {limites: [minimo, maximo], cores: [CORES[2]]};
  return {
    limites: Array.from({length: 6}, (_, i) => minimo + (maximo - minimo) * i / 5),
    cores: CORES,
  };
}

function corValor(valor, escala) {
  if (!escala || !Number.isFinite(valor)) return '#dce4e0';
  // Os mesmos limites alimentam os polígonos e os rótulos da legenda.
  const indice = escala.cores.findIndex((_, i) => valor < escala.limites[i + 1]);
  return escala.cores[indice < 0 ? escala.cores.length - 1 : indice];
}

function renderLegenda() {
  const meta = indicadorAtual();
  const escala = estado.escala;
  ui.legenda.replaceChildren();
  if (!escala || !meta) {
    ui.legenda.append(elemento('p', 'muted', 'Sem indicadores importados: o mapa permite apenas conferir os bairros.'));
    return;
  }
  const titulo = elemento('p', 'legend-heading', meta.rotulo);
  titulo.append(elemento('span', '', `${meta.unidade} · Menor valor → maior valor`));
  const lista = elemento('ul', 'legend-scale');
  escala.cores.forEach((cor, i) => {
    const faixa = elemento('li');
    const amostra = elemento('span', 'legend-swatch');
    amostra.style.backgroundColor = cor;
    amostra.setAttribute('aria-hidden', 'true');
    const inferior = formatar(escala.limites[i], meta.unidade, 6);
    const superior = formatar(escala.limites[i + 1], meta.unidade, 6);
    const rotulo = escala.cores.length === 1 ? `Valor único: ${inferior}` :
      `${inferior} ≤ valor ${i === escala.cores.length - 1 ? '≤' : '<'} ${superior}`;
    faixa.append(amostra, elemento('span', '', rotulo));
    lista.append(faixa);
  });
  const nota = elemento('p', 'legend-note', `${escala.cores.length === 1 ? 'Todos os valores são iguais.' : 'Cinco faixas de intervalos iguais.'} As cores indicam magnitude, sem avaliação de qualidade. `);
  const semDado = elemento('span', 'missing-swatch');
  semDado.setAttribute('aria-hidden', 'true');
  nota.append(semDado, document.createTextNode('Sem dado disponível.'));
  ui.legenda.append(titulo, lista, nota);
}

function aplicarEstilos() {
  const campo = estado.campo;
  estado.feicoes.forEach((camada, codigo) => {
    const ativo = codigo === estado.selecionado;
    camada.setStyle({
      color: ativo ? COR_SELECAO : '#57786a', weight: ativo ? 3.5 : 1,
      fillColor: corValor(estado.dados.get(codigo)?.[campo], estado.escala),
      fillOpacity: 0.86,
    });
    if (ativo) camada.bringToFront();
    const caminho = camada.getElement();
    if (caminho) caminho.setAttribute('aria-pressed', String(ativo));
  });
}

function renderDetalhes() {
  const bairro = estado.bairros.get(estado.selecionado);
  if (!bairro) return;
  ui.detalhes.replaceChildren(
    elemento('h3', 'neighborhood-name', bairro.nome_bairro),
    elemento('p', 'neighborhood-code', `Código territorial: ${bairro.codigo_bairro} · Ano: ${estado.ano ?? 'não disponível'}`),
  );
  const linha = estado.dados.get(estado.selecionado);
  if (!linha) {
    ui.detalhes.append(elemento('p', 'muted', 'Não há indicadores disponíveis para este bairro.'));
    return;
  }
  const grupos = elemento('div', 'dimension-grid');
  [...new Set(estado.indicadores.map(item => item.dimensao))].forEach(dimensao => {
    const grupo = elemento('section', 'dimension');
    grupo.append(elemento('h4', '', dimensao));
    const lista = elemento('dl');
    estado.indicadores.filter(item => item.dimensao === dimensao).forEach(item => {
      const registro = elemento('div', `indicator-row${item.campo === estado.campo ? ' current-indicator' : ''}`);
      registro.append(elemento('dt', '', item.rotulo), elemento('dd', '', formatar(linha[item.campo], item.unidade)));
      lista.append(registro);
    });
    grupo.append(lista);
    grupos.append(grupo);
  });
  ui.detalhes.append(grupos);
}

function abrirModo(modo, focarPainel = false) {
  if (!abas.some(aba => aba.dataset.modo === modo)) return;
  estado.modo = modo;
  fecharBuscaExplorar();
  ui['busca-explorar-container'].hidden = modo !== 'explorar';
  ui['filtros-consulta'].classList.toggle('com-busca-bairro', modo === 'explorar');
  abas.forEach(aba => {
    const ativa = aba.dataset.modo === modo;
    aba.setAttribute('aria-selected', String(ativa));
    aba.tabIndex = ativa ? 0 : -1;
    document.getElementById(aba.getAttribute('aria-controls')).hidden = !ativa;
  });
  if (estado.carregado) {
    if (modo === 'comparar') renderComparacao();
    if (modo === 'ranking') renderRanking();
  }
  requestAnimationFrame(() => {
    if (estado.modo !== modo) return;
    if (modo === 'explorar') redimensionarMapa();
    if (modo === 'ranking' && estado.grafico) estado.grafico.resize();
    if (focarPainel) {
      const titulo = document.getElementById(`titulo-${modo}`);
      titulo.focus({preventScroll: true});
      titulo.scrollIntoView({block: 'start', behavior: 'instant'});
    }
  });
}

function configurarToque() {
  if (!estado.mapa) return;
  const mover = !modoToque.matches || estado.toqueAtivo;
  ['dragging', 'touchZoom', 'doubleClickZoom', 'boxZoom'].forEach(recurso => {
    estado.mapa[recurso][mover ? 'enable' : 'disable']();
  });
  estado.mapa.scrollWheelZoom.disable();
  ui.mapa.classList.toggle('toque-livre', modoToque.matches && !estado.toqueAtivo);
  ui.mapa.classList.toggle('toque-ativo', modoToque.matches && estado.toqueAtivo);
  ui['alternar-toque'].setAttribute('aria-pressed', String(estado.toqueAtivo));
  ui['alternar-toque'].textContent = estado.toqueAtivo ? 'Desativar toque no mapa' : 'Ativar toque no mapa';
  ui['ajuda-mapa'].textContent = !modoToque.matches ?
    'Arraste para explorar. Use + e − para ampliar. A roda do mouse rola a página.' :
    estado.toqueAtivo ? 'Toque ativo: arraste ou use dois dedos para ampliar. Desative para voltar à rolagem da página.' :
      'Role a página livremente. Ative o toque para mover o mapa. Os botões + e − continuam disponíveis.';
}

function recentralizar() {
  if (estado.camada?.getLayers().length) {
    estado.mapa.fitBounds(estado.camada.getBounds(), {padding: [20, 20], animate: false});
    estado.mapaEnquadrado = true;
    memorizarVistaMapa();
  }
}

function memorizarVistaMapa() {
  const centro = estado.mapa.getCenter();
  estado.vistaMapa = {centro: [centro.lat, centro.lng], zoom: estado.mapa.getZoom()};
}

function redimensionarMapa() {
  if (!estado.mapa || estado.modo !== 'explorar' || !ui.mapa.clientWidth) return;
  // Redimensionar um mapa oculto pode alterar sua origem em pixels. A vista
  // lógica permanece separada desses ajustes para evitar deslocamento cumulativo.
  estado.ajustandoMapa = true;
  try {
    estado.mapa.invalidateSize({pan: true, animate: false});
    if (estado.vistaMapa) estado.mapa.setView(estado.vistaMapa.centro, estado.vistaMapa.zoom, {animate: false});
    else if (!estado.mapaEnquadrado) recentralizar();
  } finally {
    estado.ajustandoMapa = false;
  }
}

function iniciarMapa(geo) {
  ui.mapa.replaceChildren();
  if (typeof L === 'undefined') {
    ui.mapa.append(elemento('p', 'chart-message', 'O mapa não pôde ser carregado. Verifique sua conexão. Os modos Comparar bairros e Ranking continuam disponíveis.'));
    return;
  }
  estado.mapa = L.map('mapa', {scrollWheelZoom: false, dragging: false, touchZoom: false, doubleClickZoom: false, fadeAnimation: false, trackResize: false})
    .setView([-22.75, -43.46], 11);
  estado.mapa.on('moveend', () => {
    if (estado.modo === 'explorar' && estado.mapaEnquadrado && !estado.ajustandoMapa) memorizarVistaMapa();
  });
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(estado.mapa);
  estado.camada = L.geoJSON(geo, {
    onEachFeature(feature, camada) {
      const codigo = String(feature.properties.codigo_bairro);
      estado.feicoes.set(codigo, camada);
      camada.on('click', () => selecionar(codigo));
      camada.bindTooltip(elemento('span', '', feature.properties.nome_bairro));
    },
  }).addTo(estado.mapa);
  estado.feicoes.forEach((camada, codigo) => {
    const caminho = camada.getElement();
    if (!caminho) return;
    caminho.setAttribute('tabindex', '0');
    caminho.setAttribute('role', 'button');
    caminho.setAttribute('aria-label', `Selecionar bairro ${estado.bairros.get(codigo).nome_bairro}`);
    caminho.addEventListener('keydown', evento => {
      if (evento.key === 'Enter' || evento.key === ' ') {
        evento.preventDefault();
        evento.stopPropagation();
        selecionar(codigo);
      }
    });
  });
  ui.recentralizar.disabled = false;
  ui['alternar-toque'].disabled = false;
  configurarToque();
  if (estado.modo === 'explorar') recentralizar();
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(redimensionarMapa).observe(ui.mapa);
  } else window.addEventListener('resize', redimensionarMapa);
}

function selecionar(codigo) {
  if (!estado.bairros.has(codigo)) return;
  estado.selecionado = codigo;
  aplicarEstilos();
  renderDetalhes();
  ui['comparar-bairro'].disabled = false;
  ui['busca-explorar'].value = estado.bairros.get(codigo).nome_bairro;
  fecharBuscaExplorar();
  ui['ver-bairro-mapa'].disabled = !estado.mapa;
  ui['ver-bairro-indicadores'].disabled = false;
  atualizarSelecaoGrafico();
  ui['aviso-selecao'].textContent = `Bairro ${estado.bairros.get(codigo).nome_bairro}, código ${codigo}, selecionado. Painel territorial atualizado.${estado.mapa ? ' Use Ver no mapa ou Ver indicadores para acessar a consulta.' : ' Mapa indisponível; os indicadores continuam disponíveis.'}`;
}

function preencherFiltros() {
  const dimensoes = [...new Set(estado.indicadores.map(item => item.dimensao))];
  ui.dimensao.replaceChildren();
  dimensoes.forEach(dimensao => {
    const opcao = elemento('option', '', dimensao);
    opcao.value = dimensao;
    ui.dimensao.append(opcao);
  });
  sincronizarFiltro();
}

function sincronizarFiltro() {
  const meta = indicadorAtual();
  if (!meta) return;
  ui.dimensao.value = meta.dimensao;
  ui.indicador.replaceChildren();
  estado.indicadores.filter(item => item.dimensao === meta.dimensao).forEach(item => {
    const opcao = elemento('option', '', item.rotulo);
    opcao.value = item.campo;
    ui.indicador.append(opcao);
  });
  ui.indicador.value = estado.campo;
}

function alterarIndicador(campo) {
  if (!estado.indicadores.some(item => item.campo === campo)) return;
  estado.campo = campo;
  estado.pagina = 1;
  estado.rankingSujo = true;
  sincronizarFiltro();
  atualizarVisualizacao();
}

function preencherBairros() {
  const bairros = [...estado.bairros.values()].sort((a, b) => a.nome_bairro.localeCompare(b.nome_bairro, 'pt-BR'));
  ['bairro-a', 'bairro-b'].forEach(id => {
    const select = ui[id];
    select.replaceChildren(elemento('option', '', 'Selecione um bairro'));
    select.firstElementChild.value = '';
    bairros.forEach(bairro => {
      const opcao = elemento('option', '', bairro.nome_bairro);
      opcao.value = bairro.codigo_bairro;
      select.append(opcao);
    });
    select.disabled = false;
  });
}

function sincronizarComparacao() {
  ['a', 'b'].forEach(lado => {
    const select = ui[`bairro-${lado}`];
    const outro = estado.comparacao[lado === 'a' ? 'b' : 'a'];
    select.value = estado.comparacao[lado];
    [...select.options].forEach(opcao => { opcao.disabled = Boolean(opcao.value && opcao.value === outro); });
  });
  ui['trocar-bairros'].disabled = !estado.comparacao.a || !estado.comparacao.b;
}

function escolherComparacao(lado, codigo) {
  const outro = estado.comparacao[lado === 'a' ? 'b' : 'a'];
  if (codigo && (codigo === outro || !estado.bairros.has(codigo))) {
    sincronizarComparacao();
    ui['mensagem-comparacao'].textContent = 'Escolha dois bairros diferentes. Um bairro não pode ser comparado com ele mesmo.';
    return;
  }
  estado.comparacao[lado] = codigo;
  sincronizarComparacao();
  renderComparacao();
}

function formatarDiferenca(valorA, valorB, unidade) {
  if (!Number.isFinite(valorA) || !Number.isFinite(valorB)) return '—';
  // Arredonda a apresentação, sem alterar os valores territoriais carregados.
  const valor = Number((valorA - valorB).toFixed(2));
  const opcoes = {maximumFractionDigits: 2, signDisplay: 'exceptZero'};
  if (unidade === 'R$') return valor.toLocaleString('pt-BR', {...opcoes, style: 'currency', currency: 'BRL'});
  return `${valor.toLocaleString('pt-BR', opcoes)} ${unidade === '%' ? 'p.p.' : 'unidades'}`;
}

function renderComparacao() {
  sincronizarComparacao();
  const {a, b} = estado.comparacao;
  const pronta = Boolean(a && b && a !== b);
  ui['comparacao-vazia'].hidden = pronta;
  ui['comparacao-resultado'].hidden = !pronta;
  if (!pronta) {
    ui['mensagem-comparacao'].textContent = a || b ? 'Escolha o outro bairro para concluir a comparação.' : 'Escolha dois bairros diferentes para iniciar a comparação.';
    return;
  }
  const bairroA = estado.bairros.get(a), bairroB = estado.bairros.get(b);
  const dadosA = estado.dados.get(a), dadosB = estado.dados.get(b);
  ui['mensagem-comparacao'].textContent = dadosA && dadosB ?
    `${bairroA.nome_bairro} e ${bairroB.nome_bairro} · Ano ${estado.ano} · Oito indicadores sintéticos.` :
    'Há bairros sem indicadores importados. Valores ausentes aparecem como —.';
  const chave = `${a}|${b}|${estado.campo}`;
  if (estado.chaveComparacao === chave) return;
  estado.chaveComparacao = chave;
  ui['nome-bairro-a'].textContent = bairroA.nome_bairro;
  ui['nome-bairro-b'].textContent = bairroB.nome_bairro;
  ui['tabela-comparacao'].querySelectorAll('tbody').forEach(grupo => grupo.remove());
  [...new Set(estado.indicadores.map(item => item.dimensao))].forEach(dimensao => {
    const grupo = elemento('tbody');
    const titulo = elemento('tr', 'dimension-title');
    const cabecalho = elemento('th', '', dimensao);
    cabecalho.colSpan = 4;
    cabecalho.scope = 'rowgroup';
    titulo.append(cabecalho);
    grupo.append(titulo);
    estado.indicadores.filter(item => item.dimensao === dimensao).forEach(item => {
      const linha = elemento('tr', `comparison-row${item.campo === estado.campo ? ' current-indicator' : ''}`);
      const nome = elemento('th', '', item.rotulo);
      nome.scope = 'row';
      linha.append(nome);
      [[bairroA.nome_bairro, dadosA?.[item.campo]], [bairroB.nome_bairro, dadosB?.[item.campo]]].forEach(([bairro, valor]) => {
        const celula = elemento('td');
        const rotulo = elemento('span', 'mobile-label', bairro);
        rotulo.setAttribute('aria-hidden', 'true');
        celula.append(rotulo, elemento('strong', '', formatar(valor, item.unidade)));
        linha.append(celula);
      });
      const diferenca = elemento('td', 'difference-cell');
      const rotulo = elemento('span', 'mobile-label', 'Diferença (A − B)');
      rotulo.setAttribute('aria-hidden', 'true');
      diferenca.append(rotulo, elemento('span', '', formatarDiferenca(dadosA?.[item.campo], dadosB?.[item.campo], item.unidade)));
      linha.append(diferenca);
      grupo.append(linha);
    });
    ui['tabela-comparacao'].append(grupo);
  });
}

function linhasRanking() {
  const campo = estado.campo;
  const linhas = linhasOrdenadas(estado.ordem);
  let posicao = 0;
  return linhas.map((linha, indice) => {
    if (!indice || linha[campo] !== linhas[indice - 1][campo]) posicao = indice + 1;
    return {...linha, posicao};
  });
}

function atualizarSelecaoGrafico() {
  const bairro = estado.bairros.get(estado.selecionado);
  const nestaPagina = estado.linhasPagina.some(linha => linha.codigo_bairro === estado.selecionado);
  ui['selecao-grafico'].textContent = bairro ?
    `Selecionado: ${bairro.nome_bairro}.${nestaPagina ? '' : ' Fora deste resumo.'}` :
    'Selecione uma barra ou escolha um bairro.';
  ui['ranking-bairro'].value = nestaPagina ? estado.selecionado : '';
  ui['explorar-ranking'].disabled = !bairro;
  if (estado.grafico && estado.modo === 'ranking') {
    estado.grafico.data.datasets[0].backgroundColor = estado.linhasPagina.map(linha =>
      linha.codigo_bairro === estado.selecionado ? COR_SELECAO : '#167b73');
    estado.grafico.update('none');
  }
  ui['lista-ranking'].querySelectorAll('button').forEach(botao => {
    const ativo = botao.dataset.codigo === estado.selecionado;
    botao.setAttribute('aria-pressed', String(ativo));
    botao.closest('li').classList.toggle('selected-row', ativo);
  });
}

function renderListaRanking(meta) {
  ui['lista-ranking'].replaceChildren();
  estado.linhasPagina.forEach(linha => {
    const item = elemento('li');
    const posicao = elemento('span', 'rank-position', `${linha.posicao}.`);
    const botao = elemento('button', 'rank-name', linha.nome);
    botao.type = 'button';
    botao.dataset.codigo = linha.codigo_bairro;
    botao.setAttribute('aria-label', `Explorar bairro ${linha.nome}`);
    botao.addEventListener('click', () => { selecionar(linha.codigo_bairro); abrirModo('explorar', true); });
    item.append(posicao, botao, elemento('span', 'rank-value', formatar(linha[meta.campo], meta.unidade)));
    ui['lista-ranking'].append(item);
  });
}

function criarGrafico(meta) {
  const contexto = ui.grafico.getContext('2d');
  contexto.font = '600 12px Segoe UI, sans-serif';
  const espacoValor = Math.ceil(Math.max(...estado.linhasPagina.map(linha => contexto.measureText(formatar(linha[meta.campo], meta.unidade)).width))) + 20;
  ui['chart-inner'].style.height = `${estado.linhasPagina.length * 37 + 55}px`;
  ui.grafico.setAttribute('aria-label', `${meta.rotulo}, ano ${estado.ano}, ${estado.ordem === 'asc' ? 'menores' : 'maiores'} valores. Use o campo abaixo para escolher um bairro.`);
  const valores = {
    id: 'valores',
    afterDatasetsDraw(grafico) {
      const {ctx} = grafico;
      ctx.save();
      ctx.font = '600 12px Segoe UI, sans-serif';
      ctx.fillStyle = '#17352f';
      ctx.textBaseline = 'middle';
      grafico.getDatasetMeta(0).data.forEach((barra, indice) => {
        const texto = formatar(estado.linhasPagina[indice][meta.campo], meta.unidade);
        ctx.fillText(texto, Math.min(barra.x + 8, grafico.width - ctx.measureText(texto).width - 6), barra.y);
      });
      ctx.restore();
    },
  };
  estado.grafico = new Chart(contexto, {
    type: 'bar', plugins: [valores],
    data: {labels: estado.linhasPagina.map(linha => linha.nome), datasets: [{
      label: meta.rotulo, data: estado.linhasPagina.map(linha => linha[meta.campo]),
      backgroundColor: '#167b73', borderRadius: 2, maxBarThickness: 15,
    }]},
    options: {
      indexAxis: 'y', responsive: true, maintainAspectRatio: false, animation: false,
      layout: {padding: {right: espacoValor}},
      plugins: {legend: {display: false}, tooltip: {callbacks: {label: item => formatar(item.parsed.x, meta.unidade)}}},
      scales: {
        x: {beginAtZero: true, suggestedMax: estado.linhasPagina.every(linha => linha[meta.campo] === 0) ? 1 : undefined,
          title: {display: true, text: meta.unidade}, border: {display: false},
          grid: {color: '#e9efeb'}, ticks: {maxTicksLimit: window.innerWidth < 600 ? 3 : 6, color: '#596f65', font: {size: 11}}},
        y: {border: {display: false}, grid: {display: false}, ticks: {autoSkip: false, color: '#17352f', font: {size: 12},
          callback(valor) {
            const nome = this.getLabelForValue(valor), limite = window.innerWidth < 600 ? 17 : 32;
            return nome.length > limite ? `${nome.slice(0, limite - 1)}…` : nome;
          }}},
      },
      onClick(_, itens) { if (itens.length) selecionar(estado.linhasPagina[itens[0].index].codigo_bairro); },
      onHover(evento, itens) { if (evento.native?.target) evento.native.target.style.cursor = itens.length ? 'pointer' : 'default'; },
    },
  });
}

function renderRanking() {
  if (!estado.carregado || estado.modo !== 'ranking') { estado.rankingSujo = true; return; }
  if (!estado.rankingSujo) { atualizarSelecaoGrafico(); return; }
  estado.rankingSujo = false;
  const meta = indicadorAtual();
  const todas = linhasRanking();
  const filtradas = todas.filter(linha => normalizarNome(linha.nome).includes(estado.busca));
  if (typeof Chart === 'undefined') estado.rankingTodos = true;
  const paginas = Math.max(1, Math.ceil(filtradas.length / POR_PAGINA));
  estado.pagina = Math.max(1, Math.min(estado.pagina, paginas));
  const inicio = estado.rankingTodos ? (estado.pagina - 1) * POR_PAGINA : 0;
  estado.linhasPagina = filtradas.slice(inicio, inicio + (estado.rankingTodos ? POR_PAGINA : 6));
  const temDados = estado.linhasPagina.length > 0;
  ui['ranking-resumo'].hidden = estado.rankingTodos || !temDados;
  ui['ranking-completo'].hidden = !estado.rankingTodos || !temDados;
  ui['chart-inner'].hidden = estado.rankingTodos || !temDados;
  ui['ranking-consulta'].hidden = !temDados || estado.rankingTodos;
  ui['ver-todos'].textContent = estado.rankingTodos ? 'Ver resumo de seis bairros' : 'Ver todos os bairros';
  ui['ver-todos'].setAttribute('aria-pressed', String(estado.rankingTodos));
  ui['ver-todos'].disabled = !todas.length || typeof Chart === 'undefined';
  ui['busca-bairro'].disabled = !todas.length;
  ui['limpar-busca'].disabled = !ui['busca-bairro'].value.length;
  ui['pagina-anterior'].disabled = estado.pagina === 1;
  ui['pagina-proxima'].disabled = estado.pagina === paginas;
  ui['pagina-ranking'].textContent = `Página ${estado.pagina} de ${paginas}`;
  const ordem = estado.ordem === 'asc' ? 'Menores valores' : 'Maiores valores';
  ui['titulo-resumo'].textContent = estado.rankingTodos ? `${ordem} · Todos os bairros` : `${ordem} · ${estado.linhasPagina.length} bairros`;
  ui['resumo-pagina'].textContent = temDados ?
    `${inicio + 1}–${inicio + estado.linhasPagina.length} de ${filtradas.length} bairros${estado.busca ? ` · ${todas.length} no total` : ''}` : 'Nenhum bairro disponível nesta consulta';
  ui['msg-grafico'].hidden = temDados && typeof Chart !== 'undefined';
  ui['msg-grafico'].textContent = !todas.length ? 'Nenhum indicador sintético foi importado. O mapa continua disponível para conferência territorial.' :
    !temDados ? 'Nenhum bairro encontrado. Tente outro nome ou limpe a busca.' : 'O gráfico está indisponível. Os mesmos valores podem ser consultados na lista abaixo.';
  if (estado.grafico) { estado.grafico.destroy(); estado.grafico = null; }
  ui['lista-ranking'].replaceChildren();
  if (temDados && estado.rankingTodos) renderListaRanking(meta);
  if (temDados && !estado.rankingTodos) criarGrafico(meta);
  ui['ranking-texto'].textContent = estado.linhasPagina.map(linha => `${linha.posicao}. ${linha.nome}: ${formatar(linha[meta.campo], meta.unidade)}`).join('; ');
  ui['ranking-bairro'].replaceChildren(elemento('option', '', 'Selecione um bairro'));
  ui['ranking-bairro'].firstElementChild.value = '';
  estado.linhasPagina.forEach(linha => {
    const opcao = elemento('option', '', `${linha.nome} · ${formatar(linha[meta.campo], meta.unidade)}`);
    opcao.value = linha.codigo_bairro;
    ui['ranking-bairro'].append(opcao);
  });
  atualizarSelecaoGrafico();
}

function atualizarVisualizacao() {
  const meta = indicadorAtual();
  if (!meta) return;
  estado.escala = criarEscala(linhasOrdenadas().map(linha => linha[meta.campo]));
  ui['indicador-mapa'].textContent = `${meta.rotulo} · ${meta.unidade}`;
  ui['indicador-grafico'].textContent = `${meta.rotulo} · ${meta.unidade} · Indicador compartilhado com o mapa`;
  aplicarEstilos();
  renderLegenda();
  renderDetalhes();
  if (estado.modo === 'comparar') renderComparacao();
  renderRanking();
}

async function carregar(url) {
  const resposta = await fetch(url);
  if (!resposta.ok) throw new Error(`Falha ao consultar ${url}: HTTP ${resposta.status}`);
  return resposta.json();
}

async function iniciar() {
  try {
    const [indicadores, geo, carga] = await Promise.all([
      carregar('/api/indicadores'), carregar('/api/bairros'), carregar('/api/dados'),
    ]);
    if (!indicadores.length) throw new Error('Nenhum indicador disponível.');
    estado.indicadores = indicadores;
    estado.campo = indicadores[0].campo;
    estado.ano = carga.ano_referencia;
    estado.bairros = new Map(geo.features.map(feicao => [String(feicao.properties.codigo_bairro), feicao.properties]));
    estado.dados = new Map(carga.registros.map(linha => [String(linha.codigo_bairro), linha]));
    preencherFiltros();
    preencherBairros();
    ui.dimensao.disabled = false;
    ui.indicador.disabled = false;
    ui['busca-explorar'].disabled = false;
    ui['ano-referencia'].textContent = estado.ano ?? 'Sem dados';
    document.querySelectorAll('[data-ano]').forEach(no => { no.textContent = estado.ano ?? 'Sem dados'; });
    const quantidade = [...estado.dados.keys()].filter(codigo => estado.bairros.has(codigo)).length;
    ui['total-bairros'].textContent = `${quantidade} / ${estado.bairros.size}`;
    ui.status.textContent = `${estado.bairros.size} bairros na base cartográfica · ${quantidade} registros demonstrativos disponíveis. Ano informativo, sem série temporal.`;
    estado.carregado = true;
    iniciarMapa(geo);
    atualizarVisualizacao();
  } catch (erro) {
    ui.status.textContent = 'Não foi possível carregar a consulta. Verifique a conexão e recarregue a página.';
    ui.status.classList.add('error-message');
    ui['msg-grafico'].textContent = 'Ranking indisponível: os dados não puderam ser carregados.';
    ui['mensagem-comparacao'].textContent = 'Comparação indisponível: os dados não puderam ser carregados.';
    ui.mapa.replaceChildren(elemento('p', 'map-loading', 'Mapa indisponível: não foi possível carregar os dados.'));
    ui.legenda.replaceChildren(elemento('p', 'muted', 'Legenda indisponível.'));
    console.error(erro);
  } finally {
    document.getElementById('painel-explorar').setAttribute('aria-busy', 'false');
  }
}

abas.forEach((aba, indice) => {
  aba.addEventListener('click', () => abrirModo(aba.dataset.modo));
  aba.addEventListener('keydown', evento => {
    let proxima;
    if (evento.key === 'ArrowRight') proxima = (indice + 1) % abas.length;
    if (evento.key === 'ArrowLeft') proxima = (indice + abas.length - 1) % abas.length;
    if (evento.key === 'Home') proxima = 0;
    if (evento.key === 'End') proxima = abas.length - 1;
    if (proxima === undefined) return;
    evento.preventDefault();
    abas[proxima].focus();
    abrirModo(abas[proxima].dataset.modo);
  });
});

document.addEventListener('click', evento => {
  const botao = evento.target.closest('[data-abrir]');
  if (botao) abrirModo(botao.dataset.abrir, true);
});
ui['busca-explorar'].addEventListener('input', pesquisarBairros);
ui['busca-explorar'].addEventListener('focus', pesquisarBairros);
ui['busca-explorar'].addEventListener('keydown', evento => {
  if (evento.isComposing) return;
  if (evento.key === 'ArrowDown' || evento.key === 'ArrowUp') {
    evento.preventDefault();
    moverSugestao(evento.key === 'ArrowDown' ? 1 : -1);
  } else if (evento.key === 'Enter' && !ui['resultados-busca-explorar'].hidden && estado.buscaExplorar.resultados.length) {
    evento.preventDefault();
    localizarBairro(estado.buscaExplorar.resultados[Math.max(0, estado.buscaExplorar.ativo)]);
  } else if (evento.key === 'Escape') {
    evento.preventDefault();
    fecharBuscaExplorar();
  } else if (evento.key === 'Tab') fecharBuscaExplorar();
});
// O mousedown também acompanha o clique sintetizado após um toque. Impedir
// apenas esse foco mantém a rolagem por gesto disponível na lista.
ui['sugestoes-bairro'].addEventListener('mousedown', evento => evento.preventDefault());
ui['sugestoes-bairro'].addEventListener('click', evento => {
  const opcao = evento.target.closest('[role="option"]');
  if (opcao) localizarBairro(opcao.dataset.codigo);
});
['pointerdown', 'focusin'].forEach(tipo => document.addEventListener(tipo, evento => {
  if (!ui['busca-explorar-container'].contains(evento.target)) fecharBuscaExplorar();
}));
window.addEventListener('blur', fecharBuscaExplorar);
ui['ver-bairro-mapa'].addEventListener('click', () => {
  localizarBairro(estado.selecionado);
  ui.mapa.focus({preventScroll: true});
  ui.mapa.scrollIntoView({block: 'center', behavior: 'instant'});
});
ui['ver-bairro-indicadores'].addEventListener('click', () => {
  ui['titulo-detalhes'].focus({preventScroll: true});
  ui['titulo-detalhes'].scrollIntoView({block: 'start', behavior: 'instant'});
});
ui.dimensao.addEventListener('change', () => {
  const meta = estado.indicadores.find(item => item.dimensao === ui.dimensao.value);
  if (meta) alterarIndicador(meta.campo);
});
ui.indicador.addEventListener('change', () => alterarIndicador(ui.indicador.value));
ui['comparar-bairro'].addEventListener('click', () => {
  if (!estado.selecionado) return;
  estado.comparacao.a = estado.selecionado;
  if (estado.comparacao.b === estado.selecionado) estado.comparacao.b = '';
  abrirModo('comparar', true);
});
['a', 'b'].forEach(lado => ui[`bairro-${lado}`].addEventListener('change', () => escolherComparacao(lado, ui[`bairro-${lado}`].value)));
ui['trocar-bairros'].addEventListener('click', () => {
  [estado.comparacao.a, estado.comparacao.b] = [estado.comparacao.b, estado.comparacao.a];
  renderComparacao();
});
function atualizarRanking(pagina = estado.pagina) {
  estado.pagina = pagina;
  estado.rankingSujo = true;
  renderRanking();
}
ui['ordem-ranking'].addEventListener('change', () => {
  estado.ordem = ui['ordem-ranking'].value;
  atualizarRanking(1);
});
ui['busca-bairro'].addEventListener('input', () => {
  estado.busca = normalizarNome(ui['busca-bairro'].value);
  atualizarRanking(1);
});
ui['limpar-busca'].addEventListener('click', () => {
  ui['busca-bairro'].value = '';
  estado.busca = '';
  atualizarRanking(1);
  ui['busca-bairro'].focus({preventScroll: true});
});
ui['ver-todos'].addEventListener('click', () => {
  estado.rankingTodos = !estado.rankingTodos;
  atualizarRanking(1);
});
ui['pagina-anterior'].addEventListener('click', () => atualizarRanking(estado.pagina - 1));
ui['pagina-proxima'].addEventListener('click', () => atualizarRanking(estado.pagina + 1));
ui['ranking-bairro'].addEventListener('change', () => { if (ui['ranking-bairro'].value) selecionar(ui['ranking-bairro'].value); });
ui['explorar-ranking'].addEventListener('click', () => { if (estado.selecionado) abrirModo('explorar', true); });
ui.recentralizar.addEventListener('click', recentralizar);
ui['alternar-toque'].addEventListener('click', () => { estado.toqueAtivo = !estado.toqueAtivo; configurarToque(); });
modoToque.addEventListener('change', () => { estado.toqueAtivo = false; configurarToque(); });
iniciar();
