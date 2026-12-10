import { cloudflare } from '@cloudflare/vite-plugin'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
// The Cloudflare plugin runs worker/index.ts inside Vite, with a local DATA store, so /api/* answers
// during `npm run dev` the way it does when deployed.
export default defineConfig({
  plugins: [react(), cloudflare()],
})
