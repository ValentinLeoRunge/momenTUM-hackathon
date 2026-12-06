import {evidenceValue,ledgerValue,type Ledger} from './utopia-data'
import type {Map as CityMap, ExpressionSpecification} from 'maplibre-gl'
import {neutralBuildings,HAZARD_BUILDING} from './basemap'
export type Entry={value:number|string|boolean;unit:string;source:string;call_id:string}
export type Numbers=Record<string,Entry>
export type Hazard={name:string;title:string;worst_case:string;grain_m:number;call_id:string;in_zone_rule:string}
type Overlay={coordinates:[[number,number],[number,number],[number,number],[number,number]];file:string;color:string}
const short:Record<string,string>={flood_river:'River flood',flood_coast:'Coastal flood',hot_days:'Extreme heat',quake_pga:'Quake + liquefaction',landslide:'Landslide',wildfire:'Wildfire'}
const fmt=new Intl.NumberFormat('en',{maximumFractionDigits:2})
const people=new Intl.NumberFormat('en',{maximumFractionDigits:0})
export function value(n:Numbers,key:string,places?:number){
  const el=document.createElement('span'),entry=n[key]
  if(!entry){el.textContent='—';console.warn('Missing receipt',key);return el}
  el.dataset.source='numbers';el.dataset.key=key;el.dataset.value=String(entry.value)
  el.textContent=typeof entry.value==='number'?(places===undefined?fmt.format(entry.value):entry.value.toLocaleString('en',{maximumFractionDigits:places})):String(entry.value)
  const a=document.createElement('a');a.className='receipt';a.textContent='ⓘ';a.href='https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/main/log/calls.jsonl';a.target='_blank';a.rel='noopener';a.title=entry.source+' · '+entry.call_id;a.ariaLabel='Inspect source '+a.title;el.append(a)
  return el
}
export function row(label:string,v:HTMLElement){
  const d=document.createElement('div');d.className='row';const l=document.createElement('span');l.textContent=label;d.append(l,v);return d
}
export function controls(map:CityMap,layers:Hazard[],index:Record<string,Overlay>,n:Numbers,base:string){
  const active=new Set<string>(), groups=new Map<string,Hazard[]>(), buttons=new Map<string,HTMLButtonElement>()
  for(const h of layers){const id=h.name==='liquefaction'?'quake_pga':h.name;groups.set(id,[...groups.get(id)||[],h])}
  const cards=document.querySelector<HTMLElement>('#cards')!, legend=document.querySelector<HTMLElement>('#legend')!, all=document.querySelector<HTMLButtonElement>('#all')!
  let currentLedger:Ledger|null=null
  function card(id:string,items:Hazard[]){
    const section=document.createElement('section');section.dataset.hazard=id
    const head=document.createElement('div');head.className='card-head'
    const icon=document.createElement('span');icon.className='swatch tile';icon.style.setProperty('--color',index[items[0].name].color)
    const kicker=document.createElement('small');kicker.textContent='Worst case'
    const title=document.createElement('h3');title.textContent=short[id]||id
    const text=document.createElement('div');text.append(kicker,title);head.append(icon,text);section.append(head)
    for(const h of items){
      const key='hazard.'+h.name+'.residents_in_zone'
      const original=n[key]?.value, utopia=currentLedger?.[key]?.value
      if(typeof original!=='number')continue
      const group=document.createElement('div');group.className='hazard-comparison'
      if(items.length>1){
        const label=document.createElement('h4');label.textContent=h.name==='quake_pga'?'Earthquake shaking':'Liquefaction'
        group.append(label)
      }
      const counts=document.createElement('div');counts.className='hazard-counts'
      const saved=utopia===undefined?null:Math.max(0,original-utopia)
      const savedCount=document.createElement('span')
      savedCount.textContent=saved===null?'—':people.format(saved)
      counts.append(row('People Originally Vulnerable',value(n,key,0)),
        row('People Saved in Utopia',savedCount))
      group.append(counts)
      if(utopia!==undefined&&utopia>original){
        const increase=document.createElement('p');increase.className='hazard-increase'
        increase.textContent=people.format(utopia-original)+' more people exposed in Utopia'
        group.append(increase)
      }
      section.append(group)
    }
    const details=document.createElement('details')
    const summary=document.createElement('summary');summary.textContent='Hazard details and sources'
    details.append(summary)
    const meaning=document.createElement('p');meaning.className='note'
    meaning.textContent='People saved counts the modeled reduction in exposure for each hazard. The same person can be exposed to multiple hazards.'
    details.append(meaning);section.append(details)
    for(const h of items){
      const prefix='hazard.'+h.name+'.',note=document.createElement('p');note.className='scenario';note.textContent=h.title+' · '+h.worst_case;details.append(note)
      for(const [suffix,label,round] of [['residents_in_zone','Residents in zone',0],['built_m2_in_zone','Built-up area (m²)',0],['max','Maximum ('+(n[prefix+'max']?.unit||'')+')',3],['water_level','Coastal water level (m)',3]] as const){
        if(n[prefix+suffix])details.append(row(suffix==='residents_in_zone'?'Original residents in zone':label,value(n,prefix+suffix,round)))
      }
      const residentKey=prefix+'residents_in_zone',original=Number(n[residentKey]?.value)
      if(n[residentKey]){
        const pop=n['city.residents_2025']
        const share=evidenceValue(fmt.format(100*original/Number(pop.value))+'%','Original resident share',
          'Residents in zone ÷ official population\n'+original+' · '+n[residentKey].call_id+' · '+n[residentKey].source+'\n'+pop.value+' · '+pop.call_id+' · '+pop.source)
        details.append(row(currentLedger?'Original share of residents':'Share of residents',share))
      }
      if(currentLedger){
        for(const [key,label] of [[residentKey,'Utopia residents in zone'],[prefix+'share','Utopia share of residents'],[prefix+'built_m2_in_zone','Utopia built-up area in zone (m²)']]){
          if(currentLedger[key])details.append(row(label,ledgerValue(key,currentLedger[key],currentLedger)))
        }
        if(currentLedger[residentKey]&&Number.isFinite(original)){
          const diff=currentLedger[residentKey].value-original
          const delta=evidenceValue((diff>0?'+':'')+fmt.format(diff)+' people','Exposure change from Original',
            'Utopia residents in zone − Original residents in zone\nOriginal · '+original+' · '+n[residentKey].call_id+' · '+n[residentKey].source+
            '\nOpen the Utopia resident count for the full ledger.')
          details.append(row('Change from Original',delta))
        }
        const roundKey='delta.'+residentKey
        if(currentLedger[roundKey]){
          details.append(row('Latest round change',ledgerValue(roundKey,currentLedger[roundKey],currentLedger,true)))
        }
      }
      const classes=Object.keys(n).filter(k=>k.startsWith(prefix+'class.'))
      if(classes.length){const d=document.createElement('details');d.innerHTML='<summary>Class shares</summary>';for(const k of classes)d.append(row(k.slice((prefix+'class.').length),value(n,k,4)));details.append(d)}
      const grain=document.createElement('p');grain.className='note';grain.append(h.grain_m>=5000?'Coarse grid · city-wide · ':'Source grid · ',value(n,prefix+'grain_m',0),' m');grain.title=h.call_id
      if(n[prefix+'counts']?.value)grain.append(' · Counts toward the lock ✓');details.append(grain)
    }
    return section
  }
  // Coalesce rapid changes into the final requested state before the next paint.
  let frame=0
  function render(){
    frame=0
    const tests:ExpressionSpecification[]=[],fr=document.createDocumentFragment(),swatches=document.createDocumentFragment()
    for(const [id,items] of groups){
      const on=active.has(id);buttons.get(id)!.setAttribute('aria-checked',String(on))
      for(const h of items){
        const layer='zone-'+h.name,meta=index[h.name]
        if(on){
          if(!map.getSource(layer))map.addSource(layer,{type:'image',url:base+meta.file,coordinates:meta.coordinates})
          if(!map.getLayer(layer))map.addLayer({id:layer,type:'raster',source:layer,paint:{'raster-fade-duration':0,'raster-opacity-transition':{duration:h.name.startsWith('flood')?2000:0},'raster-opacity':h.name.startsWith('flood')?0:1}},'crop-mask')
          map.setPaintProperty(layer,'raster-opacity',active.size>1?.45:1)
          tests.push(['==',['get','z_'+h.name],1])
        }else if(map.getLayer(layer)){map.removeLayer(layer);map.removeSource(layer)}
      }
      if(on){fr.append(card(id,items));const s=document.createElement('span'),dot=document.createElement('i');dot.className='swatch';dot.style.setProperty('--color',index[items[0].name].color);s.append(dot,short[id]||id);swatches.append(s)}
    }
    // New homes from accepted rounds stand out from today's city.
    const neutral=neutralBuildings()
    map.setPaintProperty('buildings','fill-extrusion-color',tests.length?['case',['any',...tests],HAZARD_BUILDING,neutral]:neutral)
    cards.replaceChildren(fr);legend.replaceChildren(swatches);all.textContent=active.size===groups.size?'Clear all hazards':'All worst cases'
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(render)}
  function setHazard(id:string,on:boolean){if(!groups.has(id))return;if(on)active.add(id);else active.delete(id);schedule()}
  function setAll(on:boolean){active.clear();if(on)for(const id of groups.keys())active.add(id);schedule()}
  for(const [id,items] of groups){
    const b=document.createElement('button');b.className='toggle';b.dataset.hazard=id;b.style.setProperty('--color',index[items[0].name].color);b.setAttribute('role','switch');b.setAttribute('aria-checked','false');b.title=items.map(h=>h.title+' · '+h.worst_case).join('\n')
    const dot=document.createElement('span');dot.className='swatch tile';dot.style.setProperty('--color',index[items[0].name].color)
    const track=document.createElement('i');track.className='track';const name=document.createElement('span');name.className='name';name.textContent=short[id]||id;b.append(dot,name,track);b.onclick=()=>setHazard(id,!active.has(id));buttons.set(id,b);document.querySelector('#switches')!.append(b)
  }
  all.disabled=false;all.onclick=()=>setAll(active.size!==groups.size)
  return {state:{active},setAll,setHazard,setLedger(ledger:Ledger|null){currentLedger=ledger;schedule()}}
}
