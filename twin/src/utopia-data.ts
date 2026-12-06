import type {FeatureCollection,Geometry,GeoJsonProperties,Point} from 'geojson'
import type {Numbers} from './hazards'

export type Shapes=FeatureCollection<Geometry,GeoJsonProperties>
export type Pins=FeatureCollection<Point,GeoJsonProperties>
export type Goal='safety'|'quality'
export type World='original'|'utopia'
export type GoalRequest={goal:Goal;issue:string|null;text:string|null;constraints:{max_relocated_share:number|null;keep_historic_core:boolean}}
export type Issue={id:string;title:string;goal:Goal}
export type SourceValue={value:number;unit?:string;source_path:string;call_id?:string;analysis_id?:string}
export type Factor=SourceValue & {kind:string;round:number}
export type Metric={value:number;unit:string;terms:{sign:number;factors:Factor[]}[];formula?:string;inputs?:string[]}
export type Ledger=Record<string,Metric>
export type Finding={id:string;issue:string|null;source:'toolkit'|'analyst';kind:string;block_ids:string[];hexes:string[];place_names:string[];metrics:Record<string,SourceValue>;text?:string|null;analysis_id?:string}
export type Lock={lock:string;pass?:boolean;status?:string;detail?:string;call_ids?:string[]}
export type Round={round:number;state_ref:string;request:GoalRequest;save_call_ids:string[];ledger:Ledger;analysis_ids:string[];locks?:Lock[];status:string}
export type Change={boundary_check?:{call_id:string;source_path:string;outside_boundary:boolean;local_check:string};intervention_id:string;round:number;type:string;effect_class:string;idea_source:string;rationale?:string;answers_findings?:string[];addresses?:string[];residents?:number;height_m?:number;effects?:Record<string,unknown>;scored:boolean;design_kind?:string;design_steps?:string[];design_inputs?:{neighborhood_identity?:string;primary_refuge?:string;primary_refuge_round?:number;accessible_refuge_minutes_target?:number;event_schedule?:string}}
export type Attempt={violations?:string[];locks?:Lock[]}
export type Reasoning={author?:string;interventions:Change[];findings?:Finding[];reply:{headline:string;explanation:string;limits:string};attempts?:Attempt[];locks?:Lock[];accepted_risks?:{intervention_id:string;hazard:string;reason:string}[]}
export type History={round:Round;reason:Reasoning;findings:Finding[];analystStatus?:string}
export type State={head:number;rounds:Round[]}
export type City={slug:string;state:State;ledger:Ledger;numbers:Numbers;interventions:Shapes;markers:Pins;buildings:Shapes;removed:Shapes;history:History[];issues:Issue[]}
export type Saved={slug:string;name:string}
export type Job={stage:string;stages_done:string[];messages:unknown[];error?:unknown;elapsed_s?:number;stage_times?:Record<string,number>;relay_status?:string;analyst_status?:string}

