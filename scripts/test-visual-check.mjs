#!/usr/bin/env node
// Regression test for skills/visual-check/scripts/visual-check.mjs. Needs Node 22 and Chrome, Edge or Chromium.
// Without a browser it fails: a skipped check is not a passed one. VISUAL_CHECK_NO_BROWSER=1 says it on purpose.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const TOOL = path.join(path.dirname(fileURLToPath(import.meta.url)), '../skills/visual-check/scripts/visual-check.mjs');
const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'visual-test-'));
const profiles = path.join(folder, 'tmp');
fs.mkdirSync(profiles);
const extra = process.env.VISUAL_CHECK_FLAGS?.split(' ') ?? [];
let failed = 0;

const page = (body, style = '', head = '<meta name="viewport" content="width=device-width">') =>
  `<!doctype html><html lang="en"><head><meta charset="utf-8">${head}<title>t</title><style>body{font:16px/1.5 sans-serif;margin:16px}${style}</style></head><body>${body}</body></html>`;
const rows = (n, text = 'Row') => Array.from({ length: n }, (_, i) => `<p>${text} ${i + 1}</p>`).join('');
const PAGES = {
  '/good': page(`<h1>Orders</h1>${rows(5)}<div class="table"><table><tr><td style="min-width:900px">wide, in its own scroller</td></tr></table></div>
    <div class="spin"></div><button aria-expanded="false" onclick="menu.hidden=!menu.hidden">Menu</button><nav id="menu" hidden>Open menu</nav>`,
  '.table{overflow-x:auto}.spin{width:9px;height:9px;background:#07c;animation:s 1s infinite linear}@keyframes s{to{transform:rotate(1turn)}}h1{animation:in 9s}@keyframes in{from{opacity:0}}'),
  '/broken': page(`<h1>Orders</h1><div class="bar">Fixed width bar</div><img src="/none.png" alt=""><img class="logo" src="/logo.svg" alt=""><p>Total: undefined</p><div class="cut">This sentence is longer than its box</div>
    <div class="pile"><span class="a">First label</span><span class="b">Second label</span></div><em>Never shown</em><div class="card"><h3>Card</h3><p>Hidden by its card</p></div><button>Save now</button><div class="veil"></div><script>console.error('odd state');missing()</script>`,
  '.logo{width:300px;height:40px}.bar{width:800px}em{opacity:0}.card{height:50px;overflow:hidden}.cut{width:90px;white-space:nowrap;overflow:hidden}.pile{position:relative;height:30px}.pile span{position:absolute;left:0;top:0}.veil{position:fixed;inset:0;background:#0001}', ''),
  '/bar': page('<div class="bar">Bar</div>', '.bar{width:800px}'),
  '/empty': page('<div id="app"></div>'),
  '/later': page('<h1 id="h">Loading</h1><script>setTimeout(()=>{h.textContent="Ready now";window.done=true},1200)</script>'),
  '/themes': page('<h1>Theme</h1>', '@media (prefers-color-scheme:dark){body{background:#111;color:#eee}}@media print{h1{width:3000px;background:#ccc}}'),
  '/clock': page('<h1 id="h"></h1><p id="n"></p><script>h.textContent=new Date().toISOString().slice(0,16);n.textContent=Math.random()</script>'),
  '/moving': page(`${rows(3)}<b id="c">0</b><script>setInterval(()=>c.textContent++,60)</script>`),
  '/v1': page(rows(20)), '/v2': page(rows(20).replace('Row 8<', 'Raw 8<')), '/v3': page(rows(20).replace('<p>Row 8<', '<p>New row</p><p>Row 8<')),
};
const server = http.createServer((request, answer) => {
  const body = PAGES[request.url.split('?')[0]];
  if (request.url === '/logo.svg') { answer.writeHead(200, { 'content-type': 'image/svg+xml' }); answer.end('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="40"><rect width="160" height="40"/></svg>'); return; }
  answer.writeHead(body ? 200 : 404, { 'content-type': 'text/html' });
  answer.end(body ?? page('<h1>Not found</h1>'));
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const site = `http://127.0.0.1:${server.address().port}`;

async function check(name, code, texts, ...parameters) {
  const child = spawn(process.execPath, [TOOL, ...parameters], { cwd: folder, env: { ...process.env, TMPDIR: profiles, TEMP: profiles, TMP: profiles } });
  let output = '';
  for (const stream of [child.stdout, child.stderr]) stream.on('data', data => { output += data; });
  const started = Date.now(), exit = await new Promise(done => child.on('close', done));
  if (process.env.VISUAL_CHECK_TIMES) console.log(`${((Date.now() - started) / 1000).toFixed(1)} s  ${name}`);
  const bad = texts.filter(t => t.startsWith('!') ? output.includes(t.slice(1)) : !output.includes(t));
  if (exit !== code || bad.length) { failed++; console.error(`FAIL: ${name}: exit ${exit} instead of ${code}, texts ${JSON.stringify(bad)}\n${output}`); }
}
const shoot = (name, code, texts, out, address, ...more) => check(name, code, texts, 'shoot', ...extra, '--out', out, ...more, ...[address].flat().map(a => site + a));

// Pictures made here, so that the comparison is tested without a browser too.
function png(file, width, height, paint) {
  const raw = Buffer.alloc((width * 3 + 1) * height);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) raw.set(paint(x, y), y * (width * 3 + 1) + 1 + x * 3);
  const chunk = (type, body) => { const b = Buffer.alloc(body.length + 12); b.writeUInt32BE(body.length); b.write(type, 4); body.copy(b, 8); return b; };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(width); head.writeUInt32BE(height, 4); head[8] = 8; head[9] = 2;
  fs.mkdirSync(path.join(folder, path.dirname(file)), { recursive: true });
  fs.writeFileSync(path.join(folder, file), Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}
const lines = (x, y) => [y * 2 % 256, 90, x % 256];
png('p1/a.png', 60, 100, lines);
png('p2/a.png', 60, 100, (x, y) => y >= 40 && y < 50 && x >= 10 && x < 30 ? [255, 0, 0] : lines(x, y));
png('p3/a.png', 60, 110, (x, y) => y < 40 ? lines(x, y) : y < 50 ? [255, 0, 0] : lines(x, y - 10));
png('p4/b.png', 60, 100, lines);
png('p5/a.png', 50, 100, lines);
png('p7/a.png', 60, 105, (x, y) => y < 20 ? lines(x, y) : y < 30 ? [255, 0, 0] : y < 80 ? lines(x, y - 10) : lines(x, y - 5));
png('p8/a.png', 60, 100, (x, y) => y < 10 || y >= 90 ? lines(x, y) : y < 60 ? lines(x, y + 30) : lines(x, y - 50));
fs.mkdirSync(path.join(folder, 'p6'));
fs.writeFileSync(path.join(folder, 'p6/a.png'), 'not a picture, only text');

try {
  await Promise.all([
    check('identical', 0, ['1 pictures, 1 identical', 'to settle: 0'], 'compare', 'p1', 'p1'),
    check('changed', 1, ['a.png: 200 pixels, rows 40-50, columns 10-30'], 'compare', 'p1', 'p2', '--out', 'd2'),
    check('inserted', 1, ['a.png: new rows 40-50; the rest is identical (height 100 -> 110)'], 'compare', 'p1', 'p3'),
    check('two changes far apart', 1, ['a.png: new rows 20-30, rows 70-75 gone; the rest is identical (height 100 -> 105)'], 'compare', 'p1', 'p7', '--out', 'd7'),
    check('moved block, same height', 1, ['a.png: rows 10-40 gone, new rows 60-90; the rest is identical (height 100 -> 100)'], 'compare', 'p1', 'p8'),
    check('pieces', 0, ['pieces    1 in'], 'pieces', 'p1/a.png', '--out', 'parts'),
    check('missing', 1, ['STOP  a.png: missing after', 'note  b.png: only after'], 'compare', 'p1', 'p4'),
    check('width', 1, ['width 60 -> 50'], 'compare', 'p1', 'p5'),
    check('not a picture', 2, ['not a PNG'], 'compare', 'p1', 'p6'),
    check('no folder', 2, ['no folder'], 'compare', 'p1', 'nothing'),
    check('unknown option', 2, ['--sise'], 'shoot', '--sise', '1x1'),
    check('no such file', 2, ['no file absent.html'], 'shoot', '--out', 'x', 'absent.html'),
    check('no such browser', 2, ['no browser at'], 'shoot', '--out', 'x', '--browser', '/none', 'p1/a.png'),
  ]);
  if (!fs.existsSync(path.join(folder, 'd2/a.png'))) { failed++; console.error('FAIL: no picture of the difference'); }
  if (process.env.VISUAL_CHECK_NO_BROWSER) console.log('test-visual-check: browser part NOT RUN, as asked');
  else {
    // Starting a browser is the slow part: each start covers several cases.
    const groups = [
      async () => {
        await shoot('good page, page that moves', 0, ['ok    good-1360', 'ok    good-390', 'good-390: 1 endless animations stopped', 'repeat once with --reduced-motion', 'note  moving-390: moves by itself', '!good-390: moves', 'pictures  4 of 4', 'to settle: 0'], 'good', ['/good', '/moving']);
        // The first Tab goes to the table that scrolls.
        await shoot('menu by keyboard', 0, ['ok'], 'menu', '/good', '--sizes', '390x844', '--press', 'Tab,Tab,Enter');
        await check('menu changed the page', 1, ['good-390.png: ', 'pixels, rows', 'text new:  "Open menu"', 'good-1360.png: missing after'], 'compare', 'good', 'menu');
        await shoot('folder in use', 2, ['good is not empty'], 'good', '/good');
      },
      async () => {
        await shoot('defects', 1, ['errors in the page: ReferenceError: missing', 'files not loaded: http', '/none.png 404', 'broken images: /none.png', 'images out of proportion: img.logo /logo.svg, 160x40 shown 300x40', '!broken-390: wider', 'no meta viewport',
          'text over text: span.a "First label" and span.b "Second label"', 'div.veil over h1 "Orders"', 'text cut off: div.cut "This', 'p "Hidden by its card" by div.card', 'text left transparent: em "Never shown"', 'leftover text: p: undefined', 'console errors: odd state',
          'empty-390: empty page', 'none-390: the page answers 404', 'bar-390: wider than the screen, 816 instead of 390: div.bar to 816'], 'broken', ['/broken', '/empty', '/none', '/bar'], '--sizes', '390x844');
        await shoot('never ready', 1, ['STOP  good-390: no picture: not ready after 2 s', 'pictures  0 of 1'], 'never', '/good', '--sizes', '390x844', '--ready', 'window.nothing', '--timeout', '2');
      },
      async () => {
        await shoot('waits, then runs; moving part hidden', 0, ['ok    later-390', 'ok    moving-390', '!moves by itself', 'hidden in every picture: #c'], 'later', ['/later', '/moving'], '--sizes', '390x844', '--hide', '#c',
          '--ready', 'window.done||document.querySelector("#c")', '--run', 'if(!document.querySelector("#c")&&h.textContent!=="Ready now")throw new Error("too early")');
        await shoot('themes and print', 1, ['ok    themes-1360-dark\n', 'STOP  themes-print: wider than the screen, 3016 instead of 794: h1 to 3016', 'sheets in themes-print.pdf'], 'themes', '/themes', '--sizes', '1360x900', '--schemes', 'light,dark', '--media', 'screen,print');
      },
      async () => {
        await shoot('fixed clock, versions', 0, ['ok    clock-390_2'], 'v', ['/clock', '/clock', '/v1', '/v2', '/v3'], '--fixed', '--sizes', '390x844');
        for (const [from, to] of [['clock-390', 'c1'], ['clock-390_2', 'c2'], ['v1-390', 'v1'], ['v2-390', 'v2'], ['v3-390', 'v3']]) {
          fs.mkdirSync(path.join(folder, to));
          for (const kind of ['png', 'txt']) fs.renameSync(path.join(folder, 'v', `${from}.${kind}`), path.join(folder, to, `page.${kind}`));
        }
        await check('fixed clock', 0, ['1 identical'], 'compare', 'c1', 'c2');
        await check('one word', 1, ['pixels, rows', 'text gone: "Row 8"', 'text new:  "Raw 8"'], 'compare', 'v1', 'v2');
        await check('one more row', 1, ['new rows ', '; the rest is identical'], 'compare', 'v1', 'v3', '--out', 'd3');
      },
    ];
    await Promise.all(groups.map(run => run()));
    const left = fs.readdirSync(profiles).filter(n => n.startsWith('visual-check-')).filter(n => { try { return fs.readdirSync(path.join(profiles, n)).length; } catch { return false; } });
    if (left.length) { failed++; console.error(`FAIL: ${left.length} browser profiles left behind`); }
  }
} finally {
  server.close();
  fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
if (failed) { console.error(`test-visual-check: ${failed} failed`); process.exit(1); }
console.log('test-visual-check: all checks passed');
