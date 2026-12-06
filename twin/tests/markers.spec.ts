import {expect,test,type Page} from '@playwright/test'
import {idle,load} from './common'
import {capture,checkSources,routeCity} from './chat-fixture'

async function scan(page:Page){
  return page.evaluate(()=>{
    const {utopia,map}=(window as any).__twin
    return utopia.markers.features.map((f:any)=>{
      const point=map.project(f.geometry.coordinates)
      const bounds=map.getContainer().getBoundingClientRect()
      return {id:f.properties.intervention_id,scored:f.properties.scored,x:point.x+bounds.left,y:point.y+bounds.top}
    }) as {id:string;scored:boolean;x:number;y:number}[]
  })
}
test('projected map markers share the resolved cards and link to their chat entries',async({page})=>{
  page.setDefaultTimeout(30_000)
  await page.setViewportSize({width:1440,height:900})
  await routeCity(page,'replay')
  const errors=await load(page,'default')
  // The chat opens with the page and covers the right of the map: close it so every pin can be clicked. 'Show in chat' reopens it.
  if(await page.locator('#chat-panel').isVisible())await page.locator('#chat-close').click()
  const cluster=page.locator('.change-cluster').first()
  await expect(cluster).toBeVisible()
  await cluster.click()
  await expect.poll(()=>page.evaluate(()=>(window as any).__twin.map.getZoom())).toBeGreaterThanOrEqual(14)
  await page.evaluate(()=>{
    const t=(window as any).__twin
    t.map.jumpTo({center:[-71.6131,-33.0629],zoom:15.8,pitch:52,bearing:-18})
  })
  await idle(page)
  const points=await scan(page)
  expect(points).toHaveLength(await page.evaluate(()=> (window as any).__twin.utopia.interventions.features.length))
  await expect(page.locator('.change-pin')).toHaveCount(points.length)
  await capture(page,'utopia_markers')
  for(const [index,point] of points.entries()){
    await page.mouse.click(point.x,point.y)
    const popup=page.locator('.change-popup')
    await expect(popup).toHaveAttribute('data-intervention-id',point.id)
    if(!point.scored)await expect(popup.locator('.unscored-badge')).toContainText('no effect on counts')
    else await expect(popup.locator('.unscored-badge')).toHaveCount(0)
    if(point.id==='move'){
      await expect(popup.locator('[data-key="risk.exposed"]').first()).toHaveAttribute('data-value','100')
      await expect(popup.locator('[data-key="delta.hazard.wildfire.residents_in_zone"]').first()).toHaveAttribute('data-value','-100')
      await capture(page,'marker_popup')
    }
    expect(await popup.textContent()).not.toMatch(/[{}]/)
    if(index<points.length-1)await page.locator('.maplibregl-popup-close-button').evaluate(button=>(button as HTMLButtonElement).click())
  }
  const last=points.at(-1)!
  await page.getByRole('button',{name:'Show in chat',exact:true}).click()
  const card=page.locator(`#chat-history [data-change="${last.id}"]`)
  await expect(card).toBeInViewport()
  await expect(card.locator('.change-link')).toBeFocused()
  await card.locator('.change-link').click()
  await expect(page.locator(`.change-pin[data-id="${last.id}"]`)).toHaveClass(/selected/)
  await expect.poll(()=>page.evaluate(()=>{
    const {map}=(window as any).__twin
    return JSON.stringify(map.getFilter('intervention-focus'))
  })).toContain(last.id)
  await checkSources(page)
  await page.locator('#chat-close').click()
  await page.evaluate(()=>{
    const t=(window as any).__twin
    t.map.stop()
    t.map.jumpTo({center:[-71.6098,-33.0634],zoom:15.8,pitch:55,bearing:-22})
    t.setAll(true)
  })
  await expect(page.locator('#cards section')).toHaveCount(await page.getByRole('switch').count())
  await page.locator('#cards').evaluate(node=>{
    node.scrollTop=(node.querySelector<HTMLElement>('[data-hazard="wildfire"]')?.offsetTop??0)-8
  })
  await capture(page,'utopia_all_hazards')
  expect(errors).toEqual([])
})
