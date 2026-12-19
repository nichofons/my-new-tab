import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';

// Pages for other devices on your network (a Touch Portal tablet), served by the server at /tp/.
// Separate from the extension build so none of it ships in the extension.
export default defineConfig({
  root: 'web',
  base: '/tp/',
  publicDir: false,
  plugins: [svelte({ configFile: fileURLToPath(new URL('./svelte.config.js', import.meta.url)) })],
  build: {
    outDir: '../tablet/dist',
    emptyOutDir: true,
    target: 'chrome100', // Android WebView in Touch Portal
    rollupOptions: { input: fileURLToPath(new URL('./web/tablet.html', import.meta.url)) },
  },
});