export const formatter=new Intl.NumberFormat('en',{maximumFractionDigits:3})
export const apiBase=(import.meta.env.VITE_BACKEND_URL||'').replace(/\/$/,'')
export const staticBase=new URL(import.meta.env.BASE_URL,location.href).href+'data/utopias/'
export function isLocalHost(){return ['localhost','127.0.0.1','[::1]'].includes(location.hostname)}
export async function json<T>(url:string,init:RequestInit={}):Promise<T>{
  const response=await fetch(url,{cache:'no-store',...init})
  if(!response.ok){
    let message=response.statusText
    try{const body=await response.json();message=typeof body.detail==='string'?body.detail:message}catch{/* An HTTP error can return an HTML page. */}
    throw new Error(message||'Request failed ('+response.status+')')
  }
  return response.json()
}
export const api=<T>(path:string,init?:RequestInit)=>json<T>(apiBase+'/api/'+path,init)
export function post<T>(path:string,body?:unknown){
  return api<T>(path,{method:'POST',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)})
}
export async function liveMode(){
  if(!apiBase&&!isLocalHost())return false
  try{return (await api<{ok:boolean}>('health',{signal:AbortSignal.timeout(1500)})).ok===true}catch{return false}
}
export async function readBuildings(url:string,signal?:AbortSignal):Promise<Shapes>{
  const response=await fetch(url,{signal})
  if(!response.ok)throw new Error('Building download failed')
  const bytes=await response.arrayBuffer()
  const signature=new Uint8Array(bytes,0,Math.min(2,bytes.byteLength))
  const data=new Blob([bytes])
  // Hosts may supply Content-Encoding and let fetch decompress the response.
  if(signature[0]===0x1f&&signature[1]===0x8b){
    return new Response(data.stream().pipeThrough(new DecompressionStream('gzip'))).json()
  }
  return JSON.parse(await data.text())
}
export function readFeedback(root:string,round:number,signal?:AbortSignal){
  return json<{findings:Finding[];analyst_status?:string}>(root+'rounds/'+round+'/feedback.json',{signal})
}
export async function readCity(slug:string,live:boolean,signal:AbortSignal):Promise<City>{
  if(!/^(?:_draft|[a-z0-9]+(?:[-_][a-z0-9]+)*)$/.test(slug))throw new Error('Invalid city name')
  const root=(live?apiBase+'/api/data/':staticBase)+encodeURIComponent(slug)+'/'
  const get=<T>(file:string)=>json<T>(root+file,{signal})
  const [state,ledger,numbers,interventions,markers,buildings,issues]=await Promise.all([
    get<State>('state.json'),get<Ledger>('ledger.json'),get<Numbers>('numbers.json'),get<Shapes>('interventions.geojson'),
    get<Pins>('markers.geojson'),readBuildings(root+'buildings.geojson.gz',signal),get<Issue[]>('issues.json')
  ])
  // Only a round that cleared housing removes buildings; older utopias may lack the file.
  const none:Shapes={type:'FeatureCollection',features:[]}
  const clears=interventions.features.some(f=>f.properties?.effect_class==='relocate_out')
  const removed=clears?await get<Shapes>('removed.geojson').catch(()=>none):none
  const history=await Promise.all(state.rounds.slice(0,state.head).map(async round=>{
    const dir='rounds/'+round.round+'/'
    const [reason,feedback]=await Promise.all([get<Reasoning>(dir+'reasoning.json'),readFeedback(root,round.round,signal)])
    return {round,reason,findings:feedback.findings??reason.findings??[],analystStatus:feedback.analyst_status}
  }))
  return {slug,state,ledger,numbers,interventions,markers,buildings,removed,issues,history}
}
export function el<K extends keyof HTMLElementTagNameMap>(tag:K,text?:string,cls?:string){
  const node=document.createElement(tag)
  if(text!==undefined)node.textContent=text
  if(cls)node.className=cls
  return node
}
export function sourceValue(key:string,raw:number|string|boolean,unit:string,source:string,details:string,display?:string){
  const text=display??((typeof raw==='number'?formatter.format(raw):String(raw))+(unit?' '+unit:''))
  const span=evidenceValue(text,key,details)
  span.dataset.key=key;span.dataset.source=source;span.dataset.value=String(raw)
  return span
}
export function evidenceValue(text:string,key:string,details:string){
  const span=el('span',text,'source-value')
  const info=el('button','ⓘ','receipt info');info.type='button';info.title=details;info.ariaLabel='Show evidence for '+key
  const detail=el('span',details,'receipt-pop');detail.hidden=true
  info.onclick=event=>{event.stopPropagation();detail.hidden=!detail.hidden}
  span.append(info,detail);return span
}
function evidenceLines(key:string,metric:Metric,ledger:Ledger,seen:Set<string>):string[]{
  if(seen.has(key))return []
  seen.add(key)
  if(metric.formula&&metric.inputs){
    const explanation=metric.formula==='resident_share'?'Residents in zone ÷ official population':'Challenge eligibility threshold'
    return [explanation,...metric.inputs.flatMap(k=>ledger[k]?[k+' · '+formatter.format(ledger[k].value),...evidenceLines(k,ledger[k],ledger,seen)]:[])]
  }
  return metric.terms.map(t=>(t.sign<0?'−':'+')+' '+t.factors.map(f=>formatter.format(f.value)+' · '+(f.call_id||'Design input')+' · '+f.source_path).join(' × '))
}
export function ledgerValue(key:string,metric:Metric,ledger:Ledger={},signed=false){
  const evidence=evidenceLines(key,metric,ledger,new Set()).join('\n')
  const prefix=signed&&metric.value>0?'+':''
  const display=metric.unit==='resident fraction'?prefix+formatter.format(metric.value*100)+(signed?' pp':'%'):
    prefix+formatter.format(metric.value)+(metric.unit?' '+metric.unit:'')
  return sourceValue(key,metric.value,metric.unit,'ledger',evidence||'Ledger · '+key,display)
}
export function richText(text:string|undefined,numbers:Numbers,ledger:Ledger,findings:Finding[]){
  const node=document.createDocumentFragment()
  const re=/\{([a-z]):([^{}]+)\}/gi
  const input=String(text??'');let last=0
  for(const m of input.matchAll(re)){
    node.append(input.slice(last,m.index))
    const [,kind,key]=m
    const n=numbers[key],l=ledger[key]
    const f=findings.find(f=>key.startsWith(f.id+'.'))
    const metric=f?.metrics[key.slice((f?.id.length??0)+1)]
    if(kind==='n'&&n)node.append(sourceValue(key,n.value,n.unit,'numbers',n.source+' · '+n.call_id))
    else if(kind==='l'&&l)node.append(ledgerValue(key,l,ledger))
    else if(kind==='f'&&metric&&f?.source==='toolkit')node.append(sourceValue(key,metric.value,metric.unit||'','finding',metric.source_path+' · '+metric.call_id))
    else{node.append('—');console.warn('Unknown or unavailable evidence token',m[0])}
    last=m.index+m[0].length
  }
  node.append(input.slice(last));return node
}
