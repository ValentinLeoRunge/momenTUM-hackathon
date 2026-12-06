import {expect,test} from '@playwright/test'
import {idle,load} from './common'
import {buildingData,expectedBuildings,routeCity} from './chat-fixture'

for(const [width,height] of [[1280,720],[1920,1080]])test('keeps map and switches consistent during rapid city changes at '+width,async({page})=>{
  await page.setViewportSize({width,height})
  await routeCity(page,'replay')
  const errors=await load(page,'default')
  await page.evaluate(async()=>{
    const t=(window as any).__twin
    const ids=Array.from(document.querySelectorAll<HTMLElement>('.toggle'),e=>e.dataset.hazard!)
    let seed=299
    const random=()=>((seed=(seed*16807)%2147483647)/2147483647)
    const choice=<T,>(entries:T[])=>entries[Math.floor(random()*entries.length)]
    for(let i=0;i<200;i++){
      const op=random()
      if(op<.25)t.setWorld(random()<.5?'original':'utopia')
      else if(op<.5)await t.loadUtopia(choice(['current-best','archive']))
      else if(op<.75)t.setHazard(choice(ids),random()<.5)
      else t.setAll(random()<.5)
      if(i%13===0)await new Promise(requestAnimationFrame)
    }
    await t.loadUtopia('current-best')
    t.setWorld('utopia')
    t.setAll(true)
    const bounds=t.map.getSource('dem').bounds
    for(let i=0;i<10;i++){
      t.map.jumpTo({center:[bounds[0]+random()*(bounds[2]-bounds[0]),bounds[1]+random()*(bounds[3]-bounds[1])]})
      const pin=choice<any>(t.utopia.markers.features)
      const button=document.querySelector<HTMLButtonElement>(`.change-pin[data-id="${pin.properties.intervention_id}"]`)
      if(!button)throw new Error('Marker missing after city change')
      button.click()
      await new Promise(requestAnimationFrame)
    }
  })
  await idle(page)
  const switches=page.getByRole('switch')
  await expect(page.getByRole('switch',{checked:true})).toHaveCount(await switches.count())
  await expect(page.locator('#city-picker')).toHaveValue('current-best')
  await expect(page.locator('#utopia')).toHaveAttribute('aria-pressed','true')
  expect(await buildingData(page)).toEqual(expectedBuildings(2))
  const start=Date.now()
  const state=await page.evaluate(()=>{
    const t=(window as any).__twin
    return {world:t.world,active:t.state.active.size,head:t.utopia.state.head}
  })
  expect(Date.now()-start).toBeLessThan(2000)
  expect(state).toEqual({world:'utopia',active:await switches.count(),head:2})
  expect(errors).toEqual([])
})
