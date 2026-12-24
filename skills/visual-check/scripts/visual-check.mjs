#!/usr/bin/env node
const HELP = `Open pages in a clean browser, wait until they are still, look for defects that can be measured, take full-page pictures.

  node visual-check.mjs shoot --out after http://localhost:3000/ http://localhost:3000/orders
  node visual-check.mjs shoot --out after --sizes 1360x900,390x844 --schemes light,dark --media screen,print page.html
  node visual-check.mjs compare before after --out differences
  node visual-check.mjs pieces after/report-1360.png --out pieces      a long picture in parts that can be read

shoot options
  --sizes LIST      default 1360x900,390x844; below 768 wide the page is opened as on a phone
  --schemes LIST    light,dark (default light)      --media LIST   screen,print: print adds one A4 picture and the PDF
  --ready JS        wait until this expression is true, e.g. "window.appReady"
  --press KEYS      real key presses before the picture, e.g. Tab,Tab,Enter
  --run JS          run this before the picture, e.g. "document.querySelector('#menu').click()"
  --hide CSS        make these elements invisible (a clock, a map): reported, never silent
  --fixed           same date (2026-01-15 10:00 UTC) and same random numbers at every run, for comparisons
  --reduced-motion  as a user who asked for less motion
  --timeout SECONDS for each page, default 30                   --no-sandbox   when the browser says it has no usable sandbox
  --browser PATH    default: CHROME_PATH, installed Chrome, Edge or Chromium, then Playwright's copy

STOP: a defect, or a picture that is missing. check: look at it, it may be intended. A page that moves by itself is
noted: comparing it proves nothing. The report never says that a page looks right: open every picture.
compare matches pictures by name, names the text that appeared or went away, shows which rows changed, also when others moved, and writes both versions side by side.
A picture takes 2 to 5 seconds, more on a busy computer. Needs Node 22.2 or later, no packages. Exit: 0 nothing to settle, 1 something found or different, 2 not checked.`;

import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { pathToFileURL } from 'node:url';

class NotChecked extends Error {}
let found = 0;
const settle = (level, text) => { found += 1; console.log(`${level.padEnd(5)} ${text}`); };
const note = text => console.log(`note  ${text}`);
const sleep = ms => new Promise(done => setTimeout(done, ms));
const limit = ms => new Promise(done => setTimeout(done, ms).unref()); // never keeps the program open
const short = (text, size = 140) => String(text).replace(/\s+/g, ' ').trim().slice(0, size);

// ---------------------------------------------------------------- browser

