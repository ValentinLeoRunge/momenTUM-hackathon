import {test,expect} from '@playwright/test'
import {load,numbersMatch,qa,idle} from './common'
test('every hazard and all worst cases',async({page})=>{
 const errors=await load(page)
 const switches=page.getByRole('switch')
 for(const b of await switches.all()){
   const id=await b.getAttribute('data-hazard')
   await b.click()
   await expect(b).toHaveAttribute('aria-checked','true')
   await idle(page)
   expect(await page.evaluate(id=>{
     const map=(window as any).__twin.map
     return [id,...(id==='quake_pga'?['liquefaction']:[])].every(h=>map.getLayer('zone-'+h)&&map.getLayoutProperty('zone-'+h,'visibility')!=='none')
   },id)).toBeTruthy()
   await expect(page.locator('#cards section')).toHaveCount(1)
   await numbersMatch(page)
   if(await page.evaluate(id=>(window as any).__twin.numbers['hazard.'+id+'.counts']?.value,id))await expect(page.locator('#cards')).toContainText('Counts toward the lock')
   await page.screenshot({path:qa('hazard_'+id)})
   await b.click()
 }
 await page.locator('#all').click()
 await expect(page.locator('#cards section')).toHaveCount(await switches.count())
 await idle(page)
 await page.screenshot({path:qa('hazard_all')})
 await page.locator('#all').click()
 await expect(page.locator('#cards section')).toHaveCount(0)
 expect(await page.evaluate(()=>{const t=(window as any).__twin;return t.state.active.size+t.map.getStyle().layers.filter((l:any)=>l.id.startsWith('zone-')).length})).toBe(0)
 expect(errors).toEqual([])
})
