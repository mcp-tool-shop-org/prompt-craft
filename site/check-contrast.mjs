// Exercise the cascade from a built handbook page in the runner's Chrome.
import { execFileSync } from 'node:child_process';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';

const page = readdirSync('dist/handbook', { recursive: true }).find(p => p.endsWith('.html'));
const html = readFileSync(join('dist/handbook', page), 'utf8');
const styles = [...html.matchAll(/<style\b[^>]*>[\s\S]*?<\/style>|<link\b[^>]*>/gi)]
  .map(([tag]) => {
    if (tag.startsWith('<style')) return tag;
    const file = tag.match(/href="([^"]+\.css)"/)?.[1];
    return file ? '<link rel="stylesheet" href="_astro/' + basename(file) + '">' : '';
  }).join('\n');

function check() {
  const probe = document.querySelector('span');
  function luminance(key) {
    probe.style.color = 'var(--sl-color-' + key + ')';
    const rgb = getComputedStyle(probe).color.match(/\d+/g).map(Number);
    const [r, g, b] = rgb.map(n => n / 255).map(c =>
      c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  const results = [];
  for (const theme of ['light', 'dark']) {
    document.documentElement.dataset.theme = theme;
    for (const [fg, bg] of [['white', 'bg'], ['text', 'bg'], ['text', 'bg-sidebar'],
      ['text-accent', 'bg-nav'], ['accent-high', 'accent-low'], ['black', 'accent']]) {
      const a = luminance(fg), b = luminance(bg);
      results.push([theme, fg, bg, (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)]);
    }
  }
  document.querySelector('pre').textContent = JSON.stringify(results);
}

const file = 'dist/contrast-check.html';
writeFileSync(file, '<!doctype html>' + styles + '<span></span><pre></pre><script>(' +
  check.toString() + ')()</script>');
const dom = execFileSync('google-chrome', ['--headless', '--disable-gpu', '--dump-dom',
  pathToFileURL(file).href], { encoding: 'utf8', timeout: 30000, maxBuffer: 5000000 });
const results = JSON.parse(dom.match(/<pre>([^<]+)<\/pre>/)[1]);
assert.equal(results.length, 12);
for (const [theme, fg, bg, ratio] of results) {
  console.log(theme, fg, bg, ratio);
  assert.ok(ratio >= 4.5, theme + ' ' + fg + ' on ' + bg);
}
