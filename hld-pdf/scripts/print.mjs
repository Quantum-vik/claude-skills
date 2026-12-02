// Drive headless Chromium through the Chrome DevTools Protocol.
// Usage:
//   node print.mjs <input.html> <output.pdf> "<footer>"          print HTML to an A4 PDF with a page-number footer
//   node print.mjs --archify-svg <in.html> <out.svg> [...]       extract the light-theme diagram SVG from archify HTML
//   node print.mjs --mermaid <render.html> <out.json>             run the Mermaid render page, save #out's text
import { spawn } from 'node:child_process';
import { writeFileSync, readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), 'hld-cdp-'));
// port 0: Chromium picks a free port and writes it to DevToolsActivePort; detached: own process group to kill whole
const chrome = spawn('chromium', ['--headless=new', '--disable-gpu', '--no-sandbox', '--remote-debugging-port=0',
  `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore', detached: true });
let chromeError = null;
chrome.on('error', (e) => { chromeError = e; });

function cleanup() {
  try { process.kill(-chrome.pid, 'SIGKILL'); } catch { /* already gone */ }
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
}
// build.py sends SIGTERM on a timeout: take Chromium and its profile down with us
for (const sig of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
  process.on(sig, () => { cleanup(); process.exit(1); });
}

async function pageWs() {
  for (let i = 0; i < 100; i++) {
    if (chromeError) throw new Error(`chromium could not start: ${chromeError.message}`);
    try {
      const port = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0];
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(2000) })).json();
      const page = list.find((t) => t.type === 'page');
      if (page) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(150);
  }
  throw new Error('chromium did not start');
}

// Archify's own "Download SVG" export (fonts embedded, theme variables resolved), captured instead of downloaded,
// then forced to the light theme, cropped to its content and stripped of the viewer's grid background.
const EXTRACT = `(async () => {
  await document.fonts.ready;
  if (!window.Archify || !Archify.exportMenu) return 'ERROR no Archify.exportMenu in this HTML';
  let blob; const make = URL.createObjectURL;
  URL.createObjectURL = (b) => { blob = b; return make(b); };
  HTMLAnchorElement.prototype.click = function () {};
  await Archify.exportMenu.run('svg');
  for (let i = 0; i < 50 && !blob; i++) await new Promise((r) => setTimeout(r, 100));
  if (!blob) return 'ERROR archify SVG export produced nothing';
  const svg = new DOMParser().parseFromString(await blob.text(), 'image/svg+xml').documentElement;
  svg.setAttribute('data-theme', 'light');
  svg.querySelectorAll(':scope > rect[width="100%"]').forEach((r) => r.remove());
  const white = document.createElementNS('http://www.w3.org/2000/svg', 'style');
  white.textContent = 'svg[data-theme="light"] { --bg: #ffffff; }';
  svg.appendChild(white);
  const host = document.createElement('div');
  host.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden';
  host.appendChild(document.importNode(svg, true));
  document.body.appendChild(host);
  const live = host.firstElementChild; let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const el of live.children) {
    if (!el.getBBox || ['defs', 'style', 'title', 'desc'].includes(el.tagName)) continue;
    const b = el.getBBox(); if (!b.width && !b.height) continue;
    x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
  }
  host.remove();
  if (x0 < Infinity) {
    const p = 10, w = x1 - x0 + 2 * p, h = y1 - y0 + 2 * p;
    svg.setAttribute('viewBox', [x0 - p, y0 - p, w, h].map((v) => v.toFixed(1)).join(' '));
    svg.setAttribute('width', w.toFixed(0)); svg.setAttribute('height', h.toFixed(0));
  }
  return new XMLSerializer().serializeToString(svg);
})()`;

let ws;
try {
  ws = new WebSocket(await pageWs());
  await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('DevTools websocket did not open in 10s')), 10000);
    ws.onopen = () => { clearTimeout(t); resolve(); };
    ws.onerror = () => { clearTimeout(t); reject(new Error('DevTools websocket failed to open')); };
  });
  let id = 0; const waiting = new Map(); let loaded = false;
  const dialogs = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    if (m.method === 'Page.loadEventFired') loaded = true;
    if (m.method === 'Page.javascriptDialogOpening') {   // never let alert()/confirm() block the page
      dialogs.push(m.params.message);
      ws.send(JSON.stringify({ id: ++id, method: 'Page.handleJavaScriptDialog', params: { accept: true } }));
    }
  };
  const send = (method, params = {}, ms = 60000) => new Promise((resolve, reject) => {
    const i = ++id;
    const t = setTimeout(() => { waiting.delete(i); reject(new Error(`${method} timed out after ${ms / 1000}s`)); }, ms);
    waiting.set(i, (m) => { clearTimeout(t); resolve(m); });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const open = async (url) => {
    loaded = false;
    await send('Page.navigate', { url });
    for (let i = 0; i < 200 && !loaded; i++) await sleep(100);
    if (!loaded) throw new Error(`page did not finish loading in 20s: ${url}`);
  };
  await send('Page.enable');

  if (process.argv[2] === '--mermaid') {
    await open(pathToFileURL(process.argv[3]).href);
    let out = '';
    for (let i = 0; i < 600 && !out; i++) {
      const r = await send('Runtime.evaluate', { expression: "document.getElementById('out').textContent", returnByValue: true });
      out = r.result?.result?.value || '';
      if (!out) await sleep(100);
    }
    if (!out) throw new Error('Mermaid did not run in 60s (no output). Is the jsdelivr CDN reachable?');
    writeFileSync(process.argv[4], out);
  } else if (process.argv[2] === '--archify-svg') {
    const pairs = process.argv.slice(3);
    for (let i = 0; i < pairs.length; i += 2) {
      dialogs.length = 0;
      await open(pathToFileURL(pairs[i]).href + '?theme=light');
      const res = await send('Runtime.evaluate', { expression: EXTRACT, awaitPromise: true, returnByValue: true });
      const svg = res.result?.result?.value;
      if (typeof svg !== 'string' || svg.startsWith('ERROR')) {
        const why = svg || JSON.stringify(res.result?.exceptionDetails || res.error);
        throw new Error(`${pairs[i]}: ${why}${dialogs.length ? ` (dialog: ${dialogs.join(' | ')})` : ''}`);
      }
      writeFileSync(pairs[i + 1], svg);
    }
  } else {
    const [, , input, output, footerText = ''] = process.argv;
    await open(pathToFileURL(input).href);
    await sleep(800);
    const footer = `<div style="font-family:'Noto Sans',Helvetica,Arial,sans-serif;font-size:7.5px;color:#6a737d;width:100%;padding:0 12mm;display:flex;justify-content:space-between;">
    <span>${esc(footerText)}</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>`;
    const res = await send('Page.printToPDF', {
      paperWidth: 8.27, paperHeight: 11.69, marginTop: 0.5, marginBottom: 0.6, marginLeft: 0.55, marginRight: 0.55,
      printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
      preferCSSPageSize: false,
    }, 120000);
    if (!res.result) throw new Error(JSON.stringify(res.error));
    writeFileSync(output, Buffer.from(res.result.data, 'base64'));
  }
} catch (e) {
  console.error(e.message);
  process.exitCode = 1;
} finally {
  ws?.close();
  cleanup();
}
