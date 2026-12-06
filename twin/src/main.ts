import maplibregl,{type StyleSpecification,type LngLatBoundsLike,type LngLatLike} from 'maplibre-gl'
import {controls,row,value,type Hazard,type Numbers} from './hazards'
import './style.css'
import {cityChat} from './utopia'
import {readBuildings} from './utopia-data'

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
  const [terrain,sat,n,hazards,index,views,licenses]=await Promise.all([
    get<Terrain>('terrain/meta.json'),get<{coordinates:[[number,number],[number,number],[number,number],[number,number]];context:[[number,number],[number,number],[number,number],[number,number]]}>('satellite.json'),
    get<Numbers>('numbers.json'),get<Hazard[]>('hazards.json'),get<OverlayIndex>('overlays/index.json'),get<View[]>('views.json'),get<string[]>('licences.json')
  ])
  const residents=document.createElement('strong');residents.append(value(n,'city.residents_2025',0));document.querySelector('#population')!.append(residents,' residents')
  for(const [k,label] of [['city.green_land','Green land'],['info.solar_pvout_mean','Mean solar yield'],['info.wind_speed_100m_mean','Mean wind speed'],['info.greenness_mean','Mean greenness']]){
    if(n[k])document.querySelector('#indicators')!.append(row(label+' ('+n[k].unit+')',value(n,k)))
  }
  const style:StyleSpecification={version:8,sources:{
    dem:{type:'raster-dem',tiles:[base+'terrain/{z}/{x}/{y}.png'],tileSize:256,minzoom:terrain.minzoom,maxzoom:terrain.maxzoom,bounds:terrain.bounds,encoding:'mapbox'},
    context:{type:'image',url:base+'context.jpg',coordinates:sat.context},
    scene:{type:'image',url:base+'satellite.jpg',coordinates:sat.coordinates},
    extent:{type:'geojson',data:base+'extent.geojson'},
    roads:{type:'geojson',data:base+'roads.geojson'},
    waterways:{type:'geojson',data:base+'waterways.geojson'}
  },layers:[
    {id:'basemap',type:'background',paint:{'background-color':'#28404b'}},
    {id:'context',type:'raster',source:'context',paint:{'raster-fade-duration':0}},
    {id:'satellite',type:'raster',source:'scene',paint:{'raster-fade-duration':0}},
    {id:'relief',type:'hillshade',source:'dem',paint:{'hillshade-exaggeration':.15}},
    {id:'roads',type:'line',source:'roads',minzoom:13,paint:{'line-color':'#eadab1','line-width':1,'line-opacity':.55}},
    {id:'waterways',type:'line',source:'waterways',paint:{'line-color':'#87d9ec','line-width':1}},
    {id:'outline',type:'line',source:'extent',paint:{'line-color':'#ffffff','line-width':1.4,'line-opacity':.8}}
  ]}
  const bounds=terrain.extent as LngLatBoundsLike
  const map=new maplibregl.Map({container:'map',style,bounds,fitBoundsOptions:{padding:45},maxPitch:80,maxZoom:18,minZoom:9,canvasContextAttributes:{antialias:true},attributionControl:false})
  map.addControl(new maplibregl.NavigationControl({visualizePitch:true}),'top-left')
  const credit=document.querySelector<HTMLElement>('#credits div')!
  for(const line of licenses){const p=document.createElement('p');p.textContent=line;credit.append(p)}
  map.addControl(new maplibregl.ScaleControl({unit:'metric'}),'bottom-right')
  const loaded=new Promise<void>(resolve=>map.once('load',()=>resolve()))
  const buildings=await readBuildings(base+'buildings.geojson.gz')
  await loaded
  map.setTerrain({source:'dem',exaggeration:1.3})
  map.addSource('footprints',{type:'geojson',data:buildings,maxzoom:16,buffer:16,tolerance:.2})
  map.addLayer({id:'buildings',type:'fill-extrusion',source:'footprints',minzoom:11,paint:{'fill-extrusion-height':['get','h'],'fill-extrusion-color':['case',['==',['get','h_src'],'design_input'],'#3DDC97','#D9D9D9'],'fill-extrusion-opacity':.91,'fill-extrusion-vertical-gradient':true}})
  const controller=controls(map,hazards,index,n,base)
  const viewButtons=new Map<string,HTMLButtonElement>()
  const overview=document.querySelector<HTMLButtonElement>('#overview')!
  function goTo(id:string){
    const v=views.find(v=>v.id===id)
    if(v){map.flyTo({center:v.center,zoom:v.zoom,pitch:64,bearing:-18,duration:700})}
    else if(id==='overview'){map.fitBounds(bounds,{padding:38,pitch:55,bearing:0,duration:0})}
    else return
    for(const [k,b] of viewButtons)b.classList.toggle('selected',k===id)
  }
  overview.disabled=false;overview.onclick=()=>goTo('overview');viewButtons.set('overview',overview)
  views.forEach((v,i)=>{const b=document.createElement('button');b.textContent=v.label;b.title='Fly to '+v.label+' · '+(i+1);b.onclick=()=>goTo(v.id);viewButtons.set(v.id,b);document.querySelector('#views')!.append(b)})
  document.addEventListener('keydown',e=>{if((e.target as HTMLElement)?.closest('input,textarea,select,[contenteditable]'))return;const i=Number(e.key)-1;if(views[i]&&!e.ctrlKey&&!e.metaKey&&!e.altKey)goTo(views[i].id)})
  goTo('overview')
  map.on('click','buildings',e=>{
    const props=e.features?.[0]?.properties;if(!props)return
    const panel=document.querySelector<HTMLElement>('#building')!;panel.replaceChildren()
    const close=document.createElement('button');close.textContent='×';close.ariaLabel='Close building details';close.onclick=()=>{panel.hidden=true}
    const title=document.createElement('h3');title.textContent='Building'
    const source:Record<string,string>={footprint:'footprint measurement',ghsl_100m:'GHSL grid estimate',default_6m:'default assumption',design_input:'design input'}
    panel.append(close,title);const info=document.createElement('p');info.textContent='Height '+props.h+' m · '+source[props.h_src]+'. Ground elevation '+props.ground_m+' m.';panel.append(info)
    const tags=hazards.filter(h=>props['z_'+h.name]).map(h=>h.title)
    panel.append(tags.join(' · ')||'Outside mapped zones');const foot=document.createElement('p');foot.className='note';foot.textContent='Zone tags are for display. Open the hazard card for exposure receipts.';panel.append(foot);panel.hidden=false
  })
  const twin={map,ready:false,...controller,numbers:n,goTo}
  Object.assign(window,{__twin:twin})
  const idle=new Promise<void>(resolve=>map.once('idle',()=>resolve()))
  const chat=await cityChat(map,buildings,n,controller.setLedger)
  Object.defineProperties(twin,Object.getOwnPropertyDescriptors(chat))
  await idle
  twin.ready=true;loading.hidden=true
}
start().catch(e=>{loading.textContent='Could not load the atlas. '+e.message;console.error(e)})