function findBrowser(given) {
  const home = os.homedir(), env = process.env, list = [given, env.CHROME_PATH];
  if (given && !fs.existsSync(given)) throw new NotChecked(`no browser at ${given}`);
  if (process.platform === 'win32') {
    for (const root of [env.PROGRAMFILES, env['PROGRAMFILES(X86)'], env.LOCALAPPDATA])
      if (root) list.push(path.join(root, 'Google/Chrome/Application/chrome.exe'), path.join(root, 'Microsoft/Edge/Application/msedge.exe'));
  } else if (process.platform === 'darwin') {
    for (const name of ['Google Chrome', 'Microsoft Edge', 'Chromium']) list.push(`/Applications/${name}.app/Contents/MacOS/${name}`);
  } else {
    for (const folder of (env.PATH || '').split(':').filter(f => !f.startsWith('/mnt/')))
      for (const name of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge']) list.push(path.join(folder, name));
  }
  const cache = env.PLAYWRIGHT_BROWSERS_PATH || (process.platform === 'win32' ? path.join(env.LOCALAPPDATA || home, 'ms-playwright')
    : path.join(home, process.platform === 'darwin' ? 'Library/Caches/ms-playwright' : '.cache/ms-playwright'));
  if (fs.existsSync(cache)) {
    const versions = fs.readdirSync(cache).filter(n => /^chromium-\d+$/.test(n)).sort((a, b) => b.slice(9) - a.slice(9));
    for (const version of versions)
      for (const inside of ['chrome-linux64/chrome', 'chrome-linux/chrome', 'chrome-win64/chrome.exe', 'chrome-win/chrome.exe',
        'chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing', 'chrome-mac/Chromium.app/Contents/MacOS/Chromium'])
        list.push(path.join(cache, version, inside));
  }
  const program = list.find(p => p && fs.existsSync(p));
  if (!program) throw new NotChecked('no Chrome, Edge or Chromium found: give --browser PATH');
  return program;
}

class Browser {
  static async open(options) {
    const me = new Browser(), program = findBrowser(options.browser);
    me.profile = fs.mkdtempSync(path.join(os.tmpdir(), 'visual-check-'));
    const flags = ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${me.profile}`, '--no-first-run', '--no-default-browser-check',
      '--hide-scrollbars', '--mute-audio', '--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none', '--disable-extensions',
      '--disable-background-networking', '--disable-component-update', '--disable-sync'];
    if (options['no-sandbox']) flags.push('--no-sandbox');
    me.process = spawn(program, [...flags, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'], windowsHide: true });
    // Only the browser started here is ever closed, also when this program is interrupted.
    me.stop = () => {
      if (me.process.exitCode === null && me.process.pid) {
        if (process.platform === 'win32') spawnSync('taskkill', ['/F', '/T', '/PID', String(me.process.pid)], { stdio: 'ignore' });
        else me.process.kill('SIGKILL');
      }
    };
    process.once('exit', () => { me.stop(); try { fs.rmSync(me.profile, { recursive: true, force: true, maxRetries: 3 }); } catch {} });
    for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => process.exit(2));
    let text = '';
    const address = await new Promise((done, fail) => {
      const timer = setTimeout(() => fail(new NotChecked(`the browser did not start in a minute: ${short(text, 300)}`)), 60000);
      me.process.on('error', error => fail(new NotChecked(`cannot start ${program}: ${error.message}`)));
      me.process.on('exit', () => fail(new NotChecked(/sandbox/i.test(text)
        ? 'the browser has no usable sandbox: for your own pages repeat with --no-sandbox' : `the browser closed at once: ${short(text, 300)}`)));
      me.process.stderr.on('data', data => {
        text += data;
        const line = /DevTools listening on (ws:\S+)/.exec(text);
        if (line) { clearTimeout(timer); done(line[1]); }
      });
    }).catch(async error => { await me.close(); throw error; });
    me.socket = new WebSocket(address);
    me.waiting = new Map(); me.listeners = new Map(); me.number = 0;
    await new Promise((done, fail) => { me.socket.onopen = done; me.socket.onerror = () => fail(new NotChecked('cannot talk to the browser')); });
    me.socket.onmessage = event => {
      const message = JSON.parse(event.data);
      if (message.id) {
        const [done, fail] = me.waiting.get(message.id) || [];
        me.waiting.delete(message.id);
        if (message.error) fail?.(new Error(message.error.message)); else done?.(message.result);
      } else me.listeners.get(message.sessionId)?.(message.method, message.params);
    };
    me.socket.onclose = () => { for (const [, fail] of me.waiting.values()) fail(new NotChecked('the browser closed')); };
    me.name = `${(await me.send('Browser.getVersion')).product}`;
    return me;
  }

  send(method, params = {}, sessionId) {
    return new Promise((done, fail) => {
      const id = ++this.number;
      this.waiting.set(id, [done, fail]);
      this.socket.send(JSON.stringify({ id, method, params, sessionId }));
    });
  }

  left() { try { return fs.readdirSync(this.profile); } catch { return []; } }

  async close() {
    const ended = () => this.process.exitCode !== null || this.process.signalCode !== null || !this.process.pid;
    const gone = ended() ? null : new Promise(done => this.process.once('exit', done));
    if (gone && this.socket?.readyState === 1) {
      this.send('Browser.close').catch(() => {});
      await Promise.race([gone, limit(15000)]);
    }
    if (!ended()) { this.stop(); await Promise.race([gone, limit(15000)]); }
    // Windows may keep the emptied folder for some seconds: only what is left inside matters.
    for (let i = 0; i < 30; i++) {
      try { fs.rmSync(this.profile, { recursive: true, force: true }); return; } catch { if (i > 3 && !this.left().length) return; await sleep(300); }
    }
    note(`could not delete the temporary profile ${this.profile}`);
  }
}

// ---------------------------------------------------------------- inside the page

const FIXED = `(() => { const start = Date.UTC(2026, 0, 15, 10), Real = Date, now = () => start + Math.floor(performance.now());
  globalThis.Date = class extends Real { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } };
  let seed = 7; Math.random = () => (seed = (seed * 16807) % 2147483647) / 2147483647; })()`;

const WATCH = `for (const kind of ['animationstart', 'transitionrun']) addEventListener(kind, () => { globalThis.__visualCheckMoved = true; }, true)`;

const STILL = `(async () => {
  const style = document.createElement('style');
  style.textContent = '*{caret-color:transparent!important;scroll-behavior:auto!important}';
  document.head?.append(style);
  const step = Math.max(200, innerHeight - 100);
  for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 60; y += step, n++) { scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); }
  scrollTo(0, 0);
  const late = new Promise(r => setTimeout(r, 5000));
  await Promise.race([late, Promise.all([document.fonts.ready, ...[...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))])]);
})()`;

const FINISH = `(() => { let endless = 0; for (const a of document.getAnimations()) {
  try { if (Number.isFinite(a.effect.getComputedTiming().endTime)) a.finish(); else { a.pause(); a.currentTime = 0; endless++; } } catch {} } return endless; })()`;

function inspect(screen) {
  const viewport = !!document.querySelector('meta[name=viewport]'), width = viewport ? screen : Math.max(screen, document.documentElement.clientWidth);
  const name = e => {
    let text = e.tagName.toLowerCase();
    if (e.id) return `${text}#${e.id}`;
    if (typeof e.className === 'string' && e.className.trim()) text += '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.');
    return text;
  };
  const words = e => `${name(e)} "${(e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 40)}"`;
  const visible = e => e.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const out = { overflow: [], images: [], clipped: [], overlap: [], covered: [], unseen: [], stretched: [], text: [], leftovers: [], fonts: [] };
  const root = document.documentElement, all = [...document.body.querySelectorAll('*')].slice(0, 20000);
  const wide = Math.max(root.scrollWidth, document.body.scrollWidth);
  if (wide > width + 1) {
    const guilty = all.filter(e => {
      const box = e.getBoundingClientRect();
      if (box.right <= width + 1 || !box.width || !visible(e)) return false;
      for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return false;
      return true;
    });
    out.overflow = [wide, ...guilty.filter(e => !guilty.some(o => o !== e && e.contains(o))).slice(0, 3).map(e => `${name(e)} to ${Math.round(e.getBoundingClientRect().right)}`)];
  }
  for (const image of document.images) if (image.getAttribute('src') && image.complete && !image.naturalWidth) out.images.push(image.getAttribute('src').slice(0, 100));
  for (const image of document.images) {
    const style = getComputedStyle(image), w = image.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight), h = image.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
    if (image.naturalWidth && w > 8 && h > 8 && style.objectFit === 'fill' && Math.abs(Math.log((w / h) / (image.naturalWidth / image.naturalHeight))) > 0.06)
      out.stretched.push(`${name(image)} ${(image.getAttribute('src') || '').slice(0, 60)}, ${image.naturalWidth}x${image.naturalHeight} shown ${Math.round(w)}x${Math.round(h)}`);
  }
  for (const font of document.fonts) if (font.status === 'error') out.fonts.push(font.family);
  const texts = [], covers = new Map(), cuts = new Set();
  // The box that hides part of this text, unless one inside it can be scrolled.
  const clipper = (e, rects) => {
    for (let p = e; p && p !== document.body; p = p.parentElement) {
      const style = getComputedStyle(p), box = p.getBoundingClientRect(), x = /hidden|clip/.test(style.overflowX), y = /hidden|clip/.test(style.overflowY);
      if (/auto|scroll/.test(style.overflowX + style.overflowY)) return null;
      if (style.display === 'inline' || (!x && !y) || box.width <= 2 || box.height <= 2) continue;
      if (rects.some(r => (x && (r.right > box.right + 2 || r.left < box.left - 2)) || (y && (r.bottom > box.bottom + r.height * 0.3 || r.top < box.top - r.height * 0.3)))) return p;
    }
    return null;
  };
  for (const e of all) {
    const own = [...e.childNodes].filter(n => n.nodeType === 3 && n.data.trim());
    const field = /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName);
    if ((!own.length && !field) || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(e.tagName)) continue;
    const box = e.getBoundingClientRect(), style = getComputedStyle(e);
    if (!visible(e)) {
      if (own.length && box.width > 2 && box.height > 2 && e.checkVisibility({ visibilityProperty: true }) && !e.closest('[aria-hidden=true],[inert]')) out.unseen.push(words(e));
      continue;
    }
    if (box.width <= 2 || box.height <= 2 || style.clipPath !== 'none') continue;
    if (own.length) out.text.push(own.map(n => n.data).join(' ').replace(/\s+/g, ' ').trim());
    const wrong = own.map(n => n.data).join(' ').match(/\bundefined\b|\bNaN\b|\[object Object\]|\{\{.*?\}\}|lorem ipsum/i);
    if (wrong && !e.closest('code,pre')) out.leftovers.push(`${name(e)}: ${wrong[0].slice(0, 40)}`);
    for (const node of own) {
      const range = document.createRange();
      range.selectNodeContents(node);
      const rects = [...range.getClientRects()].filter(r => r.width > 4 && r.height > 4);
      for (const r of rects) texts.push({ e, r });
      const by = clipper(e, rects);
      if (by) cuts.add(words(e) + (by === e ? '' : ` by ${name(by)}`) + (getComputedStyle(by).textOverflow === 'ellipsis' ? ' (with an ellipsis)' : ''));
    }
    if (box.top >= 0 && box.bottom <= innerHeight && box.left >= 0 && box.right <= width) {
      const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
      if (top && !top.contains(e) && !e.contains(top) && !e.closest('label')?.contains(top)) covers.set(name(top), [...(covers.get(name(top)) || []), words(e)]);
    }
  }
  texts.sort((a, b) => a.r.top - b.r.top);
  const seen = new Set();
  for (let i = 0; i < Math.min(texts.length, 3000); i++)
    for (let j = i + 1; j < texts.length && texts[j].r.top < texts[i].r.bottom; j++) {
      const a = texts[i], b = texts[j];
      if (a.e === b.e || a.e.contains(b.e) || b.e.contains(a.e)) continue;
      const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left), h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (w > 3 && h > 3 && w * h > 0.2 * Math.min(a.r.width * a.r.height, b.r.width * b.r.height)) seen.add(`${words(a.e)} and ${words(b.e)}`);
    }
  out.overlap = [...seen];
  out.moved = !!globalThis.__visualCheckMoved;
  out.clipped = [...cuts];
  out.covered = [...covers].map(([top, under]) => `${name(document.body) === top ? 'the page' : top} over ${under.slice(0, 3).join(', ')}${under.length > 3 ? ` and ${under.length - 3} more` : ''}`);
  out.height = Math.max(root.scrollHeight, document.body.scrollHeight);
  Object.assign(out, { viewport, width });
  return out;
}

