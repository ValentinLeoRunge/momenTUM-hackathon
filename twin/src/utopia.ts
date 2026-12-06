import type {Map as CityMap} from 'maplibre-gl'
import {row,value,type Numbers} from './hazards'
import {api,apiBase,post,liveMode,json,isLocalHost,staticBase,readCity,readFeedback,el,ledgerValue,richText,sourceValue,
  type Goal,type City,type Change,type Finding,type GoalRequest,type Issue,type Job,type Ledger,type Saved,type Shapes,type State,type World} from './utopia-data'
import {changeIcon,mapChanges} from './utopia-map'
import './utopia.css'

const $=<T extends HTMLElement=HTMLElement>(id:string)=>document.getElementById(id) as T
const wait=(ms:number)=>new Promise<void>(resolve=>setTimeout(resolve,ms))
const labels:Record<string,string>={suggested_site:'Suggested site',analyst:'From PangeAI analyst',planner:'Planner’s own idea',house:'Housing',relocate_out:'Relocation',green:'Green space',energy_site:'Energy site',none:'Design measure'}
const stages:Record<string,string>={request:'Request',feedback:'Toolkit feedback',planner:'Planner',local_checks:'Local checks',repair:'Planner repair',grading:'Toolkit grading',ledger:'Exposure ledger',locks:'Safety locks',save_state:'PangeAI state',build:'Map update'}
const plain=(v:string)=>v.replace(/_/g,' ')
const whole=new Intl.NumberFormat('en',{maximumFractionDigits:0})
const hectares=new Intl.NumberFormat('en',{maximumFractionDigits:1})
const hazardNames:Record<string,string>={wildfire:'Wildfire',landslide:'Landslide',flood_river:'River flood',flood_coast:'Coastal flood',quake_pga:'Earthquake shaking',liquefaction:'Liquefaction',hot_days:'Extreme heat'}
const metricLabel=(key:string)=>plain(key.replace(/^delta\./,'')).split('.').join(' · ')
const reason=(e:unknown):string=>e instanceof Error?e.message:typeof e==='string'?e:Array.isArray(e)?e.map(reason).join(' · '):e&&typeof e==='object'?Object.values(e).map(reason).join(' · '):String(e??'')
function hidden(id:string,yes:boolean){$(id).hidden=yes}
function selected(id:string,yes:boolean){$(id).setAttribute('aria-pressed',String(yes))}
type Geo=GeoJSON.Geometry|null
function middle(g:Geo):[number,number]|null{
  let w=Infinity,s=Infinity,e=-Infinity,n=-Infinity
  const walk=(c:unknown):void=>{
    if(Array.isArray(c)&&typeof c[0]==='number'){const [x,y]=c as number[];w=Math.min(w,x);e=Math.max(e,x);s=Math.min(s,y);n=Math.max(n,y)}
    else if(Array.isArray(c))c.forEach(walk)
  }
  if(g&&'coordinates' in g)walk(g.coordinates)
  return Number.isFinite(w)?[(w+e)/2,(s+n)/2]:null
}
function covers(g:Geo,[x,y]:[number,number]){
  // Even-odd over every ring, so holes stay outside.
  const polygons=g?.type==='Polygon'?[g.coordinates]:g?.type==='MultiPolygon'?g.coordinates:[]
  let inside=false
  for(const ring of polygons.flat())for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [xi,yi]=ring[i],[xj,yj]=ring[j]
    if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)inside=!inside
  }
  return inside
}
const roundViews=new WeakMap<City,Map<number,City>>()
// The saved city as it stood after round n, rebuilt from per-round tags and that round's own ledger.
// Removal ghosts carry no round, so a home cleared by a later round's relocation area is shown standing again.
function throughRound(c:City,n:number):City{
  if(n>=c.state.head)return c
  let cache=roundViews.get(c);if(!cache)roundViews.set(c,cache=new Map())
  const hit=cache.get(n);if(hit)return hit
  const kept=(f:GeoJSON.Feature)=>Number(f.properties?.round)<=n
  const later=c.interventions.features.filter(f=>f.properties?.effect_class==='relocate_out'&&!kept(f))
  const standing:Shapes['features']=[],ghosts:Shapes['features']=[]
  for(const f of c.removed.features){
    const point=middle(f.geometry)
    if(point&&later.some(z=>covers(z.geometry,point)))standing.push({...f,properties:{...f.properties,src:'baseline'}})
    else ghosts.push(f)
  }
  const view:City={...c,state:{head:n,rounds:c.state.rounds.slice(0,n)},ledger:n?c.state.rounds[n-1].ledger:{},
    interventions:{...c.interventions,features:c.interventions.features.filter(kept)},
    markers:{...c.markers,features:c.markers.features.filter(kept)},
    buildings:{...c.buildings,features:[...c.buildings.features.filter(f=>f.properties?.src!=='design_input'||kept(f)),...standing]},
    removed:{...c.removed,features:ghosts},history:c.history.slice(0,n)}
  cache.set(n,view)
  return view
}

