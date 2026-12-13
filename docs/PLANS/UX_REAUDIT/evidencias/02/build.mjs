// Executar com Node no checkout com as dependências originais do frontend instaladas.
import { build } from '../../../../../frontend/node_modules/vite/dist/node/index.js'
import { fileURLToPath } from 'node:url'
import { copyFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
const root = fileURLToPath(new URL('.', import.meta.url))
const modules = join(root, '../../../../../frontend/node_modules')
const outDir = join(root, 'assets')
mkdirSync(outDir, {recursive:true})
for (const font of ['plus-jakarta-sans','jetbrains-mono']) {
  const dir = join(modules, '@fontsource-variable', font)
  copyFileSync(join(dir, 'files', font+'-latin-wght-normal.woff2'), join(outDir, font+'.woff2'))
  copyFileSync(join(dir, 'LICENSE'), join(outDir, font+'-LICENSE.txt'))
}
await build({
  root, configFile: false, publicDir: false,
  resolve: { alias: Object.fromEntries(['react','react-dom','lucide-react'].map(name=>[name,join(modules,name)])) },
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: { outDir, emptyOutDir:false, license:true,
    lib: { entry:join(root,'piloto.jsx'), name:'LongevidadePiloto', formats:['iife'],fileName:()=> 'piloto.js' } }
})
