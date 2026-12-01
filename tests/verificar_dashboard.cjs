// Verificação em Chrome/Edge headless pelo protocolo de testes do navegador.
// Requer Node 22+; não instala pacotes nem modifica dados da aplicação.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {spawn} = require('node:child_process');

const url = process.argv[2];
if (!url) throw new Error('Uso: node tests/verificar_dashboard.cjs http://127.0.0.1:5000');
const destino = path.resolve(process.env.DASHBOARD_ARTIFACTS || 'docs/evidencias_modos');
const candidatos = [process.env.CHROME_EXECUTABLE,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].filter(Boolean);
const pausa = ms => new Promise(resolve => setTimeout(resolve, ms));

async function esperar(condicao, descricao) {
  const limite = Date.now() + 20000;
  while (Date.now() < limite) {
    if (await condicao()) return;
    await pausa(100);
  }
  throw new Error(`Tempo excedido: ${descricao}`);
}

class Pagina {
  constructor(socket) {
    this.socket = socket;
    this.sequencia = 0;
    this.pendentes = new Map();
    this.erros = [];
    this.carregamentos = 0;
    this.requisicoes = [];
    this.consoleErros = [];
    this.respostaDados = null;
    this.respostaBairros = null;
    socket.addEventListener('message', evento => {
      const mensagem = JSON.parse(evento.data);
      if (mensagem.id) {
        const pedido = this.pendentes.get(mensagem.id);
        if (!pedido) return;
        this.pendentes.delete(mensagem.id);
        clearTimeout(pedido.timer);
        if (mensagem.error) pedido.reject(new Error(JSON.stringify(mensagem.error)));
        else pedido.resolve(mensagem.result);
      }
      if (mensagem.method === 'Runtime.exceptionThrown') {
        this.erros.push(mensagem.params.exceptionDetails);
      }
      if (mensagem.method === 'Page.loadEventFired') this.carregamentos++;
      if (mensagem.method === 'Network.requestWillBeSent') this.requisicoes.push(mensagem.params.request.url);
      if (mensagem.method === 'Runtime.consoleAPICalled' && mensagem.params.type === 'error') this.consoleErros.push(mensagem.params.args);
      if (mensagem.method === 'Fetch.requestPaused') {
        const resposta = mensagem.params.request.url.endsWith('/api/bairros') ? this.respostaBairros : this.respostaDados;
        this.enviar('Fetch.fulfillRequest', {
          requestId: mensagem.params.requestId,
          responseCode: resposta.status,
          responseHeaders: [{name: 'Content-Type', value: 'application/json'}],
          body: Buffer.from(JSON.stringify(resposta.dados)).toString('base64'),
        }).catch(erro => this.erros.push(String(erro)));
      }
    });
  }
  enviar(method, params = {}) {
    const id = ++this.sequencia;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pendentes.delete(id);
        reject(new Error(`Sem resposta: ${method}`));
      }, 15000);
      this.pendentes.set(id, {resolve, reject, timer});
      this.socket.send(JSON.stringify({id, method, params}));
    });
  }
  async avaliar(expression) {
    const resposta = await this.enviar('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
    if (resposta.exceptionDetails) throw new Error(JSON.stringify(resposta.exceptionDetails));
    return resposta.result.value;
  }
  async navegar() {
    const anterior = this.carregamentos;
    await this.enviar('Page.navigate', {url});
    await esperar(() => this.carregamentos > anterior, 'novo documento carregado');
  }
  async abrir() {
    await this.navegar();
    await esperar(() => this.avaliar("typeof estado !== 'undefined' && estado.bairros.size === 67 && !document.getElementById('indicador').disabled"), '67 bairros carregados');
    await esperar(() => this.avaliar("document.getElementById('painel-explorar').getAttribute('aria-busy') === 'false'"), 'consulta renderizada');
  }
  async clicar(seletor) { await this.avaliar(`document.querySelector(${JSON.stringify(seletor)}).click()`); }
  async capturar(nome) {
    const medidas = await this.enviar('Page.getLayoutMetrics');
    const tamanho = medidas.cssContentSize;
    const imagem = await this.enviar('Page.captureScreenshot', {
      format: 'png', captureBeyondViewport: true,
      clip: {x: 0, y: 0, width: tamanho.width, height: tamanho.height, scale: 1},
    });
    await fs.writeFile(path.join(destino, nome), Buffer.from(imagem.data, 'base64'));
  }
}

