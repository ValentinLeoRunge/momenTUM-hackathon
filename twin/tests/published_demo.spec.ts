import {expect,test} from '@playwright/test'
import {existsSync,readFileSync} from 'node:fs'
import {load} from './common'

const demo=new URL('../public/data/utopias/demo/',import.meta.url)

test('the real static demo opens by default with its saved state and audited counts',async({page})=>{
  test.skip(!existsSync(new URL('meta.json',demo)),'The real demo has not been published')
  const read=(file:string)=>JSON.parse(readFileSync(new URL(file,demo),'utf8'))
  const meta=read('meta.json')
  const ledger=read('ledger.json')
  const state=read('state.json')
  const errors=await load(page,'default')
  await expect(page.locator('#chat-mode')).toHaveText('Replay')
  await expect(page.locator('#city-picker')).toHaveValue('demo')
  await expect(page.locator('#utopia')).toHaveAttribute('aria-pressed','true')
  await expect(page.locator('.change-pin')).toHaveCount(state.rounds[state.head-1].feature_count)
  await page.getByRole('switch',{name:'Wildfire',exact:true}).click()
  const key='hazard.wildfire.residents_in_zone'
  await expect(page.locator(`[data-source="ledger"][data-key="${key}"]`).first()).toHaveAttribute('data-value',String(ledger[key].value))
  await page.locator('#chat-open').click()
  await expect(page.locator('.chat-round')).toHaveCount(meta.rounds)
  await expect(page.locator('.chat-round').last()).toContainText(meta.head_state_ref)
  // A hosted replay hides the composer; a local page keeps it visible but disabled until a backend starts.
  const local=await page.evaluate(()=>['localhost','127.0.0.1','[::1]'].includes(location.hostname))
  if(local)await expect(page.locator('#send')).toBeDisabled()
  else await expect(page.locator('#composer')).toBeHidden()
  expect(errors).toEqual([])
})