const KEYS = { Tab: 9, Enter: 13, Escape: 27, Space: 32, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Home: 36, End: 35 };

async function shoot(browser, options, shot) {
  const { browserContextId } = await browser.send('Target.createBrowserContext');
  const { targetId } = await browser.send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await browser.send('Target.attachToTarget', { targetId, flatten: true });
  const send = (method, params) => browser.send(method, params, sessionId);
  const requests = new Map(), open = new Set(), errors = [], messages = [], failures = [];
  let loaded = false, last = Date.now(), status = 0;
  const outside = url => { try { return new URL(url).origin !== new URL(shot.url).origin; } catch { return true; } };
  browser.listeners.set(sessionId, (method, p) => {
    if (method === 'Page.loadEventFired') loaded = true;
    else if (method === 'Runtime.exceptionThrown') errors.push(p.exceptionDetails.exception?.description?.split('\n')[0] || p.exceptionDetails.text);
    else if (method === 'Runtime.consoleAPICalled' && p.type === 'error') messages.push(p.args.map(a => a.value ?? a.description ?? '').join(' '));
    else if (method === 'Page.javascriptDialogOpening') { messages.push(`dialog: ${p.message}`); send('Page.handleJavaScriptDialog', { accept: false }).catch(() => {}); }
    else if (method === 'Network.requestWillBeSent') { requests.set(p.requestId, p.request.url); if (!/^(data|blob):/.test(p.request.url) && p.type !== 'EventSource') open.add(p.requestId); last = Date.now(); }
    else if (method === 'Network.responseReceived') {
      if (p.type === 'Document' && !status) status = p.response.status;
      else if (p.response.status >= 400) failures.push([p.response.url, p.response.status]);
    } else if (method === 'Network.loadingFinished') { open.delete(p.requestId); last = Date.now(); }
    else if (method === 'Network.loadingFailed') { open.delete(p.requestId); last = Date.now(); if (!p.canceled) failures.push([requests.get(p.requestId) || '', p.errorText]); }
  });
  const evaluate = async (expression, what) => {
    const answer = await Promise.race([send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true }),
      limit(options.timeout * 1000).then(() => { throw new Error(`${what} did not finish`); })]);
    if (answer.exceptionDetails) throw new Error(`${what}: ${answer.exceptionDetails.exception?.description?.split('\n')[0] || answer.exceptionDetails.text}`);
    return answer.result.value;
  };
  const quiet = async limit => { const end = Date.now() + limit; while (Date.now() < end) { if (!open.size && Date.now() - last > 500) return true; await sleep(50); } return false; };
  const picture = async (width, height) => Buffer.from((await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
    clip: { x: 0, y: 0, width, height, scale: 1 } })).data, 'base64');
  const problems = [], remarks = [];
  try {
    for (const domain of ['Page', 'Runtime', 'Network']) await send(`${domain}.enable`);
    await send('Emulation.setDeviceMetricsOverride', { width: shot.width, height: shot.height, deviceScaleFactor: 1, mobile: shot.media === 'screen' && shot.width < 768 });
    await send('Emulation.setFocusEmulationEnabled', { enabled: true });
    await send('Emulation.setEmulatedMedia', { media: shot.media, features: [{ name: 'prefers-color-scheme', value: shot.scheme },
      { name: 'prefers-reduced-motion', value: options['reduced-motion'] ? 'reduce' : 'no-preference' }] });
    await send('Page.addScriptToEvaluateOnNewDocument', { source: WATCH });
    if (options.fixed) await send('Page.addScriptToEvaluateOnNewDocument', { source: FIXED });
    const start = Date.now();
    const gone = await send('Page.navigate', { url: shot.url });
    if (gone.errorText) throw new Error(`cannot open the page: ${gone.errorText}`);
    while (!loaded) { if (Date.now() - start > options.timeout * 1000) throw new Error(`still loading after ${options.timeout} s`); await sleep(30); }
    if (!await quiet(8000)) remarks.push('the page never stops asking the network: pass --ready');
    if (options.ready) {
      const end = Date.now() + options.timeout * 1000;
      while (!await evaluate(`Boolean(${options.ready})`, '--ready').catch(() => false)) {
        if (Date.now() > end) throw new Error(`not ready after ${options.timeout} s: ${options.ready}`);
        await sleep(100);
      }
    }
    await evaluate(STILL, 'waiting for the page');
    for (const key of options.press) {
      const code = KEYS[key];
      if (!code && key.length > 1) throw new NotChecked(`unknown key ${key}: use a character or ${Object.keys(KEYS).join(', ')}`);
      const text = key === 'Enter' ? '\r' : key === 'Space' ? ' ' : code ? undefined : key;
      const common = { key: key === 'Space' ? ' ' : key, code: key, windowsVirtualKeyCode: code || key.toUpperCase().charCodeAt(0) };
      await send('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', text, ...common });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', ...common });
      await sleep(60);
    }
    if (options.run) await evaluate(options.run, '--run');
    if (options.press.length || options.run) await quiet(5000);
    if (options.hide) await evaluate(`document.head.append(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(`${options.hide}{visibility:hidden!important}`)} }))`, '--hide');
    const endless = await evaluate(FINISH, 'finishing the animations');
    if (endless) remarks.push(`${endless} endless animations stopped at their first frame`);
    await sleep(80);
    const page = await evaluate(`(${inspect})(${shot.width})`, 'looking at the page');
    const height = Math.min(page.height, 16000);
    if (height < page.height) remarks.push(`the page is ${page.height} high, the picture stops at ${height}`);
    const first = await picture(page.width, height), image = decode(first);
    await sleep(350);
    const moved = differences(image, decode(await picture(page.width, height)), 3);
    if (moved) remarks.push(`moves by itself, ${moved.text}: do not compare before stopping or hiding that part`);
    fs.writeFileSync(path.join(options.out, `${shot.name}.png`), first, { flag: 'wx' });

    if (page.moved) options.animated = true;
    const text = [...page.text];
    if (shot.media === 'print') {
      const pdf = Buffer.from((await send('Page.printToPDF', { preferCSSPageSize: true, printBackground: true, paperWidth: 8.27, paperHeight: 11.69 })).data, 'base64');
      fs.writeFileSync(path.join(options.out, `${shot.name}.pdf`), pdf, { flag: 'wx' });
      const sheets = (pdf.toString('latin1').match(/\/Type\s*\/Page\b/g) || []).length;
      text.push(`(${sheets} sheets)`);
      remarks.push(`${sheets} sheets in ${shot.name}.pdf: open it for page breaks`);
    }
    fs.writeFileSync(path.join(options.out, `${shot.name}.txt`), text.join('\n') + '\n', { flag: 'wx' });
    const add = (level, list, text) => { if (list.length) problems.push([level, `${text}: ${list.slice(0, 4).map(x => short(x)).join('; ')}${list.length > 4 ? `; ${list.length - 4} more` : ''}`]); };
    if (status >= 400) problems.push(['STOP', `the page answers ${status}`]);
    if (image.data.every((v, i) => v === image.data[i % 4])) problems.push(['STOP', 'empty page: one colour only']);
    add('STOP', [...new Set(errors)], 'errors in the page');
    const bad = [...new Map(failures.map(f => [f[0], f])).values()].filter(([url]) => !/\/favicon\.ico$/.test(url));
    add('STOP', bad.filter(([url]) => !outside(url)).map(f => f.join(' ')), 'files not loaded');
    add('check', bad.filter(([url]) => outside(url)).map(f => f.join(' ')), 'files of other sites not loaded');
    add('STOP', page.images, 'broken images');
    add('STOP', page.fonts, 'fonts not loaded');
    if (page.overflow.length) problems.push(['STOP', `wider than the screen, ${page.overflow[0]} instead of ${shot.width}: ${page.overflow.slice(1).join('; ') || 'element not found'}`]);
    if (shot.width < 768 && !page.viewport) problems.push(['STOP', 'no meta viewport: a phone shows the page tiny']);
    add('check', page.stretched, 'images out of proportion');
    add('check', page.overlap, 'text over text');
    add('check', page.covered, 'covered at the first screen');
    add('check', page.clipped, 'text cut off');
    add('check', page.unseen, 'text left transparent');
    add('check', page.leftovers, 'leftover text');
    add('check', [...new Set(messages)], 'console errors');
  } catch (error) {
    if (error instanceof NotChecked) throw error;
    problems.push(['STOP', `no picture: ${error.message}`]);
  } finally {
    browser.listeners.delete(sessionId);
    await browser.send('Target.disposeBrowserContext', { browserContextId }).catch(() => {});
  }
  return { problems, remarks };
}

