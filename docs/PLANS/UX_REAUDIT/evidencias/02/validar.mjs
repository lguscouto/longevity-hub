import { chromium } from '../../../../../frontend/node_modules/playwright/index.mjs'
import { inspect } from './inspecao.mjs'
import { mkdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
const url = new URL('index.html',import.meta.url)
const out= new URL('capturas/',import.meta.url)
mkdirSync(out,{recursive:true})
const browser=await chromium.launch()
try{
  const errors=[], inspections=[], journeys=[], states=[]
  const page=await browser.newPage({locale:'pt-BR',reducedMotion:'reduce'})
  page.setDefaultTimeout(3500)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',req=>errors.push(req.url().split('/').pop()))
  await page.route(/^https?:/,r=>{errors.push('external request');return r.abort()})
  const button=name=>page.getByRole('button',{name,exact:true}).first()
  async function snapshot(view,width,theme,clean=true){
    await page.setViewportSize({width,height:width<500?667:800})
    await page.goto(url.href+'?'+new URLSearchParams({vista:view,tema:theme,limpo:clean?'1':'0'}))
    await page.waitForSelector('main')
    await page.evaluate(async()=>{
      await document.fonts.ready
      await Promise.all([...document.images].map(i=>i.decode()))
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    })
    const data=await page.evaluate(inspect)
    inspections.push({view,theme,clean,...data})
    if(data.overflow||data.failures.length)errors.push([view,theme,width,data.overflow,data.failures.slice(0,3)])
    if(clean&&(width===1280||width===375)&&!(view==='marca'&&theme==='dark'))
      await page.screenshot({path:fileURLToPath(new URL(view+'-'+width+'-'+theme+'.png',out)),fullPage:true})
  }
  for(const view of ['painel','biblioteca','marca','comparar']){
    for(const width of [375,1280,320,768])for(const theme of ['light','dark']){
      await snapshot(view,width,theme)
    }
  }
  for(const width of [375,1280])for(const theme of ['light','dark']){
    await snapshot('painel',width,theme,false)
    assert.equal(await page.locator('.graph circle').count(),13)
    assert.equal(await page.locator('.graph path[stroke-linejoin]').evaluate(e=>e.getAttribute('d').split('M').length-1),2)
    await page.getByRole('radio',{name:'7 dias'}).click()
    assert.equal(await page.locator('.graph circle').count(),6)
    const slider=page.getByRole('slider')
    await slider.focus()
    await page.keyboard.press('Home')
    await page.keyboard.press('ArrowRight')
    assert.match(await slider.getAttribute('aria-valuetext'),/23 nov · Sem registro/)
    await button('Tabela').click()
    assert.equal(await page.locator('tbody tr').count(),7)
    await button('Gráfico').click()
    await button('Ver todos (6)').click()
    assert.equal(await page.locator('.record').count(),6)
    await button('Entender').focus()
    await page.keyboard.press('Enter')
    await page.getByRole('dialog').waitFor()
    await page.keyboard.press('Escape')
    await page.getByRole('dialog').waitFor({state:'hidden'})
    assert.ok(await button('Entender').evaluate(e=>e===document.activeElement))
    await button('Registrar medição').click()
    await page.getByRole('dialog').waitFor()
    const modal=await page.evaluate(inspect)
    if(modal.failures.length)errors.push(['dialog',modal.failures])
    await button('Voltar').click()
    await button('Biblioteca').click()
    for(const variant of ['primary','secondary','outline','ghost','destructive']){
      const control=page.locator('.samples button.'+variant+':enabled').first()
      await control.hover()
      await page.keyboard.press("Tab")
      await control.focus()
      const data=await page.evaluate(inspect)
      const outline=await control.evaluate(e=>getComputedStyle(e).outlineWidth)
      states.push({width,theme,variant,outline,failures:data.failures})
      if(data.failures.length||parseFloat(outline)<2)errors.push([width,theme,variant,outline,data.failures])
    }
    await page.getByRole('searchbox').fill('vfc')
    assert.equal(await page.locator('.kind').count(),1)
    await button('Comparar').click()
    await page.getByRole('radio',{name:'Celular'}).click()
    await page.waitForFunction(()=>[...document.images].every(i=>i.naturalWidth===375))
    await button('Marca').click()
    await page.waitForFunction(()=>document.images.length===14&&[...document.images].every(i=>i.complete&&i.naturalWidth))
    await button('Painel').click()
    await button(theme==='light'?'Tema escuro':'Tema claro').click()
    assert.notEqual(await page.evaluate(()=>document.documentElement.dataset.theme),theme)
    journeys.push({width,theme,passed:true})
  }
  console.log(inspections.length,journeys.length,errors.slice(0,5))
  writeFileSync(new URL('validacao.json',import.meta.url),JSON.stringify({inspections,journeys,states,errors},null,2)+'\n')
  assert.equal(errors.length,0)
}finally{await browser.close()}
