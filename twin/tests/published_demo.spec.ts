import {expect,test} from '@playwright/test'
import {existsSync,readFileSync} from 'node:fs'
import {load} from './common'

const published=new URL('../public/data/utopias/current-best/',import.meta.url)

test('the preferred published utopia opens with its saved state and audited counts',async({page})=>{
  test.skip(!existsSync(new URL('meta.json',published)),'No real utopia has been published')
  const read=(file:string)=>JSON.parse(readFileSync(new URL(file,published),'utf8'))
  const meta=read('meta.json')
  const ledger=read('ledger.json')
  const state=read('state.json')
  const errors=await load(page,'default')
  await expect(page.locator('#chat-mode')).toHaveText('Replay')
  await expect(page.locator('#city-picker')).toHaveValue(meta.slug)
  await expect(page.locator('#utopia')).toHaveAttribute('aria-pressed','true')
  await expect(page.locator('.change-pin')).toHaveCount(state.rounds[state.head-1].feature_count)
  await page.getByRole('switch',{name:'Wildfire',exact:true}).click()
  const key='hazard.wildfire.residents_in_zone'
  await expect(page.locator(`[data-source="ledger"][data-key="${key}"]`).first()).toHaveAttribute('data-value',String(ledger[key].value))
  await page.locator('#chat-open').click()
  await expect(page.locator('.chat-round')).toHaveCount(meta.rounds)
  await expect(page.locator('.chat-round').last()).toContainText(meta.head_state_ref)
  const markers=read('markers.geojson')
  const cistern=markers.features.find((f:{properties:{icon:string}})=>f.properties.icon==='cistern')
  if(cistern){
    await expect(page.locator('.change-pin[data-protection="cistern"]')).toHaveCount(2)
    await page.evaluate(id=>(window as any).__twin.openMarker(id,undefined,true),cistern.properties.intervention_id)
    const popup=page.locator('.change-popup')
    await expect(popup.getByRole('heading',{name:'Buried fire-water cistern'})).toBeVisible()
    await expect(popup.locator('.protection-steps')).toContainText('Backup-powered district pump')
    await expect(popup.locator('.unscored-badge')).toContainText('no effect on counts')
  }
  const promenade=markers.features.find((f:{properties:{icon:string}})=>f.properties.icon==='living_coast')
  if(promenade){
    await expect(page.locator('.change-pin[data-protection="access"]')).toHaveCount(38)
    await expect(page.locator('.change-pin[data-protection="tsunami"]')).toHaveCount(markers.features.filter((f:any)=>f.properties.icon==='tsunami').length)
    await page.evaluate(id=>(window as any).__twin.openMarker(id,undefined,true),promenade.properties.intervention_id)
    const popup=page.locator('.change-popup')
    await expect(popup.getByRole('heading',{name:promenade.properties.title})).toBeVisible()
    await expect(popup.locator('.protection-steps')).toContainText('fixed design boundary')
    const cropOpacity=()=>page.evaluate(()=>(window as any).__twin.map.getPaintProperty('crop-mask','fill-opacity'))
    await expect.poll(cropOpacity).toBe(1)
    await page.locator('#original').click()
    await expect.poll(cropOpacity).toBe(1)
  }
  const interchange=markers.features.find((f:{properties:{icon:string}})=>f.properties.icon==='convertible_interchange')
  if(interchange){
    await page.locator('#utopia').click()
    await expect(page.locator('.change-pin[data-protection="feeder_stop"]')).toHaveCount(19)
    await expect(page.locator('.change-pin[data-protection="convertible_interchange"]')).toHaveCount(4)
    await expect(page.locator('.change-pin[data-protection="waterfront_interchange"]')).toHaveCount(markers.features.filter((f:any)=>f.properties.icon==='waterfront_interchange').length)
    const glazingFilter=()=>page.evaluate(()=>(window as any).__twin.map.getFilter('civic-glazing'))
    await expect.poll(glazingFilter).toContainEqual(['in',['get','mode'],['literal',['always','daily']]])
    const stop=markers.features.find((f:{properties:{icon:string}})=>f.properties.icon==='feeder_stop')
    await page.evaluate(id=>(window as any).__twin.openMarker(id,undefined,true),stop.properties.intervention_id)
    const popup=page.locator('.change-popup')
    await expect(popup.locator('.protection-steps')).toContainText('recycling bin in each direction')
    await popup.getByRole('button',{name:'Show shared refuge'}).click()
    await expect(popup.getByRole('heading')).toContainText('interchange and clean-air bay')
  }
  const market=markers.features.find((f:{properties:{icon:string}})=>f.properties.icon==='terrace_market')
  if(market){
    const plaza=read('interventions.geojson').features.find((f:{id:string})=>f.id===market.properties.intervention_id)
    expect(plaza.properties.structures.filter((part:{role:string})=>part.role==='food_truck')).toHaveLength(8)
    expect(plaza.properties.structures.some((part:{role:string})=>part.role==='cinema_screen')).toBe(true)
    await page.locator('#utopia').click()
    await page.getByRole('button',{name:'Market plaza',exact:true}).click()
    const popup=page.locator('.change-popup')
    await expect(popup.getByRole('heading',{name:'Sábados en la Terraza Oeste'})).toBeVisible()
    await expect(popup).toContainText('Saturdays, 17:30–22:30')
    await popup.getByRole('button',{name:'Show shared refuge'}).click()
    await expect(popup.getByRole('heading')).toContainText('Western Terraces interchange')
    await page.locator('#original').click()
    await expect(page.getByRole('button',{name:'Market plaza',exact:true})).toBeHidden()
  }
  // A hosted replay hides the composer; a local page keeps it visible but disabled until a backend starts.
  const local=await page.evaluate(()=>['localhost','127.0.0.1','[::1]'].includes(location.hostname))
  if(local)await expect(page.locator('#send')).toBeDisabled()
  else await expect(page.locator('#composer')).toBeHidden()
  expect(errors).toEqual([])
})