async function main() {
  let executavel;
  for (const candidato of candidatos) {
    try { await fs.access(candidato); executavel = candidato; break; } catch {}
  }
  if (!executavel) throw new Error('Defina CHROME_EXECUTABLE com o caminho do Chrome ou Edge.');
  const perfil = await fs.mkdtemp(path.join(os.tmpdir(), 'mapeamento-browser-'));
  const navegador = spawn(executavel, ['--headless=new', '--remote-debugging-port=0',
    `--user-data-dir=${perfil}`, '--no-first-run', '--no-default-browser-check',
    '--disable-extensions', 'about:blank'], {windowsHide: true, stdio: 'ignore'});
  let pagina;
  const resultados = [];
  try {
    let porta;
    await esperar(async () => {
      try { porta = (await fs.readFile(path.join(perfil, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; return Boolean(porta); }
      catch { return false; }
    }, 'inicialização do Chrome');
    const abas = await (await fetch(`http://127.0.0.1:${porta}/json/list`)).json();
    const socket = new WebSocket(abas.find(aba => aba.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve, reject) => { socket.addEventListener('open', resolve, {once: true}); socket.addEventListener('error', reject, {once: true}); });
    pagina = new Pagina(socket);
    await pagina.enviar('Runtime.enable');
    await pagina.enviar('Page.enable');
    await pagina.enviar('Network.enable');
    await fs.mkdir(destino, {recursive: true});
    const api = await (await fetch(`${url}/api/dados`)).json();
    assert.equal(api.registros.length, 67, 'O servidor de testes deve conter os 67 registros demonstrativos.');

    const metadados = await (await fetch(`${url}/api/indicadores`)).json();
    const porCodigo = new Map(api.registros.map(linha => [linha.codigo_bairro, linha]));
    async function mudarCampo(campo) {
      const dimensao = metadados.find(item => item.campo === campo).dimensao;
      await pagina.avaliar(`ui.dimensao.value=${JSON.stringify(dimensao)}; ui.dimensao.dispatchEvent(new Event('change',{bubbles:true})); ui.indicador.value=${JSON.stringify(campo)}; ui.indicador.dispatchEvent(new Event('change',{bubbles:true}))`);
    }
    async function semOverflow() {
      assert.equal(await pagina.avaliar('document.documentElement.scrollWidth <= innerWidth'), true, 'Rolagem horizontal da página');
    }
    async function tecla(key) {
      await pagina.enviar('Input.dispatchKeyEvent',{type:'keyDown',key,code:key});
      await pagina.enviar('Input.dispatchKeyEvent',{type:'keyUp',key,code:key});
    }
    async function pesquisar(texto) {
      await pagina.avaliar("ui['busca-explorar'].focus({preventScroll:true});ui['busca-explorar'].value='';ui['busca-explorar'].dispatchEvent(new Event('input',{bubbles:true}))");
      if (texto) await pagina.enviar('Input.insertText',{text:texto});
    }
    async function clicarReal(seletor, toque=false) {
      const ponto=await pagina.avaliar(`(()=>{const r=document.querySelector(${JSON.stringify(seletor)}).getBoundingClientRect();return{x:r.left+r.width/2,y:r.top+r.height/2}})()`);
      if (toque) {
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{...ponto,id:0}]});
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      } else {
        await pagina.enviar('Input.dispatchMouseEvent',{type:'mouseMoved',...ponto});
        await pagina.enviar('Input.dispatchMouseEvent',{type:'mousePressed',...ponto,button:'left',clickCount:1});
        await pagina.enviar('Input.dispatchMouseEvent',{type:'mouseReleased',...ponto,button:'left',clickCount:1});
      }
    }
    const geo = await (await fetch(`${url}/api/bairros`)).json();
    async function verificarBusca(largura) {
      await pagina.avaliar('window.scrollTo(0,0)');
      assert.equal(await pagina.avaliar("ui['busca-explorar'].getAttribute('role')"),'combobox');
      assert.equal(await pagina.avaliar("document.querySelector('label[for=busca-explorar]').textContent"),'Buscar bairro por nome');
      const cabucu=geo.features.find(f=>f.properties.nome_bairro==='Cabuçu').properties;
      for (const termo of ['Cabuçu','abu','Cabucu','CABUCU','cAbUçU']) {
        await pesquisar(termo);
        assert.equal(await pagina.avaliar(`estado.buscaExplorar.resultados.includes(${JSON.stringify(cabucu.codigo_bairro)})`),true,termo);
        assert.equal(await pagina.avaliar("ui['busca-explorar'].getAttribute('aria-expanded')"),'true');
        assert.equal(await pagina.avaliar("[...ui['sugestoes-bairro'].children].every(no=>estado.bairros.has(no.dataset.codigo)&&no.textContent.includes(no.dataset.codigo))"),true);
      }
      const inicial=await pagina.avaliar('estado.selecionado');
      await pesquisar('bairro inexistente xyz');
      assert.equal(await pagina.avaliar("!ui['busca-sem-resultados'].hidden && ui['sugestoes-bairro'].hidden"),true);
      await tecla('Enter');
      assert.equal(await pagina.avaliar('estado.selecionado'),inicial);
      await tecla('Escape');
      assert.equal(await pagina.avaliar("ui['resultados-busca-explorar'].hidden"),true);
      assert.equal(await pagina.avaliar('document.activeElement.id'),'busca-explorar');
      await pesquisar('Cabucu');
      await tecla('Tab');
      assert.equal(await pagina.avaliar("ui['resultados-busca-explorar'].hidden && document.activeElement.id!=='busca-explorar'"),true,'Tab segue para o próximo controle');
      await pesquisar('a');
      const antes=await pagina.avaliar('({y:scrollY,centro:estado.mapa.getCenter()})');
      for(let i=0;i<18;i++) await tecla('ArrowDown');
      assert.equal(await pagina.avaliar("ui['sugestoes-bairro'].scrollTop>0 && ui['sugestoes-bairro'].clientHeight<=280"),true);
      assert.equal(await pagina.avaliar("document.getElementById(ui['busca-explorar'].getAttribute('aria-activedescendant')).getAttribute('aria-selected')"),'true');
      await tecla('ArrowUp');
      assert.equal(await pagina.avaliar('estado.buscaExplorar.ativo'),16);
      assert.deepEqual(await pagina.avaliar('({y:scrollY,centro:estado.mapa.getCenter()})'),antes,'Setas rolam somente as sugestões');
      if (largura<=768) {
        await pagina.avaliar("ui['sugestoes-bairro'].scrollTop=0");
        const r=await pagina.avaliar("ui['sugestoes-bairro'].getBoundingClientRect().toJSON()");
        const ponto={x:r.left+r.width/2,y:r.bottom-25,id:0};
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[ponto]});
        for(let i=1;i<=6;i++) {
          await pagina.enviar('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...ponto,y:ponto.y-i*20}]});
          await pausa(20);
        }
        await pausa(100);
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
        await esperar(()=>pagina.avaliar("ui['sugestoes-bairro'].scrollTop>0"),'rolagem por toque das sugestões');
        assert.equal(await pagina.avaliar('scrollY'),antes.y,'Gesto rola apenas a lista');
      }
      await tecla('Escape');
      assert.equal(await pagina.avaliar('estado.selecionado'),inicial);
      await pesquisar('jardim');
      await pagina.capturar(`${largura}-sugestoes.png`);
      await pesquisar('');
      assert.equal(await pagina.avaliar("ui['resultados-busca-explorar'].hidden"),true);

      for (const tipo of ['Polygon','MultiPolygon']) {
        const bairro=geo.features.find(f=>f.geometry.type===tipo).properties;
        await pesquisar(bairro.nome_bairro);
        const campo=await pagina.avaliar('estado.campo');
        const y=await pagina.avaliar('scrollY');
        if (tipo==='Polygon') await clicarReal(`[role=option][data-codigo="${bairro.codigo_bairro}"]`,largura<=768);
        else {
          // A opção ativa é identificada pelo código, inclusive em nomes repetidos.
          const indice=await pagina.avaliar(`estado.buscaExplorar.resultados.indexOf(${JSON.stringify(bairro.codigo_bairro)})`);
          for(let i=0;i<=indice;i++) await tecla('ArrowDown');
          await tecla('Enter');
        }
        await esperar(()=>pagina.avaliar(`estado.selecionado===${JSON.stringify(bairro.codigo_bairro)}`),`seleção ${tipo}`);
        assert.equal(await pagina.avaliar('scrollY'),y,'Seleção não desloca a página');
        assert.equal(await pagina.avaliar('estado.campo'),campo);
        assert.equal(await pagina.avaliar("ui['busca-explorar'].value"),bairro.nome_bairro);
        assert.equal(await pagina.avaliar("ui['busca-explorar'].getAttribute('aria-expanded')"),'false');
        assert.equal(await pagina.avaliar("ui['busca-explorar'].hasAttribute('aria-activedescendant')"),false);
        assert.equal(await pagina.avaliar("estado.mapa.getZoom()<=15 && estado.mapa.getBounds().contains(estado.feicoes.get(estado.selecionado).getBounds())"),true,`Limites completos: ${tipo}`);
        assert.ok(await pagina.avaliar('estado.mapa.project(estado.mapa.getCenter()).distanceTo(estado.mapa.project(estado.feicoes.get(estado.selecionado).getBounds().getCenter()))<=1.1'));
        assert.equal(await pagina.avaliar("estado.feicoes.get(estado.selecionado).options.color===COR_SELECAO && estado.feicoes.get(estado.selecionado).getElement().getAttribute('aria-pressed')==='true'"),true);
        assert.equal(await pagina.avaliar("ui.detalhes.textContent.includes(estado.selecionado)&&document.querySelectorAll('#detalhes dd').length===8"),true);
        const valores=metadados.map(meta=>{
          const valor=porCodigo.get(bairro.codigo_bairro)[meta.campo];
          return meta.unidade==='R$'?valor.toLocaleString('pt-BR',{style:'currency',currency:'BRL',maximumFractionDigits:2}):valor.toLocaleString('pt-BR',{maximumFractionDigits:2})+(meta.unidade==='%'?'%':'');
        });
        assert.deepEqual(await pagina.avaliar("[...document.querySelectorAll('#detalhes dd')].map(no=>no.textContent)"),valores);
        await pagina.avaliar('void estado.mapa.panBy([90,40],{animate:false})');
        await pesquisar(bairro.nome_bairro);
        await tecla('ArrowUp');
        await tecla('Enter');
        assert.equal(await pagina.avaliar('estado.selecionado'),bairro.codigo_bairro);
        assert.equal(await pagina.avaliar('estado.mapa.getBounds().contains(estado.feicoes.get(estado.selecionado).getBounds())'),true,'Resseleção enquadra novamente');
      }
      const escolhido=await pagina.avaliar('estado.selecionado');
      for(const meta of metadados) {
        await mudarCampo(meta.campo);
        assert.equal(await pagina.avaliar('estado.selecionado'),escolhido);
        assert.equal(await pagina.avaliar("document.querySelector('#detalhes .current-indicator dt').textContent"),meta.rotulo);
        assert.equal(await pagina.avaliar("estado.feicoes.get(estado.selecionado).options.color===COR_SELECAO && estado.feicoes.get(estado.selecionado).options.fillColor===corValor(estado.dados.get(estado.selecionado)[estado.campo],estado.escala)"),true);
        assert.equal(await pagina.avaliar("document.querySelector('.legend-heading').firstChild.textContent"),meta.rotulo);
      }
      await pagina.clicar('#ver-bairro-indicadores');
      assert.equal(await pagina.avaliar('document.activeElement.id'),'titulo-detalhes');
      assert.ok(await pagina.avaliar("ui['titulo-detalhes'].getBoundingClientRect().top>=-1 && ui['titulo-detalhes'].getBoundingClientRect().top<innerHeight"));
      await pagina.clicar('#ver-bairro-mapa');
      assert.equal(await pagina.avaliar('document.activeElement.id'),'mapa');
      assert.ok(await pagina.avaliar('ui.mapa.getBoundingClientRect().top>=-1 && ui.mapa.getBoundingClientRect().bottom<=innerHeight+1'));
      await captura(`${largura}-bairro-localizado.png`);
      // Clique real em outro polígono visível depois de usar a busca.
      await pagina.clicar('#recentralizar');
      await pagina.avaliar("ui.mapa.scrollIntoView({block:'center'})");
      const ponto=await pagina.avaliar(`(()=>{const r=ui.mapa.getBoundingClientRect();for(let y=Math.max(0,r.top)+30;y<Math.min(innerHeight,r.bottom)-30;y+=12)for(let x=r.left+30;x<r.right-30;x+=12){const no=document.elementFromPoint(x,y);if(no?.matches('.leaflet-overlay-pane path[aria-pressed="false"]'))return{x,y,codigo:[...estado.feicoes].find(([,c])=>c.getElement()===no)[0]}}})()`);
      assert.ok(ponto,'Outro bairro visível para clique no mapa');
      const vista=await pagina.avaliar('({y:scrollY,centro:estado.mapa.getCenter()})');
      await pagina.enviar('Input.dispatchMouseEvent',{type:'mousePressed',x:ponto.x,y:ponto.y,button:'left',clickCount:1});
      await pagina.enviar('Input.dispatchMouseEvent',{type:'mouseReleased',x:ponto.x,y:ponto.y,button:'left',clickCount:1});
      assert.equal(await pagina.avaliar('estado.selecionado'),ponto.codigo);
      assert.equal(await pagina.avaliar("ui['busca-explorar'].value===estado.bairros.get(estado.selecionado).nome_bairro"),true);
      assert.deepEqual(await pagina.avaliar('({y:scrollY,centro:estado.mapa.getCenter()})'),vista);
      await pagina.clicar('#aba-comparar');
      assert.equal(await pagina.avaliar("ui['busca-explorar-container'].hidden && !ui['filtros-consulta'].classList.contains('com-busca-bairro')"),true);
      await pagina.clicar('#aba-ranking');
      assert.equal(await pagina.avaliar("ui['busca-explorar-container'].hidden"),true);
      const ranking=await pagina.avaliar('({busca:estado.busca,pagina:estado.pagina,ordem:estado.ordem,todos:estado.rankingTodos,comparacao:estado.comparacao})');
      await pagina.clicar('#aba-explorar');
      await pagina.avaliar('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
      await pagina.avaliar('window.scrollTo(0,0)');
      await pesquisar('Cabucu');
      await tecla('ArrowDown');await tecla('Enter');
      assert.deepEqual(await pagina.avaliar('({busca:estado.busca,pagina:estado.pagina,ordem:estado.ordem,todos:estado.rankingTodos,comparacao:estado.comparacao})'),ranking,'Busca preserva estado dos outros modos');
      await semOverflow();
    }
    async function captura(nome) {
      await pagina.avaliar('window.scrollTo(0,0)');
      await pagina.avaliar('document.activeElement.blur()');
      await pagina.enviar('Input.dispatchMouseEvent', {type:'mouseMoved', x:0, y:0});
      await pagina.capturar(nome);
    }
    function diferencaEsperada(a, b, unidade) {
      const valor = Number((a - b).toFixed(2));
      const opcoes = {maximumFractionDigits:2, signDisplay:'exceptZero'};
      if (unidade === 'R$') return valor.toLocaleString('pt-BR', {...opcoes, style:'currency', currency:'BRL'});
      return `${valor.toLocaleString('pt-BR',opcoes)} ${unidade === '%' ? 'p.p.' : 'unidades'}`;
    }

    for (const largura of [360,390,430,768,1024,1366,1920]) {
      const altura = largura < 800 ? 844 : 1000;
      await pagina.enviar('Emulation.setDeviceMetricsOverride', {width:largura, height:altura, deviceScaleFactor:1, mobile:false});
      await pagina.enviar('Emulation.setTouchEmulationEnabled', {enabled:largura<=768});
      await pagina.abrir();
      await esperar(() => pagina.avaliar('estado.feicoes.size === 67'), '67 polígonos Leaflet');
      const requisicoesAntes = pagina.requisicoes.filter(endereco => endereco.startsWith(`${url}/api/`)).length;
      await pagina.avaliar('void (globalThis.mapaInicial = estado.mapa)');
      assert.equal(await pagina.avaliar('estado.modo'), 'explorar');
      assert.equal(await pagina.avaliar("document.querySelectorAll('.mode-panel:not([hidden])').length"), 1);
      assert.equal(await pagina.avaliar('ui.dimensao.options.length'), 4);
      assert.equal(await pagina.avaliar('ui.indicador.options.length'), 2);
      assert.equal(await pagina.avaliar("ui['total-bairros'].textContent"), '67 / 67');
      assert.equal(await pagina.avaliar("ui['ano-referencia'].textContent"), String(api.ano_referencia));
      assert.equal(await pagina.avaliar('estado.mapa.scrollWheelZoom.enabled()'), false);
      const modoToque = await pagina.avaliar('modoToque.matches');
      assert.equal(await pagina.avaliar('estado.mapa.dragging.enabled()'), !modoToque);
      const medidas = await pagina.avaliar(`(() => {
        const mapa=ui.mapa.getBoundingClientRect(), painel=document.querySelector('.detail-panel').getBoundingClientRect();
        return {mapa:mapa.toJSON(), painel:painel.toJSON(), fim:document.querySelector('.map-panel').getBoundingClientRect().bottom};
      })()`);
      if (largura > 980) assert.ok(medidas.painel.left >= medidas.mapa.right);
      else assert.ok(medidas.painel.top >= medidas.fim);
      if (largura < 600) assert.ok(medidas.mapa.height >= 330 && medidas.mapa.height <= 430);
      await semOverflow();
      await pagina.clicar('.warning summary');
      assert.equal(await pagina.avaliar("document.querySelector('.warning p').textContent.includes('Miguel Couto')"), true);
      await semOverflow();
      await pagina.clicar('.warning summary');

      const visitados=[];
      for (const meta of metadados) {
        await mudarCampo(meta.campo);
        visitados.push(await pagina.avaliar('estado.campo'));
        assert.equal(await pagina.avaliar("document.querySelectorAll('.legend-scale li').length"), 5);
        assert.equal(await pagina.avaliar("[...estado.feicoes].every(([codigo,camada])=>camada.options.fillColor===corValor(estado.dados.get(codigo)[estado.campo],estado.escala))"), true);
        await semOverflow();
      }
      assert.equal(new Set(visitados).size, 8);
      await verificarBusca(largura);
      await mudarCampo('cobertura_aps');
      await pagina.avaliar("window.scrollTo(0,150); document.querySelector('.leaflet-overlay-pane path').focus({preventScroll:true})");
      const antes=await pagina.avaliar('({y:scrollY, centro:estado.mapa.getCenter()})');
      await pagina.enviar('Input.dispatchKeyEvent', {type:'keyDown', key:'Enter', code:'Enter', windowsVirtualKeyCode:13});
      await pagina.enviar('Input.dispatchKeyEvent', {type:'keyUp', key:'Enter', code:'Enter', windowsVirtualKeyCode:13});
      const selecionado=await pagina.avaliar('estado.selecionado');
      assert.ok(porCodigo.has(selecionado));
      assert.equal(await pagina.avaliar("document.querySelectorAll('#detalhes dd').length"),8);
      assert.equal(await pagina.avaliar("document.querySelectorAll('#detalhes .dimension').length"),4);
      assert.equal(await pagina.avaliar("document.querySelectorAll('#detalhes .current-indicator').length"),1);
      assert.deepEqual(await pagina.avaliar('({y:scrollY, centro:estado.mapa.getCenter()})'),antes);
      await esperar(()=>pagina.avaliar("[...document.querySelectorAll('.leaflet-tile')].every(tile=>tile.complete)"),'tiles do mapa');
      await captura(`${largura}-explorar.png`);

      await pagina.clicar('#comparar-bairro');
      await pagina.avaliar('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
      assert.equal(await pagina.avaliar('estado.modo'),'comparar');
      assert.equal(await pagina.avaliar('document.activeElement.id'),'titulo-comparar');
      assert.equal(await pagina.avaliar("document.getElementById('titulo-comparar').getBoundingClientRect().top>=-1"),true);
      assert.equal(await pagina.avaliar('estado.comparacao.a'),selecionado);
      assert.equal(await pagina.avaliar("ui['bairro-b'].options.length"),68);
      assert.equal(await pagina.avaliar(`ui['bairro-b'].querySelector('option[value="${selecionado}"]').disabled`),true);
      const segundo=api.registros.find(linha=>linha.codigo_bairro!==selecionado).codigo_bairro;
      await pagina.avaliar(`ui['bairro-b'].value=${JSON.stringify(segundo)}; ui['bairro-b'].dispatchEvent(new Event('change',{bubbles:true}))`);
      assert.equal(await pagina.avaliar("document.querySelectorAll('.comparison-row').length"),8);
      assert.equal(await pagina.avaliar("document.querySelectorAll('#tabela-comparacao tbody').length"),4);
      const diferencas=await pagina.avaliar("[...document.querySelectorAll('.difference-cell > span:last-child')].map(no=>no.textContent)");
      assert.deepEqual(diferencas,metadados.map(meta=>diferencaEsperada(porCodigo.get(selecionado)[meta.campo],porCodigo.get(segundo)[meta.campo],meta.unidade)));
      await semOverflow();
      await captura(`${largura}-comparar.png`);
      await pagina.avaliar(`ui['bairro-b'].value=${JSON.stringify(selecionado)}; ui['bairro-b'].dispatchEvent(new Event('change',{bubbles:true}))`);
      assert.equal(await pagina.avaliar('estado.comparacao.b'),segundo);
      assert.equal(await pagina.avaliar("ui['mensagem-comparacao'].textContent.includes('dois bairros diferentes')"),true);
      await pagina.clicar('#trocar-bairros');
      assert.deepEqual(await pagina.avaliar('estado.comparacao'),{a:segundo,b:selecionado});
      const invertidas=await pagina.avaliar("[...document.querySelectorAll('.difference-cell > span:last-child')].map(no=>no.textContent)");
      assert.deepEqual(invertidas,metadados.map(meta=>diferencaEsperada(porCodigo.get(segundo)[meta.campo],porCodigo.get(selecionado)[meta.campo],meta.unidade)));

      // Abas: uma única parada de Tab, setas e Home/End com ativação automática.
      await pagina.avaliar("document.getElementById('aba-comparar').focus({preventScroll:true})");
      await pagina.enviar('Input.dispatchKeyEvent',{type:'keyDown',key:'ArrowRight',code:'ArrowRight',windowsVirtualKeyCode:39});
      await pagina.enviar('Input.dispatchKeyEvent',{type:'keyUp',key:'ArrowRight',code:'ArrowRight',windowsVirtualKeyCode:39});
      assert.equal(await pagina.avaliar('estado.modo'),'ranking');
      assert.equal(await pagina.avaliar('document.activeElement.id'),'aba-ranking');
      for(const [tecla,modoEsperado] of [['Home','explorar'],['End','ranking'],['ArrowLeft','comparar'],['ArrowRight','ranking']]) {
        await pagina.enviar('Input.dispatchKeyEvent',{type:'keyDown',key:tecla,code:tecla});
        await pagina.enviar('Input.dispatchKeyEvent',{type:'keyUp',key:tecla,code:tecla});
        assert.equal(await pagina.avaliar('estado.modo'),modoEsperado);
        assert.equal(await pagina.avaliar('document.activeElement.id'),`aba-${modoEsperado}`);
      }
      assert.equal(await pagina.avaliar("document.querySelectorAll('[role=tab][tabindex=" + '"0"' + "]').length"),1);
      await esperar(()=>pagina.avaliar('Boolean(estado.grafico)'),'ranking resumido');
      assert.equal(await pagina.avaliar('estado.linhasPagina.length'),6);
      assert.equal(await pagina.avaliar("ui['ranking-completo'].hidden"),true);
      assert.ok(await pagina.avaliar("ui['chart-inner'].getBoundingClientRect().height <= 300"));
      assert.equal(await pagina.avaliar('estado.grafico.data.datasets[0].maxBarThickness'),15);
      await semOverflow();
      await captura(`${largura}-ranking.png`);
      for(const meta of metadados) {
        await mudarCampo(meta.campo);
        assert.equal(await pagina.avaliar('estado.grafico.data.datasets[0].data.length'),6);
        assert.equal(await pagina.avaliar('estado.grafico.data.datasets[0].label'),meta.rotulo);
        assert.equal(await pagina.avaliar("ui['ranking-texto'].textContent.includes('R$')"),meta.unidade==='R$');
        await semOverflow();
      }
      await mudarCampo('cobertura_aps');
      for(const ordem of ['asc','desc']) {
        await pagina.avaliar(`ui['ordem-ranking'].value='${ordem}';ui['ordem-ranking'].dispatchEvent(new Event('change',{bubbles:true}))`);
        const valores=await pagina.avaliar('estado.grafico.data.datasets[0].data');
        assert.ok(valores.every((v,i)=>!i||(ordem==='asc'?valores[i-1]<=v:valores[i-1]>=v)));
      }
      await pagina.avaliar('void (globalThis.graficoInicial = estado.grafico)');
      await pagina.clicar('#aba-comparar');
      assert.deepEqual(await pagina.avaliar('estado.comparacao'),{a:segundo,b:selecionado});
      await pagina.clicar('#aba-ranking');
      assert.equal(await pagina.avaliar('estado.grafico===globalThis.graficoInicial'),true,'Reutiliza Chart.js entre modos');
      // Clique real numa barra e ação explícita para abrir o mapa.
      await pagina.avaliar("ui['chart-inner'].scrollIntoView({block:'center'})");
      const barra=await pagina.avaliar(`(()=>{const p=estado.grafico.getDatasetMeta(0).data[2].getCenterPoint(),r=ui.grafico.getBoundingClientRect();return{x:r.left+p.x,y:r.top+p.y,codigo:estado.linhasPagina[2].codigo_bairro}})()`);
      await pagina.enviar('Input.dispatchMouseEvent',{type:'mousePressed',x:barra.x,y:barra.y,button:'left',clickCount:1});
      await pagina.enviar('Input.dispatchMouseEvent',{type:'mouseReleased',x:barra.x,y:barra.y,button:'left',clickCount:1});
      await esperar(()=>pagina.avaliar(`estado.selecionado===${JSON.stringify(barra.codigo)}`),'seleção no ranking');
      await pagina.clicar('#explorar-ranking');
      assert.equal(await pagina.avaliar('estado.modo'),'explorar');
      await pagina.avaliar('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
      await esperar(()=>pagina.avaliar('estado.mapa.getSize().x>0'),'mapa visível ao retornar');
      assert.equal(await pagina.avaliar('estado.mapa===globalThis.mapaInicial'),true);
      assert.equal(await pagina.avaliar('estado.feicoes.size'),67);
      // Leaflet arredonda a origem projetada ao pixel ao restaurar a vista.
      const deslocamento=await pagina.avaliar(`estado.mapa.project(estado.mapa.getCenter()).distanceTo(estado.mapa.project(${JSON.stringify(antes.centro)}))`);
      assert.ok(deslocamento<=1.1, `Enquadramento deslocado em ${deslocamento} pixels`);

      await pagina.clicar('#aba-ranking');
      await pagina.clicar('#ver-todos');
      assert.equal(await pagina.avaliar("ui['ranking-resumo'].hidden && !ui['ranking-completo'].hidden"),true);
      const codigos=[];
      for(let i=1;i<=6;i++){
        codigos.push(...await pagina.avaliar('estado.linhasPagina.map(linha=>linha.codigo_bairro)'));
        assert.equal(await pagina.avaliar("ui['lista-ranking'].children.length"),i===6?7:12);
        if(i<6) await pagina.clicar('#pagina-proxima');
      }
      assert.equal(codigos.length,67);
      assert.equal(new Set(codigos).size,67);
      assert.equal(await pagina.avaliar("ui['pagina-proxima'].disabled"),true);
      await pagina.clicar('#pagina-anterior');
      assert.equal(await pagina.avaliar('estado.pagina'),5);
      await pagina.clicar('#aba-comparar');
      await pagina.clicar('#aba-ranking');
      assert.equal(await pagina.avaliar('estado.pagina'),5);
      assert.equal(await pagina.avaliar('estado.rankingTodos'),true);
      await pagina.avaliar("ui['ordem-ranking'].value='asc';ui['ordem-ranking'].dispatchEvent(new Event('change',{bubbles:true}))");
      const crescentes=[];
      for(let i=1;i<=6;i++) {
        crescentes.push(...await pagina.avaliar('estado.linhasPagina.map(linha=>linha[estado.campo])'));
        if(i<6) await pagina.clicar('#pagina-proxima');
      }
      assert.equal(crescentes.length,67);
      assert.ok(crescentes.every((valor,i)=>!i||crescentes[i-1]<=valor));
      await mudarCampo('quantidade_ubs');
      const empates=await pagina.avaliar('linhasRanking().map(linha=>({v:linha.quantidade_ubs,p:linha.posicao,nome:linha.nome}))');
      assert.ok(empates.some((linha,i)=>i&&linha.v===empates[i-1].v));
      empates.forEach((linha,i)=>assert.equal(linha.p,empates.findIndex(outra=>outra.v===linha.v)+1));
      await pagina.avaliar("ui['busca-bairro'].value='jardim';ui['busca-bairro'].dispatchEvent(new Event('input',{bubbles:true}))");
      assert.equal(await pagina.avaliar("estado.linhasPagina.length>0&&estado.linhasPagina.every(linha=>normalizarNome(linha.nome).includes('jardim'))"),true);
      await pagina.avaliar("ui['busca-bairro'].value='inexistente xyz';ui['busca-bairro'].dispatchEvent(new Event('input',{bubbles:true}))");
      assert.equal(await pagina.avaliar("!ui['msg-grafico'].hidden && ui['ranking-resumo'].hidden && ui['ranking-completo'].hidden"),true);
      await pagina.clicar('#limpar-busca');
      await pagina.avaliar("(()=>{const bairro=[...estado.bairros.values()].find(b=>/[À-ÿ]/.test(b.nome_bairro));ui['busca-bairro'].value=normalizarNome(bairro.nome_bairro).toUpperCase();ui['busca-bairro'].dispatchEvent(new Event('input',{bubbles:true}))})()");
      assert.ok(await pagina.avaliar('estado.linhasPagina.length>0'));
      await pagina.clicar('#limpar-busca');
      await semOverflow();
      await pagina.clicar('#lista-ranking button');
      assert.equal(await pagina.avaliar('estado.modo'),'explorar');
      assert.equal(await pagina.avaliar('estado.campo'),'quantidade_ubs');
      assert.equal(await pagina.avaliar('estado.mapa===globalThis.mapaInicial'),true);
      assert.equal(pagina.requisicoes.filter(endereco=>endereco.startsWith(`${url}/api/`)).length,requisicoesAntes,'Alternar modos não refaz consultas');

      if(modoToque){
        await pagina.clicar('#alternar-toque');
        assert.equal(await pagina.avaliar('estado.mapa.dragging.enabled()&&estado.mapa.touchZoom.enabled()'),true);
        await pagina.clicar('#alternar-toque');
        assert.equal(await pagina.avaliar("!estado.mapa.dragging.enabled()&&getComputedStyle(ui.mapa).touchAction==='pan-y'"),true);
      }
      await pagina.avaliar('void estado.mapa.panBy([80,30],{animate:false})');
      await pagina.clicar('#recentralizar');
      assert.equal(await pagina.avaliar('estado.mapa.getBounds().contains(estado.camada.getBounds())'),true);
      await pagina.avaliar("ui.mapa.scrollIntoView({block:'center'})");
      const roda=await pagina.avaliar('({y:scrollY,zoom:estado.mapa.getZoom(),caixa:ui.mapa.getBoundingClientRect().toJSON()})');
      const sentido=roda.y>0?-160:160;
      await pagina.enviar('Input.dispatchMouseEvent',{type:'mouseWheel',x:roda.caixa.left+roda.caixa.width/2,y:roda.caixa.top+roda.caixa.height/2,deltaX:0,deltaY:sentido});
      await esperar(()=>pagina.avaliar(`scrollY${sentido<0?'<':'>'}${roda.y}`),'rolagem natural sobre o mapa');
      assert.equal(await pagina.avaliar('estado.mapa.getZoom()'),roda.zoom);
      if(modoToque){
        await pagina.avaliar("ui.mapa.scrollIntoView({block:'center'})");
        const gesto=await pagina.avaliar('({y:scrollY,centro:estado.mapa.getCenter(),caixa:ui.mapa.getBoundingClientRect().toJSON()})');
        const ponto={x:gesto.caixa.left+gesto.caixa.width/2,y:gesto.caixa.top+gesto.caixa.height/2,id:0};
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[ponto]});
        for(let passo=1;passo<=8;passo++){
          await pagina.enviar('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{...ponto,y:ponto.y-passo*15}]});
          await pausa(20);
        }
        await pagina.enviar('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
        await esperar(()=>pagina.avaliar(`scrollY>${gesto.y}`),'rolagem por toque');
        assert.deepEqual(await pagina.avaliar('estado.mapa.getCenter()'),gesto.centro);
      }
      await semOverflow();
      assert.equal(pagina.erros.length,0,JSON.stringify(pagina.erros));
      assert.equal(pagina.consoleErros.length,0,JSON.stringify(pagina.consoleErros));
      resultados.push({largura,resultado:'aprovado',busca:'mouse, teclado, toque em até 768px, Polygon e MultiPolygon',modos:3,bairros:67,indicadores:8,resumo:6,paginas:6,rolagemHorizontal:false});
      console.log(`${largura}px: aprovado; busca integrada, geometrias, três modos, comparação, ranking, teclado e rolagem.`);
    }

    assert.equal(await pagina.avaliar('criarEscala([50,50]).cores.length'),1);
    assert.equal(await pagina.avaliar('criarEscala([])'),null);
    assert.deepEqual(await pagina.avaliar('[0,19.99,20,40,60,80,100].map(valor=>corValor(valor,criarEscala([0,100])))'),['#dceee3','#dceee3','#b2d5bd','#73af96','#358571','#0e5b4f','#0e5b4f']);
    // Nomes duplicados e geometria minúscula são respostas isoladas no navegador.
    // Os arquivos territoriais e os dados do servidor não são modificados.
    const geoDuplicado=structuredClone(geo);
    geoDuplicado.features[0].properties.nome_bairro='Bairro de teste';
    geoDuplicado.features[1].properties.nome_bairro='Bairro de teste';
    const centro=geo.features[0].geometry.coordinates[0][0];
    const [x,y]=centro;
    geoDuplicado.features[0].geometry={type:'Polygon',coordinates:[[[x,y],[x+.00001,y],[x+.00001,y+.00001],[x,y+.00001],[x,y]]]};
    pagina.respostaBairros={status:200,dados:geoDuplicado};
    await pagina.enviar('Fetch.enable',{patterns:[{urlPattern:'*/api/bairros',requestStage:'Request'}]});
    await pagina.abrir();
    await pesquisar('BAIRRO DE TESTE');
    assert.equal(await pagina.avaliar('estado.buscaExplorar.resultados.length'),2);
    assert.equal(await pagina.avaliar("new Set([...ui['sugestoes-bairro'].children].map(no=>no.querySelector('small').textContent)).size"),2);
    const duplicados=await pagina.avaliar('estado.buscaExplorar.resultados');
    for(let i=0;i<duplicados.length;i++) {
      await pesquisar('Bairro de teste');
      for(let j=0;j<=i;j++) await tecla('ArrowDown');
      await tecla('Enter');
      assert.equal(await pagina.avaliar('estado.selecionado'),duplicados[i]);
      assert.equal(await pagina.avaliar('ui.detalhes.textContent.includes(estado.selecionado)'),true);
      if (duplicados[i]===geoDuplicado.features[0].properties.codigo_bairro) assert.equal(await pagina.avaliar('estado.mapa.getZoom()'),15,'Limite de aproximação em geometria pequena');
    }
    await pagina.enviar('Fetch.disable');
    pagina.respostaBairros=null;
    const ausente = api.registros[0].codigo_bairro;
    pagina.respostaDados={status:200,dados:{...api,registros:api.registros.filter(linha=>linha.codigo_bairro!==ausente)}};
    await pagina.enviar('Fetch.enable',{patterns:[{urlPattern:'*/api/dados',requestStage:'Request'}]});
    await pagina.abrir();
    assert.equal(await pagina.avaliar("ui['total-bairros'].textContent"),'66 / 67');
    await pagina.avaliar(`selecionar(${JSON.stringify(ausente)})`);
    assert.equal(await pagina.avaliar("ui.detalhes.textContent.includes('Não há indicadores disponíveis')"),true);
    assert.equal(await pagina.avaliar(`estado.feicoes.get(${JSON.stringify(ausente)}).options.fillColor`),'#dce4e0');
    await pagina.clicar('#aba-ranking');
    assert.equal(await pagina.avaliar('linhasRanking().length'),66,'Ranking exclui o registro ausente');
    pagina.respostaDados={status:200,dados:{...api,registros:api.registros.map(linha=>({...linha,cobertura_aps:50}))}};
    await pagina.enviar('Fetch.enable',{patterns:[{urlPattern:'*/api/dados',requestStage:'Request'}]});
    await pagina.abrir();
    assert.equal(await pagina.avaliar("document.querySelectorAll('.legend-scale li').length"),1);
    assert.equal(await pagina.avaliar('new Set([...estado.feicoes.values()].map(camada=>camada.options.fillColor)).size'),1);
    pagina.respostaDados={status:200,dados:{ano_referencia:null,registros:[],sinteticos:true}};
    await pagina.abrir();
    assert.equal(await pagina.avaliar("ui['total-bairros'].textContent"),'0 / 67');
    await pesquisar('Cabucu');
    await tecla('ArrowDown');await tecla('Enter');
    assert.equal(await pagina.avaliar("ui.detalhes.textContent.includes('Não há indicadores disponíveis') && estado.mapa.getBounds().contains(estado.feicoes.get(estado.selecionado).getBounds())"),true,'Busca territorial funciona sem indicadores');
    await pagina.clicar('#aba-ranking');
    assert.equal(await pagina.avaliar("ui['chart-inner'].hidden && ui['busca-bairro'].disabled"),true);
    await pagina.clicar('#aba-comparar');
    await pagina.avaliar("ui['bairro-a'].selectedIndex=1;ui['bairro-a'].dispatchEvent(new Event('change',{bubbles:true}));ui['bairro-b'].selectedIndex=2;ui['bairro-b'].dispatchEvent(new Event('change',{bubbles:true}))");
    assert.equal(await pagina.avaliar("[...document.querySelectorAll('.comparison-row td strong')].every(no=>no.textContent==='—')"),true);
    pagina.respostaDados={status:503,dados:{erro:'falha simulada'}};
    await pagina.navegar();
    await esperar(()=>pagina.avaliar("typeof ui!=='undefined'&&ui.status.classList.contains('error-message')"),'erro da API');
    assert.equal(await pagina.avaliar("ui['busca-explorar'].disabled"),true);
    await pagina.enviar('Fetch.disable');
    await pagina.enviar('Network.setBlockedURLs',{urls:['*chart.umd.min.js*']});
    await pagina.abrir();
    await pagina.clicar('#aba-ranking');
    assert.equal(await pagina.avaliar("!ui['ranking-completo'].hidden && ui['lista-ranking'].children.length===12"),true);
    await pagina.enviar('Network.setBlockedURLs',{urls:['*leaflet.js*']});
    await pagina.abrir();
    assert.equal(await pagina.avaliar('estado.mapa===null'),true);
    await pesquisar('Cabucu');
    await tecla('ArrowDown');await tecla('Enter');
    assert.equal(await pagina.avaliar("ui.detalhes.textContent.includes('Cabuçu') && document.querySelectorAll('#detalhes dd').length===8 && ui['ver-bairro-mapa'].disabled && !ui['ver-bairro-indicadores'].disabled"),true,'Busca mantém o painel disponível sem Leaflet');
    await pagina.clicar('#aba-ranking');
    assert.equal(await pagina.avaliar('estado.linhasPagina.length'),6);
    assert.equal(pagina.erros.length,0,JSON.stringify(pagina.erros));
    assert.equal(pagina.consoleErros.length,1,'Apenas a falha simulada de API deve gerar console.error');
    console.log('Cenários adicionais: nomes duplicados, limite de zoom, registro ausente, escala homogênea, base vazia, API indisponível e falhas de CDN aprovados.');
    await fs.writeFile(path.join(destino,'resultados.json'),JSON.stringify({url,resultados,errosJavaScript:pagina.erros,consoleErrosEsperados:pagina.consoleErros.length},null,2));
    console.log(`Evidências: ${destino}`);
  } catch (erro) {
    if (pagina) {
      await pagina.capturar('falha.png').catch(() => {});
      console.error('Estado da página:', await pagina.avaliar('document.body.innerText').catch(() => 'indisponível'));
      console.error('Erros JavaScript:', JSON.stringify(pagina.erros));
    }
    throw erro;
  } finally {
    if (pagina) {
      await pagina.enviar('Browser.close').catch(() => {});
      pagina.socket.close();
    } else navegador.kill();
    await esperar(async () => navegador.exitCode !== null, 'encerramento do Chrome').catch(() => navegador.kill());
    // Somente o perfil descartável criado por este teste pode ser removido.
    if (path.dirname(perfil) === os.tmpdir() && path.basename(perfil).startsWith('mapeamento-browser-')) {
      await fs.rm(perfil, {recursive: true, force: true, maxRetries: 10, retryDelay: 200}).catch(() => {});
    }
  }
}
main().catch(erro => { console.error(erro); process.exitCode = 1; });
