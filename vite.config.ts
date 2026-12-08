import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

// The page is built straight into the extension: extension/dist/index.html is the new tab.
export default defineConfig({
  root: 'web',
  base: './', // relative paths, required inside a moz-extension:// page
  server: { port: 5199, strictPort: true }, // dev page; the API server allows this origin
  plugins: [svelte({ configFile: fileURLToPath(new URL('./svelte.config.js', import.meta.url)) })],
  build: {
    outDir: '../extension/dist',
    emptyOutDir: true,
    target: 'firefox142',
    modulePreload: false, // the polyfill would need inline script, which the extension CSP forbids
  },
  test: {
    root: '.',
    include: ['web/src/**/*.test.ts'],
  },
});
