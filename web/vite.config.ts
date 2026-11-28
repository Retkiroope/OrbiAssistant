import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// One classic (non-module) script, so web/dist/index.html works straight from disk inside the Orbi window.
// inline.mjs then puts the JS and CSS inside index.html: one file, nothing to load.
export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  publicDir: false,
  server: { host: '0.0.0.0', port: 3000, allowedHosts: true },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    modulePreload: false,
    cssCodeSplit: false,
    rollupOptions: { output: { format: 'iife', inlineDynamicImports: true, entryFileNames: 'assets/app.js', assetFileNames: 'assets/[name][extname]' } },
  },
});
