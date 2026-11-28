// After "vite build": put dist/assets/*.js and *.css inside dist/index.html as a plain <script> and <style>.
import fs from 'node:fs';
import path from 'node:path';

const dist = path.resolve('dist');
let html = fs.readFileSync(path.join(dist, 'index.html'), 'utf8');
const read = (ref) => fs.readFileSync(path.join(dist, ref.replace(/^\.\//, '')), 'utf8');

html = html.replace(/<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"[^>]*>/g, (_, href) => `<style>${read(href)}</style>`);
html = html.replace(/<script[^>]*src="([^"]+)"[^>]*><\/script>/g, '');
const js = fs.readFileSync(path.join(dist, 'assets', 'app.js'), 'utf8').replace(/<\/script/gi, '<\\/script');
// the app script goes at the end of <body>, after #root exists
html = html.replace('</body>', () => `<script>${js}</script>\n</body>`);
fs.writeFileSync(path.join(dist, 'index.html'), html);
fs.rmSync(path.join(dist, 'assets'), { recursive: true, force: true });
console.log(`dist/index.html: ${(html.length / 1024).toFixed(0)} kB, all inline`);