// ---------------------------------------------------------------- pictures

function decode(file) {
  if (file.readUInt32BE(0) !== 0x89504e47) throw new NotChecked('not a PNG file');
  const width = file.readUInt32BE(16), height = file.readUInt32BE(20), kind = file[25], parts = [];
  if (file[24] !== 8 || ![2, 6].includes(kind) || file[28]) throw new NotChecked('only 8-bit colour PNG pictures can be compared');
  for (let at = 8; at < file.length;) {
    const size = file.readUInt32BE(at);
    if (file.toString('latin1', at + 4, at + 8) === 'IDAT') parts.push(file.subarray(at + 8, at + 8 + size));
    at += size + 12;
  }
  const raw = zlib.inflateSync(Buffer.concat(parts)), n = kind === 6 ? 4 : 3, line = width * n, rows = Buffer.alloc(line * height);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (line + 1)], from = y * (line + 1) + 1, to = y * line;
    for (let x = 0; x < line; x++) {
      const a = x >= n ? rows[to + x - n] : 0, b = y ? rows[to + x - line] : 0, c = x >= n && y ? rows[to + x - line - n] : 0;
      let add = 0;
      if (filter === 1) add = a; else if (filter === 2) add = b; else if (filter === 3) add = (a + b) >> 1;
      else if (filter === 4) { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); add = pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      rows[to + x] = raw[from + x] + add;
    }
  }
  if (n === 4) return { width, height, data: rows };
  const data = Buffer.alloc(width * height * 4, 255);
  for (let i = 0; i < width * height; i++) rows.copy(data, i * 4, i * 3, i * 3 + 3);
  return { width, height, data };
}

