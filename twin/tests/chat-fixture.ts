import {expect,type Page} from '@playwright/test'
import {readFileSync} from 'node:fs'
import {gzipSync} from 'node:zlib'
import {idle,qa} from './common'

const fixture = <T = any>(name:string):T =>
  JSON.parse(readFileSync(new URL('../../tests/fixtures/'+name,import.meta.url),'utf8'))
const snapshot = <T = any>(name:string):T => fixture('utopia/'+name)
const wildfire='hazard.wildfire.residents_in_zone'
const delta='delta.'+wildfire
const initialIssues=fixture('issues.json')
const pins=snapshot('markers.geojson')
const interventions=snapshot('interventions.geojson')
const reasons=[snapshot('rounds/1/reasoning.json'),snapshot('rounds/2/reasoning.json')]
const feedback=[snapshot('rounds/1/feedback.json'),snapshot('rounds/2/feedback.json')]
const originalState=snapshot('state.json')
const oneBuildings=snapshot('buildings.geojson')
const slab=oneBuildings.features[0]
const ring=slab.geometry.coordinates[0] as [number,number][]
const west=Math.min(...ring.map(xy=>xy[0]))
const south=Math.min(...ring.map(xy=>xy[1]))
oneBuildings.features=Array.from({length:4},(_,i)=>{
  const left=west+.00026+i*.0004
  const bottom=south+.00038
  const right=left+.00019
  const top=bottom+.00098
  return {...slab,id:slab.id+'_'+i,geometry:{type:'Polygon',coordinates:[[[left,bottom],[right,bottom],[right,top],[left,top],[left,bottom]]]}}
})
const twoBuildings=structuredClone(oneBuildings)
// A distinct second snapshot catches stale map data when only the thread has changed.
const additional=structuredClone(twoBuildings.features[0])
additional.id='fixture_second_footprint'
for(const ring of additional.geometry.coordinates)for(const coordinate of ring)coordinate[1]+=.0008
twoBuildings.features.push(additional)

const bypass=structuredClone(interventions.features[0])
bypass.id='escape'
for(const ring of bypass.geometry.coordinates)for(const coordinate of ring)coordinate[1]+=.0028
bypass.properties={...bypass.properties,type:'Hillside escape path',intervention_id:bypass.id,effect_class:'none',
  scored:false,idea_source:'analyst'}
interventions.features.push(bypass)
const escape=structuredClone(pins.features[0])
escape.id=bypass.id
escape.geometry.coordinates[1]+=.0028
escape.properties={...bypass.properties,title:bypass.properties.type,icon:'none'}
pins.features.push(escape)
reasons[0].interventions.push({...bypass.properties,rationale:'Connect the places identified in the screening.',answers_findings:['access']})
reasons[0].interventions[0].rationale='The finding counts {f:risk.exposed}. The planned change is {l:'+delta+'}.'
reasons[0].interventions[0].effects={ledger_keys:[delta],measurements:{},residents_placed:null}
Object.assign(reasons[0].interventions[1],{height_m:12,residents:100})
reasons[0].reply.explanation='Keep the city population at {n:city.residents_2025}. Optional reading: {n:unavailable}.'
feedback[0].findings[1].place_names=['Cerro Ramaditas']
const baseline=fixture('../../twin/public/data/baseline/numbers.json')
const exposure=baseline[wildfire]
const population='city.residents_2025'
const cityPopulation=baseline[population]
const baselineTerm=(entry:any)=>({sign:1,factors:[{
  value:entry.value,kind:'pangeai',call_id:entry.call_id,source_path:entry.source.split(': ')[1],round:0
}]})
for(const round of originalState.rounds){
  const removal=round.ledger[wildfire].terms[1]
  round.ledger[wildfire].terms[0]=baselineTerm(exposure)
  round.ledger[wildfire].value=exposure.value-removal.factors[0].value
  round.ledger[population]={value:cityPopulation.value,unit:'people',terms:[baselineTerm(cityPopulation)]}
  round.ledger['hazard.wildfire.share']={value:round.ledger[wildfire].value/cityPopulation.value,
    unit:'resident fraction',terms:[],formula:'resident_share',inputs:[wildfire,population]}
  round.ledger[delta]={value:round.round===1?-removal.factors[0].value:0,unit:'people',terms:round.round===1?[removal]:[]}
  round.feature_count++
  reasons[round.round-1].locks=['geometry','inside','everyone_stays','safe_housing','no_worse','goal_met','challenge']
    .map(lock=>({lock,status:'pass',detail:'Fixture check passed',call_ids:['fixture-toolkit']}))
}
const originalMeta=fixture('index.json')[0]
type Request={goal:string;issue:string|null;text:string|null;constraints:unknown}
type Mode='live'|'replay'
type RoundNumber=0|1|2
const stages=['request','feedback','planner','local_checks','grading','ledger','locks','save_state','build']
export const rejection='Safe housing failed on the submitted site.'
const blank={head:0,rounds:[]}
function state(head:RoundNumber,requests:Request[]=[]){
  const copy=structuredClone(originalState)
  copy.head=head
  requests.forEach((req,i)=>{if(copy.rounds[i])copy.rounds[i].request=req})
  return head?copy:blank
}

