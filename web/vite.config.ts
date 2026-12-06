import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  return {
    // VITE_BASE permite servir bajo un subpath (GitHub Pages: /nombre-repo/).
    base: process.env.VITE_BASE ?? env.VITE_BASE ?? '/',
    plugins: [react()],
  }
})
