import { defineConfig } from 'vite';

export default defineConfig({
  base: './', // Relative paths for pywebview local file loading
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    sourcemap: false,
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    strictPort: true,
  }
});