function encode({ width, height, data }) {
  const raw = Buffer.alloc((width * 4 + 1) * height);
  for (let y = 0; y < height; y++) data.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4);
  const chunk = (type, body) => {
    const out = Buffer.alloc(body.length + 12);
    out.writeUInt32BE(body.length, 0); out.write(type, 4, 'latin1'); body.copy(out, 8);
    out.writeUInt32BE(zlib.crc32(out.subarray(4, body.length + 8)), body.length + 8);
    return out;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(width, 0); head.writeUInt32BE(height, 4); head.set([8, 6, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(raw, { level: 6 })), chunk('IEND', Buffer.alloc(0))]);
}

/** Rows that stayed the same although they moved: pairs [row before, row after], found from rows that exist only once. */
function moved(a, b, same, top, endA, endB) {
  const line = a.width * 4, index = (image, end) => {
    const once = new Map();
    for (let y = top; y < end; y++) {
      const key = createHash('sha1').update(image.data.subarray(y * line, (y + 1) * line)).digest('latin1');
      once.set(key, once.has(key) ? -1 : y);
    }
    return once;
  };
  const inB = index(b, endB), pairs = [], tails = [], back = [];
  for (const [key, y] of index(a, endA)) if (y >= 0 && inB.get(key) >= 0) pairs.push([y, inB.get(key)]);
  pairs.sort((p, q) => p[0] - q[0]);
  pairs.forEach(([, y], i) => { // longest run in the same order on both sides
    let low = 0, high = tails.length;
    while (low < high) { const mid = (low + high) >> 1; if (pairs[tails[mid]][1] < y) low = mid + 1; else high = mid; }
    back[i] = low ? tails[low - 1] : -1; tails[low] = i;
  });
  const kept = [];
  for (let i = tails.at(-1) ?? -1; i >= 0; i = back[i]) kept.unshift(pairs[i]);
  const blocks = [];
  let ya = top, yb = top;
  for (const [pa, pb] of [...kept, [endA, endB]]) {
    if (pa < ya || pb < yb) continue;
    let sa = pa, sb = pb;
    while (sa > ya && sb > yb && same(sa - 1, sb - 1)) { sa--; sb--; }
    if (sa > ya || sb > yb) blocks.push({ a: [ya, sa], b: [yb, sb] });
    ya = pa; yb = pb;
    while (ya < endA && yb < endB && same(ya, yb)) { ya++; yb++; }
  }
  if (ya < endA || yb < endB) blocks.push({ a: [ya, endA], b: [yb, endB] });
  return blocks;
}

