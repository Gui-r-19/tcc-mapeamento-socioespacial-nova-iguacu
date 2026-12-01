// Navegador real e servidor descartável: não lê nem modifica instance/ do projeto.
// Uso: node tests/verificar_administracao.cjs [--publico]
// AUDIT_PYTHON seleciona o Python com requirements.txt instalado.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const {spawn} = require('node:child_process');

const raiz = path.resolve(__dirname, '..');
const destino = path.resolve(process.env.AUDIT_ARTIFACTS || path.join(raiz, 'docs/evidencias_auditoria_atual'));
const python = process.env.AUDIT_PYTHON || path.join(raiz, '.venv/Scripts/python.exe');
const pausa = ms => new Promise(resolve => setTimeout(resolve, ms));
async function esperar(condicao, descricao, limiteMs = 20000) {
  const limite = Date.now() + limiteMs;
  while (Date.now() < limite) {
    if (await condicao()) return;
    await pausa(100);
  }
  throw new Error(`Tempo excedido: ${descricao}`);
}
class Pagina {
  constructor(socket) {
    this.socket = socket;
    this.id = 0;
    this.pendentes = new Map();
    this.erros = [];
    this.carregamentos = 0;
    socket.addEventListener('message', evento => {
      const msg = JSON.parse(evento.data);
      if (msg.id) {
        const p = this.pendentes.get(msg.id);
        if (!p) return;
        this.pendentes.delete(msg.id);
        clearTimeout(p.timer);
        if (msg.error) p.reject(new Error(`CDP: ${msg.error.message}`));
        else p.resolve(msg.result);
      }
      if (msg.method === 'Page.loadEventFired') this.carregamentos++;
      if (msg.method === 'Runtime.exceptionThrown') this.erros.push(msg.params.exceptionDetails.text);
    });
  }
  enviar(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++this.id;
      const timer = setTimeout(() => {this.pendentes.delete(id); reject(new Error(`CDP sem resposta: ${method}`));}, 15000);
      this.pendentes.set(id, {resolve, reject, timer});
      this.socket.send(JSON.stringify({id, method, params}));
    });
  }
  async avaliar(expression) {
    const r = await this.enviar('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
    if (r.exceptionDetails) throw new Error('Falha na avaliação de uma asserção no navegador.');
    return r.result.value;
  }
  async navegar(url) {
    const antes = this.carregamentos;
    await this.enviar('Page.navigate', {url});
    await esperar(() => this.carregamentos > antes, 'documento carregado');
  }
  async submeter(seletor) {
    const antes = this.carregamentos;
    await this.avaliar(`document.querySelector(${JSON.stringify(seletor)}).requestSubmit()`);
    await esperar(() => this.carregamentos > antes, 'formulário enviado');
  }
  async capturar(nome) {
    await this.avaliar('window.scrollTo(0,0);document.activeElement.blur()');
    const {cssContentSize: r} = await this.enviar('Page.getLayoutMetrics');
    const {data} = await this.enviar('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true,
      clip: {x: 0, y: 0, width: r.width, height: r.height, scale: 1}});
    await fs.writeFile(path.join(destino, nome), Buffer.from(data, 'base64'));
  }
}
async function executar(cmd, args, opts) {
  const filho = spawn(cmd, args, {windowsHide: true, stdio: 'inherit', ...opts});
  await new Promise((resolve, reject) => {
    filho.once('error', reject);
    filho.once('exit', codigo => codigo === 0 ? resolve() : reject(new Error(`Subprocesso terminou com código ${codigo}.`)));
  });
}
async function main() {
  await fs.mkdir(destino, {recursive: true});
  const temporario = await fs.mkdtemp(path.join(os.tmpdir(), 'mapeamento-auditoria-'));
  const appIsolada = path.join(temporario, 'aplicacao');
  const perfil = path.join(temporario, 'navegador');
  await fs.mkdir(appIsolada);
  // Uma cópia exata dos fontes evita até a inicialização global de app.py no instance real.
  for (const nome of await fs.readdir(raiz)) {
    if (nome.endsWith('.py')) await fs.copyFile(path.join(raiz, nome), path.join(appIsolada, nome));
  }
  for (const nome of ['templates', 'static', 'dados']) await fs.cp(path.join(raiz, nome), path.join(appIsolada, nome), {recursive: true});
  const senha = crypto.randomBytes(32).toString('hex');
  const ambiente = {...process.env, TCC_DATABASE: path.join(appIsolada, 'instance/auditoria.sqlite'),
    TCC_AUDIT_PASSWORD: senha, PYTHONUTF8: '1'};
  // Credenciais reais herdadas do terminal nunca participam deste servidor.
  delete ambiente.TCC_ADMIN_PASSWORD_HASH;
  delete ambiente.TCC_SECRET_KEY;
  delete ambiente.TCC_COOKIE_SECURE;
  const servidorCodigo = `
import os, secrets
from pathlib import Path
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server
from app import criar_app
from database import consultar_indicadores
from importador import importar_csv
base = Path.cwd()
app = criar_app({'DATABASE': os.environ['TCC_DATABASE'], 'ADMIN_PASSWORD_HASH': generate_password_hash(os.environ.pop('TCC_AUDIT_PASSWORD')), 'SECRET_KEY': secrets.token_hex(32), 'ADMIN_CONFIG_FILE': str(base / 'instance/admin_auditoria.json'), 'ADMIN_UPLOAD_DIR': str(base / 'instance/previas_auditoria')})
csv = (base / 'dados/indicadores_demonstrativos.csv').read_bytes()
_, erros = importar_csv(csv.replace(b',2026,', b',2025,'), app.config['DATABASE'])
assert not erros, erros
servidor = make_server('127.0.0.1', 0, app)
print('AUDIT_PORT=' + str(servidor.server_port), flush=True)
servidor.serve_forever()
`;
  let servidor;
  let navegador;
  let pagina;
  let porta;
  const resultados = [];
  try {
    servidor = spawn(python, ['-u', '-c', servidorCodigo], {cwd: appIsolada, env: ambiente, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']});
    let saida = '';
    let erroServidor = '';
    servidor.stdout.on('data', b => {saida += b.toString(); porta = saida.match(/AUDIT_PORT=(\d+)/)?.[1];});
    servidor.stderr.on('data', b => {erroServidor += b.toString();});
    servidor.once('error', e => {erroServidor += e.message;});
    await esperar(() => {
      if (servidor.exitCode !== null) throw new Error(`Servidor isolado não iniciou: ${erroServidor.slice(-1500)}`);
      return Boolean(porta);
    }, 'servidor Flask isolado');
    const url = `http://127.0.0.1:${porta}`;
    const api = async () => (await fetch(`${url}/api/dados`)).json();
    const anterior = await api();
    assert.equal(anterior.registros.length, 67);
    assert.equal(anterior.ano_referencia, 2025);
    const candidatos = [process.env.CHROME_EXECUTABLE, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome', '/usr/bin/chromium'].filter(Boolean);
    let executavel;
    for (const p of candidatos) {try {await fs.access(p); executavel = p; break;} catch {}}
    if (!executavel) throw new Error('Chrome/Edge indisponível; configure CHROME_EXECUTABLE.');
    navegador = spawn(executavel, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${perfil}`,
      '--no-first-run', '--no-default-browser-check', '--disable-extensions', 'about:blank'], {windowsHide: true, stdio: 'ignore'});
    let portaChrome;
    await esperar(async () => {try {portaChrome = (await fs.readFile(path.join(perfil, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; return Boolean(portaChrome);} catch {return false;}}, 'Chrome iniciado');
    const abas = await (await fetch(`http://127.0.0.1:${portaChrome}/json/list`)).json();
    const socket = new WebSocket(abas.find(a => a.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {socket.addEventListener('open', resolve, {once: true}); socket.addEventListener('error', reject, {once: true});});
    pagina = new Pagina(socket);
    for (const method of ['Runtime.enable', 'Page.enable', 'Network.enable', 'DOM.enable']) await pagina.enviar(method);
    const versao = await pagina.enviar('Browser.getVersion');
    const semOverflow = async () => assert.equal(await pagina.avaliar('document.documentElement.scrollWidth <= innerWidth'), true, 'Página sem transbordamento horizontal');
    async function escolherArquivo(arquivo) {
      const {root} = await pagina.enviar('DOM.getDocument');
      const {nodeId} = await pagina.enviar('DOM.querySelector', {nodeId: root.nodeId, selector: '#arquivo'});
      await pagina.enviar('DOM.setFileInputFiles', {nodeId, files: [arquivo]});
    }
    for (const largura of [360, 1366]) {
      await pagina.enviar('Network.clearBrowserCookies');
      await pagina.enviar('Emulation.setDeviceMetricsOverride', {width: largura, height: largura === 360 ? 844 : 1000, deviceScaleFactor: 1, mobile: false});
      await pagina.navegar(`${url}/admin`);
      assert.equal(await pagina.avaliar('location.pathname'), '/admin/login');
      await semOverflow();
      await pagina.capturar(`${largura}-login.png`);
      await pagina.avaliar("document.getElementById('usuario').value='administrador';document.getElementById('senha').value='credencial_invalida_de_teste'");
      await pagina.submeter('form');
      assert.equal(await pagina.avaliar("document.querySelector('[role=alert]').textContent.includes('inválidos')"), true);
      await pagina.avaliar(`document.getElementById('usuario').value='administrador';document.getElementById('senha').value=${JSON.stringify(senha)}`);
      await pagina.submeter('form');
      assert.equal(await pagina.avaliar('location.pathname'), '/admin');
      await semOverflow();
      await pagina.capturar(`${largura}-painel-administrativo.png`);
      const antes = await api();
      const invalido = path.join(temporario, 'invalido.csv');
      await fs.writeFile(invalido, 'codigo_bairro,ano_referencia\nerrado,2026\n');
      await escolherArquivo(invalido);
      await pagina.submeter('form[action$="/validar"]');
      assert.equal(await pagina.avaliar("document.querySelector('[role=alert]').textContent.includes('não foi aprovado')"), true);
      assert.deepEqual(await api(), antes, 'CSV inválido preserva a base');
      await escolherArquivo(path.join(appIsolada, 'dados/indicadores_demonstrativos.csv'));
      await pagina.submeter('form[action$="/validar"]');
      assert.equal(await pagina.avaliar("document.getElementById('titulo-previa').textContent"), 'Resumo da validação');
      assert.deepEqual(await api(), antes, 'Prévia preserva a base');
      await semOverflow();
      await pagina.capturar(`${largura}-validacao-csv.png`);
      await pagina.submeter('form[action$="/cancelar"]');
      assert.equal(await pagina.avaliar("!document.getElementById('titulo-previa')"), true);
      assert.deepEqual(await api(), antes, 'Cancelamento preserva a base');
      await escolherArquivo(path.join(appIsolada, 'dados/indicadores_demonstrativos.csv'));
      await pagina.submeter('form[action$="/validar"]');
      await pagina.submeter('form[action$="/confirmar"]');
      assert.equal(await pagina.avaliar("document.querySelector('[role=status]').textContent.includes('Importação concluída')"), true);
      const depois = await api();
      assert.equal(depois.ano_referencia, 2026);
      assert.equal(depois.registros.length, 67);
      await pagina.submeter('form[action$="/logout"]');
      assert.equal(await pagina.avaliar('location.pathname'), '/admin/login');
      await pagina.navegar(`${url}/admin`);
      assert.equal(await pagina.avaliar('location.pathname'), '/admin/login');
      await semOverflow();
      assert.equal(pagina.erros.length, 0);
      resultados.push({largura, resultado: 'APROVADO', fluxos: ['acesso sem sessão bloqueado', 'login incorreto', 'login correto', 'CSV inválido rejeitado', 'prévia não altera base', 'cancelamento preserva base', 'confirmação disponibiliza 67 registros/2026', 'logout bloqueia novo acesso'], rolagemHorizontal: false});
      console.log(`${largura}px: administração aprovada no Chrome real.`);
    }
    await fs.writeFile(path.join(destino, 'administracao.json'), JSON.stringify({navegador: versao.product, resultados, errosJavaScript: pagina.erros, isolamento: 'Cópia exata dos fontes, SQLite, prévias, configuração e perfil de navegador temporários; credenciais aleatórias mantidas em memória.'}, null, 2));
    if (process.argv.includes('--publico')) {
      await executar(process.execPath, [path.join(raiz, 'tests/verificar_dashboard.cjs'), url], {env: {...process.env, DASHBOARD_ARTIFACTS: path.join(destino, 'publico')}});
    }
    console.log(`Evidências sanitizadas: ${destino}`);
  } finally {
    if (pagina) {await pagina.enviar('Browser.close').catch(() => {}); pagina.socket.close();}
    if (navegador) {await esperar(() => navegador.exitCode !== null, 'Chrome encerrado', 5000).catch(() => navegador.kill());}
    if (servidor) servidor.kill();
    if (path.dirname(temporario) === os.tmpdir() && path.basename(temporario).startsWith('mapeamento-auditoria-')) {
      await fs.rm(temporario, {recursive: true, force: true, maxRetries: 10, retryDelay: 200}).catch(() => {});
    }
  }
}
main().catch(erro => {console.error(erro.message); process.exitCode = 1;});