export async function routeCity(page:Page,mode:Mode){
  let head:RoundNumber=0
  let requests:Request[]=[]
  let jobId=0,fail=false
  let firstFeedbackReads=0
  const jobs=new Map<string,{poll:number;fail:boolean}>()
  const saved=new Map([
    ['archive',{head:1 as RoundNumber,requests:[] as Request[],meta:{...originalMeta,slug:'archive',name:'First fixture round',rounds:1}}],
    ['current-best',{head:2 as RoundNumber,requests:[] as Request[],meta:{...originalMeta,slug:'current-best',name:'Fixture current best'}}]
  ])
  const posted:Request[]=[]
  function cityFile(slug:string,path:string){
    const source=slug==='_draft'?{head,requests}:saved.get(slug)
    if(!source||!source.head)return
    const doc=state(source.head,source.requests)
    const ledger=doc.rounds[source.head-1].ledger
    const select=(a:any)=>({...a,features:a.features.filter((f:any)=>f.properties.round<=source.head)})
    if(path==='state.json')return doc
    if(path==='ledger.json')return ledger
    if(path==='numbers.json')return snapshot('numbers.json')
    if(path==='issues.json')return initialIssues
    if(path==='buildings.geojson'||path==='buildings.geojson.gz')return source.head===1?oneBuildings:twoBuildings
    if(path==='interventions.geojson')return select(interventions)
    if(path==='markers.geojson')return select(pins)
    if(path==='removed.geojson')return {type:'FeatureCollection',features:[]}
    const roundFile=path.match(/^rounds\/([12])\/(request|feedback|reasoning)\.json$/)
    if(!roundFile)return
    const index=Number(roundFile[1])-1
    if(roundFile[2]==='feedback'){
      if(mode==='live'&&index===0&&firstFeedbackReads++===0){
        return {...feedback[0],analyst_status:'running',
          findings:feedback[0].findings.filter((f:any)=>f.source==='toolkit')}
      }
      return {...feedback[index],analyst_status:'completed'}
    }
    if(roundFile[2]==='request')return doc.rounds[index].request
    return reasons[index]
  }
  await page.route(/\/(api\/|data\/utopias\/)/,async route=>{
    const {pathname}=new URL(route.request().url())
    const method=route.request().method()
    const path=pathname.replace(/^.*?\/(api\/|data\/utopias\/)/,'')
    const json=(body:any,status=200)=>route.fulfill({json:body,status})
    if(path==='health')return mode==='live'?json({ok:true}):route.abort('aborted')
    if(path==='issues')return json(initialIssues)
    if(path==='utopias'||path==='index.json'){
      if(method==='GET')return json([...saved.values()].map(x=>x.meta).sort((a,b)=>a.slug.localeCompare(b.slug)))
      const {name}=route.request().postDataJSON()
      const slug=String(name).toLowerCase().replace(/\s+/g,'-')
      const meta={...originalMeta,name,slug,rounds:head,head_state_ref:'fixture-state-'+head}
      saved.set(slug,{meta,head,requests:[...requests]})
      return json(meta)
    }
    const load=path.match(/^utopias\/([^/]+)\/load$/)
    if(load){
      const record=saved.get(load[1])
      if(!record)return json({detail:'Unknown utopia'},404)
      head=record.head;requests=[...record.requests]
      return json(state(head,requests))
    }
    if(path==='state')return json(state(head,requests))
    if(path==='undo'){head=Math.max(0,head-1) as RoundNumber;requests=requests.slice(0,head);return json(state(head,requests))}
    if(path==='reset'){head=0;requests=[];return json(blank)}
    if(path==='rounds'){
      posted.push(route.request().postDataJSON())
      const id='fixture-job-'+(++jobId)
      jobs.set(id,{poll:0,fail})
      fail=false
      return json({job_id:id},202)
    }
    if(path.startsWith('jobs/')){
      const job=jobs.get(path.slice(5))!
      const count=++job.poll
      if(count===1)return json({stage:'grading',stages_done:stages.slice(0,4),messages:[],
        relay_status:'Waiting for PangeAI relay',elapsed_s:.2})
      if(job.fail)return json({stage:'failed',stages_done:stages.slice(0,4),messages:[],error:rejection,elapsed_s:.5})
      if(count===2){
        head=Math.min(2,head+1) as RoundNumber
        requests[head-1]=posted.at(-1)!
      }
      return json({stage:'done',stages_done:stages,messages:[],elapsed_s:.5})
    }
    const index=path.replace(/^data\//,'').indexOf('/')
    if(index>=0){
      const file=path.replace(/^data\//,'')
      const body=cityFile(file.slice(0,index),file.slice(index+1))
      if(body!==undefined){
        if(file.endsWith('.gz'))return route.fulfill({body:gzipSync(JSON.stringify(body)),contentType:'application/gzip'})
        return json(body)
      }
    }
    return json({detail:'Unavailable fixture file'},404)
  })
  return {posted,failNext:()=>{fail=true}}
}

export function expectedBuildings(round:1|2){return round===1?oneBuildings:twoBuildings}
export const expectedStages=stages
export const buildingData=(page:Page)=>page.evaluate(async()=>{
  const data=await (window as any).__twin.map.getSource('footprints').getData()
  // During a toggle the previous data can still be the full baseline.
  return data.features.length<1000?data:null
})
export const world=(page:Page)=>page.evaluate(()=>(window as any).__twin.world)
export const openChat=(page:Page)=>page.locator('#chat-open').click()
export async function capture(page:Page,name:string){
  if(process.env.C6_QA==='1'){
    await idle(page)
    await page.screenshot({path:qa(name),animations:'disabled'})
  }
}

export async function checkSources(page:Page){
  const values=await page.evaluate(()=>{
    const twin=(window as any).__twin,city=twin.utopia
    const exact=(entry:any)=>entry===undefined?undefined:String(entry.value)
    return Array.from(document.querySelectorAll<HTMLElement>('[data-key]'),node=>{
      const {key,source,value}=node.dataset
      const round=Number(node.closest<HTMLElement>('[data-round]')?.dataset.round)
      const history=city.history.find((h:any)=>h.round.round===round)
      let expected:string|undefined
      if(source==='numbers')expected=exact(city.numbers[key!]??twin.numbers[key!])
      if(source==='ledger'){
        const recorded=history?.round.ledger??city.ledger
        expected=exact(recorded[key!])
        if(expected===undefined&&key?.startsWith('delta.')&&key.endsWith('.total')){
          const metric=key.slice(6,-6)
          if(recorded[metric])expected=String(recorded[metric].value-twin.numbers[metric].value)
        }
      }
      if(source==='finding'||source==='toolkit'){
        const h=history??city.history[0]
        const find=h.findings.find((f:any)=>key?.startsWith(f.id+'.'))
        expected=exact(find?.metrics[key!.slice(find.id.length+1)]??city.numbers[key!])
      }
      if(source==='design_input'||source==='design'){
        const changes=history?[...history.reason.interventions]:city.history.flatMap((h:any)=>h.reason.interventions)
        const dot=key?.lastIndexOf('.')??-1
        const change=changes.find((c:any)=>c.intervention_id===key?.slice(0,dot))
        if(change&&dot>=0&&key)expected=String(change[key.slice(dot+1)])
      }
      return {key,source,value,expected}
    })
  })
  expect(values.length).toBeGreaterThan(15)
  expect(values.filter(row=>row.value!==row.expected||row.expected===undefined)).toEqual([])
}