test('civic commons are visible city additions with boundary evidence and shared refuges',async({page})=>{
  test.skip(!existsSync(new URL('meta.json',published)),'No city has been published')
  const meta=JSON.parse(readFileSync(new URL('meta.json',published),'utf8'))
  test.skip(meta.rounds<6,'Civic round has not been published')
  const errors=await load(page,'default')
  const picker=page.getByRole('combobox',{name:'Visit a civic commons'})
  await expect(picker).toBeVisible()
  await expect(picker.locator('option')).toHaveCount(5)
  await expect(page.locator('.change-pin[data-protection="civic_commons"]')).toHaveCount(4)
  await expect(page.locator('.change-pin[data-protection="ravine_care"]')).toHaveCount(11)
  await picker.selectOption('r6-commons-central-terraces')
  const popup=page.locator('.change-popup')
  await expect(popup.getByRole('heading',{name:'Central Terraces civic commons'})).toBeVisible()
  await expect(popup).toContainText('Care and learning commons')
  await expect(popup).toContainText('Inside shown city boundary · full footprint verified')
  await expect(popup.locator('.unscored-badge')).toContainText('no effect on counts')
  await popup.getByRole('button',{name:'Show shared refuge'}).click()
  await expect(popup.getByRole('heading')).toContainText('Central Terraces interchange')
  for(const [suffix,identity] of [
    ['western-terraces','Market and family commons'],
    ['northeastern-terraces','Daily services and food commons'],
    ['southern-terraces','Commuter and mobility commons'],
  ]){
    await picker.selectOption('r6-commons-'+suffix)
    await expect(popup).toContainText(identity)
  }
  await page.locator('#original').click()
  await expect(picker).toBeHidden()
  expect(errors).toEqual([])
})