/** Null when equal; otherwise a text and the bands of rows that changed, in both pictures. */
function differences(a, b, tolerance) {
  if (a.width !== b.width) return { text: `width ${a.width} -> ${b.width}`, bands: [{ a: [0, a.height], b: [0, b.height] }] };
  const line = a.width * 4;
  const same = (ya, yb) => {
    const i = ya * line, j = yb * line;
    if (a.data.compare(b.data, j, j + line, i, i + line) === 0) return true;
    for (let x = 0; x < line; x++) if (Math.abs(a.data[i + x] - b.data[j + x]) > tolerance) return false;
    return true;
  };
  const near = blocks => blocks.reduce((out, block) => {
    const last = out.at(-1);
    if (last && block.a[0] - last.a[1] <= 24 && block.b[0] - last.b[1] <= 24) { last.a[1] = block.a[1]; last.b[1] = block.b[1]; } else out.push(block);
    return out;
  }, []);
  const size = blocks => blocks.reduce((sum, { a: [p, q], b: [r, s] }) => sum + q - p + s - r, 0);
  const list = texts => texts.slice(0, 8).join(', ') + (texts.length > 8 ? ` and ${texts.length - 8} more` : '');
  const least = Math.min(a.height, b.height);
  let top = 0, bottom = 0;
  while (top < least && same(top, top)) top++;
  if (top === least && a.height === b.height) return null;
  while (bottom < least - top && same(a.height - 1 - bottom, b.height - 1 - bottom)) bottom++;
  const shifted = near(moved(a, b, same, top, a.height - bottom, b.height - bottom));
  if (a.height === b.height) {
    const rows = [];
    for (let y = top; y < a.height - bottom; y++) if (!same(y, y)) rows.push({ a: [y, y + 1], b: [y, y + 1] });
    const bands = near(rows);
    if (size(shifted) * 2 > size(bands)) {
      let left = a.width, right = 0, pixels = 0;
      for (const { a: [from, to] } of bands) for (let y = from; y < to; y++) for (let x = 0; x < a.width; x++) {
        const i = (y * a.width + x) * 4;
        if ([0, 1, 2].some(k => Math.abs(a.data[i + k] - b.data[i + k]) > tolerance)) { pixels++; left = Math.min(left, x); right = Math.max(right, x + 1); }
      }
      return { bands, text: `${pixels} pixels, rows ${list(bands.map(({ a: [p, q] }) => `${p}-${q}`))}, columns ${left}-${right}` };
    }
  }
  const words = shifted.map(({ a: [p, q], b: [r, s] }) => p === q ? `new rows ${r}-${s}` : r === s ? `rows ${p}-${q} gone` : `rows ${p}-${q} became ${r}-${s}`);
  return { bands: shifted, text: `${list(words)}; the rest is identical (height ${a.height} -> ${b.height})` };
}

