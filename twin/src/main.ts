import maplibregl,{type LngLatBoundsLike,type LngLatLike} from 'maplibre-gl'
import {controls,row,value,type Hazard,type Numbers} from './hazards'
import './style.css'
import {cityChat} from './utopia'
import {readBuildings} from './utopia-data'
import {baseStyle,neutralBuildings} from './basemap'

const base=new URL(import.meta.env.BASE_URL,location.href).href+'data/baseline/'
async function get<T>(file:string):Promise<T>{
  const r=await fetch(base+file)
  if(!r.ok)throw new Error(file+' returned '+r.status)
  return r.json()
}
type Terrain={bounds:[number,number,number,number];extent:[number,number,number,number];minzoom:number;maxzoom:number}
type View={id:string;center:LngLatLike;label:string;zoom:number}
type OverlayIndex=Parameters<typeof controls>[2]
const loading=document.querySelector<HTMLElement>('#loading')!
async function start(){
  const [terrain,sat,n,hazards,index,views,licenses,crop]=await Promise.all([
    get<Terrain>('terrain/meta.json'),get<{coordinates:[[number,number],[number,number],[number,number],[number,number]];context:[[number,number],[number,number],[number,number],[number,number]]}>('satellite.json'),
    get<Numbers>('numbers.json'),get<Hazard[]>('hazards.json'),get<OverlayIndex>('overlays/index.json'),get<View[]>('views.json'),get<string[]>('licences.json'),get<GeoJSON.FeatureCollection>('crop.geojson')
  ])
  const residents=document.createElement('strong');residents.append(value(n,'city.residents_2025',0));document.querySelector('#population')!.append(residents,' residents')
  for(const [k,label] of [['city.green_land','Green land'],['info.solar_pvout_mean','Mean solar yield'],['info.wind_speed_100m_mean','Mean wind speed'],['info.greenness_mean','Mean greenness']]){
    if(n[k])document.querySelector('#indicators')!.append(row(label+' ('+n[k].unit+')',value(n,k)))
  }
  const style=baseStyle({crop,base,terrain,sat})
  const bounds=terrain.extent as LngLatBoundsLike
  let atOverview=true
  const map=new maplibregl.Map({container:'map',style,bounds,fitBoundsOptions:{padding:45},maxPitch:80,maxZoom:18,minZoom:9,canvasContextAttributes:{antialias:true},attributionControl:false})
  map.addControl(new maplibregl.NavigationControl({visualizePitch:true}),'bottom-right')
  const credit=document.querySelector<HTMLElement>('#credits div')!
  for(const line of licenses){const p=document.createElement('p');p.textContent=line;credit.append(p)}
  map.addControl(new maplibregl.ScaleControl({unit:'metric'}),'bottom-right')
  const loaded=new Promise<void>(resolve=>map.once('load',()=>resolve()))
  const buildings=await readBuildings(base+'buildings.geojson.gz')
  // The overview frames the city with some land around it: the box of the middle 90% of buildings,
  // widened 1.75x about its centre (between the dense core and the rural mainland extent).
  const firsts=buildings.features.flatMap(f=>{const g=f.geometry;return g.type==='Polygon'?[g.coordinates[0][0]]:g.type==='MultiPolygon'?[g.coordinates[0][0][0]]:[]})
  const xs=firsts.map(c=>c[0]).sort((a,b)=>a-b),ys=firsts.map(c=>c[1]).sort((a,b)=>a-b)
  const q=(v:number[],p:number)=>v[Math.min(v.length-1,Math.floor(v.length*p))]
  const widen=(lo:number,hi:number)=>[(lo+hi)/2-(hi-lo)*.875,(lo+hi)/2+(hi-lo)*.875]
  const [x0,x1]=widen(q(xs,.05),q(xs,.95)),[y0,y1]=widen(q(ys,.05),q(ys,.95))
  const tile=(firsts.length?[[x0,y0],[x1,y1]]:bounds) as LngLatBoundsLike
  await loaded
  map.setTerrain({source:'dem',exaggeration:1.3})
  map.addSource('footprints',{type:'geojson',data:buildings,maxzoom:16,buffer:16,tolerance:.2})
  map.addLayer({id:'buildings',type:'fill-extrusion',source:'footprints',minzoom:11,paint:{'fill-extrusion-height':['get','h'],'fill-extrusion-color':neutralBuildings(),'fill-extrusion-opacity':.95,'fill-extrusion-vertical-gradient':true}})
  const controller=controls(map,hazards,index,n,base)
  const viewButtons=new Map<string,HTMLButtonElement>()
  const overview=document.querySelector<HTMLButtonElement>('#overview')!
  function goTo(id:string){
    const v=views.find(v=>v.id===id)
    // The chat floats over the right of the map; frame everything in the part left visible.
    const chat=document.body.classList.contains('chat-open')&&innerWidth>800?document.querySelector<HTMLElement>('#chat-panel')!.offsetWidth:0
    if(v){map.flyTo({center:v.center,zoom:v.zoom,pitch:64,bearing:-18,duration:700,offset:[-chat/2,0]})}
    else if(id==='overview'){map.fitBounds(tile,{padding:{top:64,bottom:12,left:12,right:12+chat},pitch:42,bearing:0,duration:0})}
    else return
    atOverview=id==='overview'
    for(const [k,b] of viewButtons)b.classList.toggle('selected',k===id)
  }
  overview.disabled=false;overview.onclick=()=>goTo('overview');viewButtons.set('overview',overview)
  views.forEach((v,i)=>{const b=document.createElement('button');b.textContent=v.label;b.title='Fly to '+v.label+' · '+(i+1);b.onclick=()=>goTo(v.id);viewButtons.set(v.id,b);document.querySelector('#views')!.append(b)})
  // Fade the bar's right edge only while more hotspots sit past it; wheel scrolls it sideways.
  const bar=document.querySelector<HTMLElement>('#views')!
  const edge=()=>bar.classList.toggle('at-end',bar.scrollLeft+bar.clientWidth>=bar.scrollWidth-2)
  bar.addEventListener('scroll',edge,{passive:true});new ResizeObserver(edge).observe(bar);edge()
  bar.addEventListener('wheel',e=>{if(Math.abs(e.deltaY)>Math.abs(e.deltaX)&&bar.scrollWidth>bar.clientWidth){bar.scrollLeft+=e.deltaY;e.preventDefault()}},{passive:false})
  for(const b of viewButtons.values())b.addEventListener('click',()=>b.scrollIntoView({block:'nearest',inline:'nearest'}))
  document.addEventListener('keydown',e=>{if((e.target as HTMLElement)?.closest('input,textarea,select,[contenteditable]'))return;const i=Number(e.key)-1;if(views[i]&&!e.ctrlKey&&!e.metaKey&&!e.altKey)goTo(views[i].id)})
  goTo('overview')
  map.on('click','buildings',e=>{
    const props=e.features?.[0]?.properties;if(!props)return
    const panel=document.querySelector<HTMLElement>('#building')!;panel.replaceChildren()
    const close=document.createElement('button');close.className='icon-button';close.textContent='×';close.ariaLabel='Close building details';close.onclick=()=>{panel.hidden=true}
    const kicker=document.createElement('small');kicker.textContent='Building'
    const title=document.createElement('h3');title.textContent=props.h+' m tall'
    const source:Record<string,string>={footprint:'footprint measurement',ghsl_100m:'GHSL grid estimate',default_6m:'default assumption',design_input:'design input'}
    panel.append(close,kicker,title)
    const info=document.createElement('p');info.textContent='Height · '+source[props.h_src]+'. Ground elevation '+props.ground_m+' m.';panel.append(info)
    const tags=hazards.filter(h=>props['z_'+h.name]).map(h=>h.title)
    const chips=document.createElement('div');chips.className='tags'
    for(const t of tags.length?tags:['Outside mapped zones']){const c=document.createElement('span');c.textContent=t;chips.append(c)}
    panel.append(chips);const foot=document.createElement('p');foot.className='note';foot.textContent='Zone tags are for display. Open the hazard card for exposure receipts.';panel.append(foot);panel.hidden=false
  })
  const twin={map,ready:false,...controller,numbers:n,goTo}
  Object.assign(window,{__twin:twin})
  const idle=new Promise<void>(resolve=>map.once('idle',()=>resolve()))
  const chat=await cityChat(map,buildings,n,controller.setLedger)
  Object.defineProperties(twin,Object.getOwnPropertyDescriptors(chat))
  // The chat opens with the page and covers the right of the map: refit when it opens or closes at overview.
  map.on('dragstart',()=>{atOverview=false})
  document.addEventListener('city-focus',()=>{atOverview=false})
  document.addEventListener('chat-toggle',()=>{if(atOverview)goTo('overview')})
  goTo('overview')
  await idle
  twin.ready=true;loading.hidden=true
}
start().catch(e=>{loading.textContent='Could not load the atlas. '+e.message;console.error(e)})
