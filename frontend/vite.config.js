import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  // This SDK version logs signed call URLs and raw messages by default.
  optimizeDeps: { exclude: ['@sarvam/voice-agents-sdk'] },
  plugins: [react(), {
    name: 'private-voice-session',
    enforce: 'pre',
    transform(code, id) {
      if (id.includes('/@sarvam/voice-agents-sdk/dist/') && id.endsWith('.js')) {
        return 'const console = { log(){}, warn(){}, error(){}, debug(){}, info(){} };\n' + code
      }
    },
  }],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
  },
})