/** Before on the left, after on the right, one block for each band. */
function sideBySide(a, b, { bands }) {
  const gap = 12, width = a.width + gap + b.width, blocks = [];
  let height = 0;
  for (const band of bands) {
    const rows = Math.min(2400, Math.max(band.a[1] - band.a[0], band.b[1] - band.b[0]) + 40);
    if (blocks.length && height + rows > 6000) break;
    blocks.push([height, rows, band]);
    height += rows + gap;
  }
  const data = Buffer.alloc(width * height * 4, Buffer.from([255, 0, 255, 255]));
  for (const [at, rows, band] of blocks)
    for (const [image, x, from] of [[a, 0, band.a[0] - 20], [b, a.width + gap, band.b[0] - 20]])
      for (let y = Math.max(0, -from); y < rows && from + y < image.height; y++) image.data.copy(data, ((at + y) * width + x) * 4, (from + y) * image.width * 4, (from + y + 1) * image.width * 4);
  return encode({ width, height, data });
}

/** Lines that the first list has more often than the second. */
function only(first, second) {
  const count = new Map();
  for (const line of first) count.set(line, (count.get(line) || 0) + 1);
  for (const line of second) if (count.has(line)) count.set(line, count.get(line) - 1);
  const left = [...count].filter(([, n]) => n > 0).map(([line, n]) => `"${short(line, 60)}"${n > 1 ? ` x${n}` : ''}`);
  return left.slice(0, 8).join(', ') + (left.length > 8 ? ` and ${left.length - 8} more` : '');
}

function pieces(options, files) {
  for (const file of files) {
    const image = decode(fs.readFileSync(file)), size = 1200, line = image.width * 4;
    for (let y = 0, n = 1; y < image.height; y += size, n++) {
      const height = Math.min(size, image.height - y);
      fs.writeFileSync(path.join(options.out, `${path.basename(file, '.png')}-part${String(n).padStart(2, '0')}.png`), encode({ width: image.width, height, data: image.data.subarray(y * line, (y + height) * line) }), { flag: 'wx' });
    }
  }
  console.log(`pieces    ${fs.readdirSync(options.out).length} in ${path.resolve(options.out)}`);
}

function compare(options, [before, after]) {
  const pictures = folder => { if (!fs.existsSync(folder)) throw new NotChecked(`no folder ${folder}`); return fs.readdirSync(folder).filter(n => n.endsWith('.png')).sort(); };
  const old = pictures(before), now = pictures(after);
  if (!old.length || !now.length) throw new NotChecked('no pictures to compare');
  let equal = 0;
  for (const name of old) {
    if (!now.includes(name)) { settle('STOP', `${name}: missing after`); continue; }
    const a = decode(fs.readFileSync(path.join(before, name))), b = decode(fs.readFileSync(path.join(after, name)));
    const change = differences(a, b, options.tolerance);
    const words = [before, after].map(where => { try { return fs.readFileSync(path.join(where, name.replace(/png$/, 'txt')), 'utf8').split('\n').filter(Boolean); } catch { return null; } });
    const [gone, fresh] = words.every(Boolean) ? [only(words[0], words[1]), only(words[1], words[0])] : ['', ''];
    if (!change && !gone && !fresh) { equal++; continue; }
    settle('diff', `${name}: ${change ? change.text : 'same picture, other text'}`);
    if (gone) console.log(`      text gone: ${gone}`);
    if (fresh) console.log(`      text new:  ${fresh}`);
    if (!change) continue;
    if (options.out) fs.writeFileSync(path.join(options.out, name), sideBySide(a, b, change), { flag: 'wx' });
  }
  for (const name of now) if (!old.includes(name)) note(`${name}: only after, nothing to compare`);
  console.log(`compared  ${old.length} pictures, ${equal} identical`);
}

