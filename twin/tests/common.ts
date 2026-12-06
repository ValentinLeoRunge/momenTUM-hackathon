import {expect,type Page} from '@playwright/test'
import {resolve} from 'node:path'
export const qa=(name:string)=>resolve('../docs/qa/screenshots',name+'.png')
export async function load(page:Page,world:'original'|'default'='original'){
  const errors:string[]=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
  await page.goto('./')
  await page.waitForFunction(()=>!!(window as any).__twin?.ready,undefined,{timeout:90000})
  if(world==='original'){
    await page.evaluate(()=>{
      const twin=(window as any).__twin
      if(twin.world!=='original')twin.setWorld('original')
    })
  }
  return errors
}
// The chat floats over the map from page load; its numbers are checked against its own findings and ledger (checkSources).
export async function numbersMatch(page:Page){
  expect(await page.locator('[data-source="numbers"][data-key]:not(#chat-panel [data-key])').evaluateAll(nodes=>nodes.every(node=>String((window as any).__twin.numbers[(node as HTMLElement).dataset.key!].value)===(node as HTMLElement).dataset.value))).toBe(true)
}
export const idle=(page:Page)=>page.evaluate(()=>new Promise<void>(resolve=>{const map=(window as any).__twin.map;if(map.loaded()&&!map.isMoving())resolve();else map.once('idle',()=>resolve())}))
