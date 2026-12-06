import {test,expect} from '@playwright/test'
import {load,numbersMatch,qa,idle} from './common'
test('atlas, source receipts, camera and building selection',async({page})=>{
 const errors=await load(page)
 await page.screenshot({path:qa('overview')})
 await numbersMatch(page)
 const distance=await page.evaluate(async()=>{
   const t=(window as any).__twin
   const before=t.map.getCenter()
   t.goTo('wildfire')
   await new Promise(r=>t.map.once('moveend',r))
   return before.distanceTo(t.map.getCenter())
 })
 expect(distance).toBeGreaterThan(1000)
 await idle(page)
 await page.getByRole('switch',{name:'Wildfire',exact:true}).click()
 await expect(page.locator('#cards section')).toHaveCount(1)
 await idle(page)
 await page.screenshot({path:qa('wildfire_buildings')})
 const pixel=await page.evaluate(()=>{
    const t=(window as any).__twin
    const {width,height}=t.map.getCanvas().getBoundingClientRect()
    for(let y=height/2-60;y<height*.7;y+=3)for(let x=width*.4;x<width*.65;x+=3){
       if(t.map.queryRenderedFeatures([x,y],{layers:['buildings']}).length)return {x,y}
    }
    return null
 })
 expect(pixel).toBeTruthy()
 await page.locator('#map').click({position:pixel!})
 await expect(page.locator('#building')).toContainText('Height')
 expect(errors).toEqual([])
})