export async function cityChat(map:CityMap,buildings:Shapes,baseline:Numbers,setLedger:(l:Ledger|null)=>void){
  let city:City|null=null,world:World='original',goal:Goal|null='safety',issue:string|null=null,issues:Issue[]=[]
  let busy=false,browsing=false,pending:AbortController|null=null,activeSlug='',live=false
  let saved:Saved[]=[]
  let through:number|null=null
  const rounds=$<HTMLSelectElement>('round-view')
  const shown=()=>city&&through!==null?throughRound(city,through):city
  const history=$('chat-history'),panel=$('chat-panel'),picker=$<HTMLSelectElement>('city-picker'),message=$<HTMLTextAreaElement>('message')
  const replayCache=new Map<string,City>()
  const hint=el('p',undefined,'send-hint');$('composer').append(hint)
  const reconnect=el('button','Reconnect','text-button');reconnect.type='button';reconnect.hidden=true;$('composer').append(reconnect)
  const qualityView=el('div');$('indicators').append(qualityView)
  const maps=mapChanges(map,buildings,changeCard,scrollCard)
  const related=(r:number)=>city?.history.find(h=>h.round.round===r)
  let analystTimer:number|undefined

  function citation(find:Finding){
    const card=el('div',undefined,'finding')
    card.append(el('strong',plain(find.kind)),el('p',find.text||find.place_names?.join(', ')))
    for(const [key,m] of Object.entries(find.metrics??{})){
      if(find.source==='analyst'){
        card.append(el('p',key+' · '+m.value+' '+(m.unit||'')+' · '+(m.analysis_id??find.analysis_id??''),'analyst-quote'))
      }else{
        card.append(row(plain(key),sourceValue(find.id+'.'+key,m.value,m.unit||'','finding',m.source_path+' · '+m.call_id)))
      }
    }
    if(find.place_names?.length)card.append(el('p',find.place_names.join(' · '),'note'))
    return card
  }
  function changeCard(id:string,round:number,inPopup:boolean){
    const h=related(round),f=city?.interventions.features.find(f=>f.properties?.intervention_id===id&&Number(f.properties.round)===round)
    const meta={...f?.properties,...h?.reason.interventions.find(c=>c.intervention_id===id)} as Change
    const card=el('div',undefined,'change-card')
    if(!h||!city||!meta.type){card.textContent='Change details unavailable';return card}
    const num={...baseline,...city.numbers}
    if(!inPopup){card.dataset.change=id;card.dataset.round=String(round)}
    const title=richText(meta.type,num,h.round.ledger,h.findings)
    if(inPopup||title.querySelector('button')){
      const heading=el('h3')
      heading.append(title)
      card.append(heading)
    }
    if(!inPopup){
      const button=el('button',card.childElementCount?'Show on map':undefined,'change-link')
      if(!card.childElementCount)button.append(title)
      button.onclick=()=>{setWorld('utopia');maps.select(id,round,true)}
      card.append(button)
    }
    card.append(el('div',changeIcon(meta.design_kind??meta.effect_class)+' '+(meta.design_kind?'Utopia design':(labels[meta.effect_class]||meta.effect_class)+' · '+(labels[meta.idea_source]||plain(meta.idea_source??'planner'))),'change-kind'))
    if(meta.design_inputs?.event_schedule)card.append(el('p',meta.design_inputs.event_schedule,'change-fact'))
    if(meta.design_inputs?.neighborhood_identity)card.append(el('p',meta.design_inputs.neighborhood_identity,'change-fact'))
    const why=el('p');why.append(richText(meta.rationale,num,h.round.ledger,h.findings));card.append(why)
    if(meta.design_steps?.length){
      const sequence=el('details',undefined,'protection-steps')
      sequence.open=inPopup
      const list=el('ol')
      for(const step of meta.design_steps)list.append(el('li',step))
      sequence.append(el('summary','How it works'),list)
      card.append(sequence)
    }
    const refuge=meta.design_inputs?.primary_refuge
    if(refuge){
      const link=el('button','Show shared refuge','text-button')
      link.type='button';link.onclick=()=>{setWorld('utopia');maps.select(refuge,meta.design_inputs?.primary_refuge_round??round,true)}
      card.append(link)
    }
    const people=(v:unknown)=>typeof v==='number'?whole.format(v):null
    const moved=people((meta as Record<string,unknown>).grid_residents)
    if(meta.effect_class==='house'&&people(meta.residents))card.append(el('p','Homes for '+people(meta.residents)+' people'+(meta.height_m?' · '+meta.height_m+' m tall':''),'change-fact'))
    if(meta.effect_class==='relocate_out'&&moved)card.append(el('p','About '+moved+' residents move to safer homes','change-fact'))
    // Evidence stays one click away so the thread reads as a short story.
    const more=el('details',undefined,'change-more');more.append(el('summary','Evidence'))
    const answer=el('div',undefined,'answers')
    for(const key of meta.answers_findings??[]){
      const finding=h.findings.find(f=>f.id===key)
      if(!finding)continue
      const d=el('details')
      d.append(el('summary','Answers · '+plain(finding.kind)))
      if(finding.source==='analyst'){
        d.append(el('p','PangeAI analyst screening; not a toolkit receipt','note'),el('p',finding.place_names.join(' · ')))
      }else d.append(citation(finding))
      answer.append(d)
    }
    more.append(answer)
    if(meta.boundary_check){
      const b=meta.boundary_check
      more.append(sourceValue(id+'.city_boundary',b.outside_boundary,'','boundary',
        b.local_check+' · Also locally checked against the fixed shown outline (baseline/extent.geojson) · read_sites checks the official municipality: '+b.call_id+' · '+b.source_path,
        b.outside_boundary?'Outside city boundary':'Inside shown city boundary · full footprint verified'))
    }
    const refugeTime=meta.design_inputs?.accessible_refuge_minutes_target
    if(typeof refugeTime==='number')more.append(row('Step-free refuge access · design target',
      sourceValue(id+'.refuge_access',refugeTime,'min','design_input','Design input · time to protected space including ascent and queues')))
    if(meta.effect_class==='none'){
      more.append(el('p','Design measure: not modelled by PangeAI, no effect on counts','unscored-badge'))
    }else{
      more.append(el('span',meta.effect_class==='energy_site'?'Measured siting':'Toolkit-graded','graded'))
      const receipts=meta.effects?.ledger_keys
      const keys=Array.isArray(receipts)?receipts.filter((k):k is string=>typeof k==='string'):
        Object.values(meta.effects??{}).filter((v):v is string=>typeof v==='string')
      const effects=keys.filter(k=>h.round.ledger[k]?.value!==0&&h.round.ledger[k])
      if(effects.length){
        const d=el('details',undefined,'change-effects')
        d.append(el('summary','Related round changes'))
        for(const k of effects)d.append(row(metricLabel(k),ledgerValue(k,h.round.ledger[k],h.round.ledger,true)))
        more.append(d)
      }
    }
    if(meta.effect_class==='house'){
      for(const [k,unit] of [['residents','people'],['height_m','m']] as const){
        const v=meta[k];if(typeof v==='number')more.append(row(k==='residents'?'Residents placed · design input':'Height · design input',sourceValue(id+'.'+k,v,unit,'design_input','Design input · '+id+' · '+k)))
      }
      for(const risk of h.reason.accepted_risks??[]){
        if(id===risk.intervention_id||id===`r${round}-${risk.intervention_id}`){
          const note=el('p','Accepted '+plain(risk.hazard)+' risk · ','note')
          note.append(richText(risk.reason,num,h.round.ledger,h.findings))
          more.append(note)
        }
      }
    }
    if(more.childElementCount>1)card.append(more)
    return card
  }
  function scrollCard(id:string,round:number){
    toggleChat(true)
    const node=Array.from(history.querySelectorAll<HTMLElement>('[data-change]')).find(c=>c.dataset.change===id&&c.dataset.round===String(round))
    node?.scrollIntoView({block:'nearest',behavior:'smooth'})
    node?.querySelector('button')?.focus({preventScroll:true})
  }
  function impact(ledger:Ledger){
    // Plain-language summary of what a round measurably changed.
    const lines:string[]=[]
    for(const [k,m] of Object.entries(ledger)){
      const hazard=/^delta\.hazard\.([a-z_]+)\.residents_in_zone$/.exec(k)?.[1]
      if(hazard&&Math.abs(m.value)>=.5)lines.push((hazardNames[hazard]??plain(hazard))+' zone: '+whole.format(Math.abs(m.value))+(m.value<0?' fewer':' more')+' people exposed')
      const builtHazard=/^delta\.hazard\.([a-z_]+)\.built_m2_in_zone$/.exec(k)?.[1]
      if(builtHazard&&Math.abs(m.value)>=1)lines.push((hazardNames[builtHazard]??plain(builtHazard))+' zone: '+whole.format(Math.abs(m.value))+' m²'+(m.value<0?' fewer':' more')+' buildings exposed')
    }
    const relocated=ledger['delta.population.relocated']?.value??0
    if(relocated>=.5)lines.unshift(whole.format(relocated)+' people moved to new homes')
    const green=ledger['delta.green_area']?.value??0
    if(green>0)lines.push('New green space: '+hectares.format(green/10000)+' ha')
    for(const [k,m] of Object.entries(ledger))if(/^delta\.energy\..+\.area$/.test(k)&&m.value>0)lines.push('New energy site: '+hectares.format(m.value/10000)+' ha')
    return lines
  }
  function showHistory(preserveScroll=false){
    const scroll=history.scrollTop
    history.replaceChildren()
    if(panel.hidden)return
    history.append(el('p','Plans are AI-written and checked against PangeAI data. Tap ⓘ for sources.','chat-intro'))
    const view=shown()
    if(!view?.history.length){history.append(el('p',live?'Pick Safety or Quality of living, say what to fix, and press Enter.':through===0?'Saved replay · the original city, before the first prompt.':'No saved redesign is available yet.','thread-empty'));return}
    const numbers={...baseline,...view.numbers}
    for(const h of view.history){
      const rec=h.round,req=rec.request
      const round=el('section',undefined,'chat-round');round.dataset.round=String(rec.round)
      round.append(el('small','You · Round '+rec.round+' · '+(req.goal==='safety'?'Safety':'Quality of living')),el('blockquote',req.text||plain(req.issue||'City request'),'chat-request'))
      round.append(el('small',h.reason.author??'Planner · AI-written'))
      const headline=el('h4');headline.append(richText(h.reason.reply.headline,numbers,rec.ledger,h.findings));round.append(headline)
      const effects=impact(rec.ledger)
      const list=el('ul',undefined,'impact')
      for(const line of effects.length?effects:['Measured numbers unchanged: design measures only'])list.append(el('li',line))
      round.append(list)
      const p=el('p');p.append(richText(h.reason.reply.explanation,numbers,rec.ledger,h.findings));round.append(p)
      const fly=el('button','Show this round on the map','change-link');fly.type='button'
      fly.onclick=()=>{setWorld('utopia');maps.showRound(rec.round)}
      round.append(fly)
      for(const c of h.reason.interventions)round.append(changeCard(c.intervention_id,rec.round,false))
      if(h.analystStatus==='needs_user_approval')round.append(el('p','Needs your approval in PangeAI','note'))
      else if(h.analystStatus==='running')round.append(el('p','PangeAI analyst is still working.','note'))
      // Everything technical lives behind one disclosure.
      const result=el('details',undefined,'round-result');result.append(el('summary','How we checked this'))
      const limits=el('p');limits.append('Not covered: ',richText(h.reason.reply.limits,numbers,rec.ledger,h.findings));result.append(limits)
      for(const kind of ['toolkit','analyst']){
        const findings=h.findings.filter(f=>f.source===kind)
        if(!findings.length)continue
        const details=el('details',undefined,'finding-group')
        details.append(el('summary',kind==='toolkit'?'PangeAI toolkit feedback':'PangeAI analyst ideas'))
        if(kind==='analyst')details.append(el('p','PangeAI analyst screening; not a toolkit receipt','note'))
        for(const finding of findings)details.append(citation(finding))
        result.append(details)
      }
      for(const [k,v] of Object.entries(rec.ledger).filter(([k,v])=>k.startsWith('delta.')&&v.value!==0))result.append(row(metricLabel(k),ledgerValue(k,v,rec.ledger,true)))
      const locks=h.reason.locks??rec.locks??[]
      for(const l of locks){
        const item=el('p',(l.pass===true||l.status==='pass'?'✓ ':'✕ ')+plain(l.lock)+' · ')
        item.append(richText(l.detail||l.status,numbers,rec.ledger,h.findings))
        result.append(item)
      }
      for(const [index,attempt] of (h.reason.attempts??[]).entries()){
        result.append(el('p','Attempt '+(index+1)+' · '+(attempt.violations?.join(' · ')||'Passed'),'note'))
      }
      result.append(el('p','Saved to PangeAI as '+rec.state_ref+' · '+rec.save_call_ids.join(' · '),'note'))
      round.append(result);history.append(round)
    }
    if(preserveScroll)history.scrollTop=scroll
  }
  function toggleChat(open:boolean){
    panel.hidden=!open;document.body.classList.toggle('chat-open',open);$('chat-open').setAttribute('aria-expanded',String(open))
    showHistory()
    document.dispatchEvent(new CustomEvent('chat-toggle'))
  }
  function buttons(){
    const lock=busy||browsing
    $('utopia').toggleAttribute('disabled',!shown()?.state.head)
    rounds.disabled=lock
    const send=$<HTMLButtonElement>('send')
    const missing=!live?'The local backend is not reachable. Start it with “make backend”, then press Reconnect.':
      busy?'A round is running…':browsing?'Loading city…':!goal?'Choose Safety or Quality of living.':
      !(message.value.trim()||issue)?'Type what to change, or pick a topic above.':''
    send.disabled=!!missing
    message.disabled=!live
    hint.textContent=missing&&(live||!message.value)?missing:'Enter to send · Shift+Enter for a new line'
    hint.classList.toggle('error',!live)
    reconnect.hidden=live
    for(const id of ['undo','save-utopia','reset-draft'])$(id).toggleAttribute('disabled',!live||lock||!city?.state.head)
    picker.disabled=lock
    for(const b of document.querySelectorAll<HTMLButtonElement>('[data-goal]'))b.setAttribute('aria-pressed',String(b.dataset.goal===goal))
  }
  function chips(){
    const host=$('issue-chips');host.replaceChildren()
    for(const item of issues.filter(i=>i.goal===goal)){
      const b=el('button',item.title);b.type='button';b.setAttribute('aria-pressed',String(issue===item.id))
      b.onclick=()=>{issue=issue===item.id?null:item.id;chips();buttons()};host.append(b)
    }
  }
  function setWorld(w:World){
    if(w!=='utopia'&&w!=='original')throw new Error('Unknown city version')
    const view=shown()
    world=w==='utopia'&&view?.state.head?'utopia':'original'
    selected('original',world==='original');selected('utopia',world==='utopia')
    $('city-summary').textContent=world==='original'?'Explore today’s city under each worst-case hazard.':'Explore the redesigned city under the same worst-case hazards.'
    maps.refresh(view,world==='utopia');setLedger(view?.state.head?view.ledger:null)
    qualityView.replaceChildren()
    if(world==='utopia'&&view){
      const city=view
      for(const [k,v] of Object.entries(city.ledger)){
        if(k!=='green_area'&&!k.startsWith('energy.'))continue
        const label=k==='green_area'?'Converted green area':metricLabel(k)
        const resource=k.split('.').at(-1)
        const originalKey='info.'+resource+'_mean'
        if(baseline[originalKey])qualityView.append(row('Original city mean',value(baseline,originalKey)))
        qualityView.append(row('Utopia · '+label,ledgerValue(k,v,city.ledger)))
        const delta=city.ledger['delta.'+k]
        if(delta&&!baseline[originalKey])qualityView.append(row('Latest round change',ledgerValue('delta.'+k,delta,city.ledger,true)))
      }
    }
    buttons()
  }
  function populate(){
    picker.replaceChildren()
    if(live){const draft=el('option','Working draft');draft.value='_draft';picker.append(draft)}
    for(const s of saved){
      const option=el('option',s.name);option.value=s.slug;picker.append(option)
    }
    picker.hidden=picker.length===0;picker.value=activeSlug||(live?'_draft':'')
    // Saved replays can be stepped through round by round; a live draft always shows its latest round.
    rounds.replaceChildren()
    const head=city?.state.head??0
    rounds.hidden=live||head<2
    if(!rounds.hidden){
      rounds.append(new Option('Full example utopia',''),new Option('Before the first prompt','0'))
      for(let n=1;n<head;n++)rounds.append(new Option(n===1?'After the first prompt':'After prompt '+n,String(n)))
      rounds.value=through===null?'':String(through)
    }
  }
  function showThrough(n:number|null){
    const head=city?.state.head??0
    through=n===null||!city||n>=head?null:Math.max(0,Math.floor(n))
    if(!rounds.hidden)rounds.value=through===null?'':String(through)
    setWorld(world);showHistory()
  }
  async function catalogue(){
    saved=live?await api<Saved[]>('utopias'):await json<Saved[]>(staticBase+'index.json')
    populate()
  }
  async function loadUtopia(slug:string,options:{activate?:boolean;loadSaved?:boolean}={}){
    pending?.abort()
    const request=new AbortController();pending=request;browsing=true;buttons()
    try{
      let dataSlug=slug
      if(live&&slug!=='_draft'&&options.loadSaved!==false){
        await post('utopias/'+encodeURIComponent(slug)+'/load');dataSlug='_draft'
      }
      const cached=!live&&replayCache.get(slug)
      const next=cached||await readCity(dataSlug,live,request.signal)
      if(request.signal.aborted)return
      if(!live)replayCache.set(slug,next)
      city=next;activeSlug=slug;issues=next.issues;through=null;populate()
      setWorld(options.activate!==false?'utopia':'original');chips();showHistory();watchAnalyst()
    }catch(e){if(!request.signal.aborted)throw e}
    finally{if(pending===request){browsing=false;buttons()}}
  }
  function status(text:string,error=false){$('job-progress').textContent=text;$('job-progress').classList.toggle('error',error)}
  function jobStatus(job:Job,started:number){
    const host=$('job-progress')
    host.replaceChildren()
    host.classList.toggle('error',job.stage==='failed')
    const heading=(job.stage==='done'?'Round accepted':job.stage==='failed'?'Round rejected':'Round in progress')+' · '+(job.elapsed_s??Math.floor((Date.now()-started)/1000))+' s'
    const content=job.stage==='done'?el('details'):host
    content.append(el(job.stage==='done'?'summary':'p',heading))
    const list=el('ol',undefined,'job-stages')
    const done=new Set(job.stages_done??[])
    for(const name of [...done,...(done.has(job.stage)||job.stage==='done'?[]:[job.stage])]){
      const complete=done.has(name)
      const elapsed=job.stage_times?.[name]
      const item=el('li',(complete?'✓ ':name==='failed'?'✕ ':'… ')+(stages[name]??plain(name))+(elapsed===undefined?'':' · '+elapsed+' s'))
      item.dataset.stage=name;item.dataset.status=complete?'done':name==='failed'?'failed':'current'
      list.append(item)
    }
    content.append(list)
    const messages=(job.messages??[]).map(reason).map(text=>
      text.startsWith('PangeAI analyst screening · ')?'PangeAI analyst ideas are available in the thread.':text)
    const notes=[...new Set(messages),job.relay_status,job.analyst_status==='needs_user_approval'?'Needs your approval in PangeAI':null,job.stage==='failed'?reason(job.error):null]
    for(const note of notes.filter((n):n is string=>!!n))content.append(el('p',note))
    if(content!==host)host.append(content)
  }
  function watchAnalyst(){
    window.clearTimeout(analystTimer)
    const draft=city
    if(!live||!draft?.history.some(h=>h.analystStatus==='running'))return
    analystTimer=window.setTimeout(async()=>{
      let changed=false
      for(const h of draft.history.filter(h=>h.analystStatus==='running')){
        try{
          const feedback=await readFeedback(apiBase+'/api/data/_draft/',h.round.round)
          if(city!==draft||browsing)return
          changed ||= h.analystStatus!==feedback.analyst_status||h.findings.length!==feedback.findings.length
          h.analystStatus=feedback.analyst_status
          h.findings=feedback.findings
        }catch{/* A draft replacement can briefly move the file. */}
      }
      if(city===draft){
        if(changed)showHistory(true)
        watchAnalyst()
      }
    },4000)
  }
  async function refresh(){
    const state=await api<State>('state')
    if(state.head>0){await loadUtopia('_draft');return}
    pending?.abort();city=null;through=null;activeSlug='_draft';populate();setWorld('original');showHistory();watchAnalyst()
    issues=await api<Issue[]>('issues');chips()
  }
  async function action<T>(work:()=>Promise<T>){
    if(busy||!live)throw new Error(busy?'Another request is running':'Start the local backend to edit a city')
    busy=true;buttons()
    try{return await work()}catch(e){status(reason(e),true);throw e}finally{busy=false;buttons()}
  }
  async function send(req:GoalRequest){
    if(!req.goal||!(req.issue||req.text?.trim()))throw new Error('Choose a goal and enter a request.')
    return action(async()=>{
      status('Submitting request…')
      const {job_id}=await post<{job_id:string}>('rounds',req)
      const started=Date.now()
      for(;;){
        const job=await api<Job>('jobs/'+encodeURIComponent(job_id))
        jobStatus(job,started)
        if(job.stage==='failed')return
        if(job.stage==='done')break
        await wait(900)
      }
      await refresh();message.value='';issue=null;chips();history.lastElementChild?.scrollIntoView({block:'nearest'})
      if(city?.state.head){setWorld('utopia');maps.showRound(city.state.head)}
    })
  }
  async function undo(){return action(async()=>{await post('undo');await refresh();status('Previous round restored.')})}
  async function saveUtopia(name:string){if(!name.trim())throw new Error('Enter a city name');return action(async()=>{const meta=await post<Saved>('utopias',{name:name.trim()});await catalogue();activeSlug=meta.slug;populate();status('Saved '+meta.name);return meta})}
  const handle=(f:()=>Promise<unknown>)=>{void f().catch(e=>status(reason(e),true))}
  $('chat-open').onclick=()=>toggleChat(true);$('chat-close').onclick=()=>toggleChat(false)
  $('chat-cta').onclick=()=>{toggleChat(true);if(!message.disabled)message.focus()}
  // The chat is the main feature: it opens with the page.
  toggleChat(true)
  $('original').onclick=()=>setWorld('original');$('utopia').onclick=()=>setWorld('utopia')
  picker.onchange=()=>handle(()=>loadUtopia(picker.value))
  rounds.onchange=()=>showThrough(rounds.value===''?null:Number(rounds.value))
  for(const b of document.querySelectorAll<HTMLButtonElement>('[data-goal]'))b.onclick=()=>{goal=b.dataset.goal as Goal;issue=null;chips();buttons()}
  message.oninput=buttons
  message.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$<HTMLFormElement>('composer').requestSubmit()}}
  $('composer').onsubmit=e=>{e.preventDefault();if(goal&&!$<HTMLButtonElement>('send').disabled)handle(()=>send({goal:goal!,issue,text:message.value.trim()||null,constraints:{max_relocated_share:null,keep_historic_core:false}}))}
  $('undo').onclick=()=>handle(undo)
  $('save-utopia').onclick=()=>{const name=prompt('Name this utopia');if(name?.trim())handle(()=>saveUtopia(name))}
  $('reset-draft').onclick=()=>{if(confirm('Start a new draft from the original city?'))handle(()=>action(async()=>{await post('reset');await refresh();status('Started a new draft.')}))}
  live=await liveMode()
  // Hosted replays can never reach a backend; a local page can, once it starts.
  const canConnect=!!apiBase||isLocalHost()
  function showMode(){
    $('chat-mode').textContent=live?'Live':'Replay';hidden('composer',!live&&!canConnect);hidden('draft-actions',!live);hidden('replay-help',live)
  }
  showMode()
  async function checkPlanner(){
    try{const h=await api<{planner_problem?:string|null}>('health');if(h.planner_problem)status('Planner not ready: '+h.planner_problem,true)}catch{/* Replay mode has no backend. */}
  }
  if(live)void checkPlanner()
  // A backend started after the page loads can be joined without a reload.
  // Checking only on request keeps the console free of failed probes.
  reconnect.onclick=()=>handle(async()=>{
    if(!await liveMode()){status('Still no backend at /api. Start it with “make backend”.',true);return}
    live=true;showMode();void checkPlanner()
    await catalogue();await refresh();status('Connected to the local backend.');buttons()
  })
  try{
    await catalogue()
    if(live)await refresh()
    else if(saved.length){
      const preferred=saved.find(v=>v.slug==='current-best')??saved[0]
      await loadUtopia(preferred.slug)
    }
  }catch(e){status('City data unavailable · '+reason(e),true)}
  buttons()
  return {get world(){return world},get utopia(){return city},get plannerLive(){return live},get through(){return through},setWorld,showThrough,loadUtopia,openMarker:maps.select,toggleChat,...(live?{send,undo,saveUtopia}:{})}
}