// ---------------------------------------------------------------- command line

function folder(name) {
  if (fs.existsSync(name) && fs.readdirSync(name).length) throw new NotChecked(`${name} is not empty: every run needs a new folder`);
  fs.mkdirSync(name, { recursive: true });
}

async function main() {
  if (typeof WebSocket === 'undefined' || !zlib.crc32) throw new NotChecked(`Node 22.2 or later is needed, this is ${process.version}`);
  const [action, ...rest] = process.argv.slice(2);
  if (!action || rest.includes('--help') || action === '--help') { console.log(HELP); return; }
  const options = { sizes: '1360x900,390x844', schemes: 'light', media: 'screen', timeout: 30, tolerance: 3, press: '' }, plain = [];
  const switches = ['fixed', 'reduced-motion', 'no-sandbox'], values = ['out', 'sizes', 'schemes', 'media', 'ready', 'press', 'run', 'hide', 'timeout', 'browser', 'tolerance'];
  for (let i = 0; i < rest.length; i++) {
    const name = rest[i].slice(2);
    if (!rest[i].startsWith('--')) plain.push(rest[i]);
    else if (switches.includes(name)) options[name] = true;
    else if (values.includes(name) && i + 1 < rest.length) options[name] = rest[++i];
    else throw new NotChecked(`unknown or incomplete option ${rest[i]}`);
  }
  options.timeout = Number(options.timeout); options.tolerance = Number(options.tolerance);
  options.press = options.press.split(',').filter(Boolean);
  if (action === 'compare') {
    if (plain.length !== 2) throw new NotChecked('compare needs two folders');
    if (options.out) folder(options.out);
    compare(options, plain);
  } else if (action === 'pieces') {
    if (!options.out || !plain.length) throw new NotChecked('pieces needs --out FOLDER and at least one picture');
    for (const file of plain) if (!fs.existsSync(file)) throw new NotChecked(`no file ${file}`);
    folder(options.out);
    pieces(options, plain);
    return;
  } else if (action === 'shoot') {
    if (!options.out || !plain.length) throw new NotChecked('shoot needs --out FOLDER and at least one page');
    const shots = [], names = new Set(), media = options.media.split(',');
    if (media.some(m => !['screen', 'print'].includes(m))) throw new NotChecked(`unknown media ${options.media}`);
    const plan = shot => {
      let name = shot.base;
      for (let n = 2; names.has(name); n++) name = `${shot.base}_${n}`;
      names.add(name);
      shots.push({ ...shot, name });
    };
    for (const page of plain) {
      const file = !/^[a-z]+:/i.test(page) || /^[a-z]:[\\/]/i.test(page);
      if (file && !fs.existsSync(page)) throw new NotChecked(`no file ${page}`);
      const url = file ? pathToFileURL(path.resolve(page)).href : page, parts = new URL(url);
      const base = (file ? path.basename(page).replace(/\.html?$/i, '') : `${parts.pathname}${parts.search}${parts.hash}`).replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 80) || 'home';
      for (const size of options.sizes.split(',')) {
        const [, width, height] = /^(\d+)x(\d+)$/.exec(size) || [];
        if (!width) throw new NotChecked(`wrong size ${size}`);
        for (const scheme of options.schemes.split(',')) {
          if (!['light', 'dark'].includes(scheme)) throw new NotChecked(`unknown scheme ${scheme}`);
          if (media.includes('screen')) plan({ url, base: `${base}-${width}${scheme === 'dark' ? '-dark' : ''}`, width: +width, height: +height, scheme, media: 'screen' });
        }
      }
      if (media.includes('print')) plan({ url, base: `${base}-print`, width: 794, height: 1123, scheme: 'light', media: 'print' });
    }
    folder(options.out);
    const browser = await Browser.open(options);
    let good = 0;
    try {
      console.log(`browser   ${browser.name}`);
      for (const shot of shots) {
        const { problems, remarks } = await shoot(browser, options, shot);
        if (fs.existsSync(path.join(options.out, `${shot.name}.png`))) good++;
        if (!problems.length) console.log(`ok    ${shot.name}`);
        for (const [level, text] of problems) settle(level, `${shot.name}: ${text}`);
        for (const text of remarks) note(`${shot.name}: ${text}`);
      }
    } finally { await browser.close(); }
    if (options.animated && !options['reduced-motion']) note('something here enters with an animation: repeat once with --reduced-motion, its content must still be there');
    if (options.hide) note(`hidden in every picture: ${options.hide}`);
    console.log(`pictures  ${good} of ${shots.length} in ${path.resolve(options.out)}: open them all, this report does not see how they look`);
  } else throw new NotChecked(`unknown command ${action}`);
  console.log(`# to settle: ${found}`);
  process.exitCode = found ? 1 : 0;
}

main().catch(error => { console.error(`visual-check: not checked: ${error instanceof NotChecked ? error.message : error.stack}`); process.exitCode = 2; });
