import {test,expect} from '@playwright/test'
import {load,idle} from './common'
for(const [width,height] of [[1280,720],[1920,1080]])test('rapid toggles and flight at '+width,async({page})=>{
 await page.setViewportSize({width,height})
 const errors=await load(page)
 await page.evaluate(async()=>{
    const t=(window as any).__twin
    const ids=Array.from(document.querySelectorAll<HTMLElement>('.toggle'),e=>e.dataset.hazard!)
    let seed=17
    const random=()=>((seed=(seed*16807)%2147483647)/2147483647)
    for(let i=0;i<200;i++){if(i%9===0)t.setAll(random()>.5);else t.setHazard(ids[Math.floor(random()*ids.length)],random()>.5)
       if(i%20===0)await new Promise(requestAnimationFrame)}
    t.setAll(true)
    const extent=t.map.getSource('dem').bounds
    for(let i=0;i<10;i++){
      t.map.jumpTo({center:[extent[0]+random()*(extent[2]-extent[0]),extent[1]+random()*(extent[3]-extent[1])]})
      await new Promise(requestAnimationFrame)
    }
    for(const b of document.querySelectorAll<HTMLButtonElement>('#views button')){b.click();t.map.stop()}
 })
 await idle(page)
 expect(await page.getByRole('switch',{checked:true}).count()).toBe(await page.getByRole('switch').count())
 const start=Date.now()
 expect(await page.evaluate(()=>(window as any).__twin.state.active.size)).toBe(await page.getByRole('switch').count())
 expect(Date.now()-start).toBeLessThan(2000)
 expect(errors).toEqual([])
})
