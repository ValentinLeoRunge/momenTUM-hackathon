import maplibregl,{type Map as CityMap,type GeoJSONSource,type ExpressionSpecification} from 'maplibre-gl'
import type {City,Shapes} from './utopia-data'
import {el} from './utopia-data'

const empty:Shapes={type:'FeatureCollection',features:[]}
const colors:Record<string,string>={house:'#009E73',green:'#009E73',energy_site:'#F0E442',relocate_out:'#a1abaa',none:'#b6c4c6'}
const icons:Record<string,string>={house:'⌂',green:'✿',energy_site:'ϟ',relocate_out:'↗',none:'◇'}
const hazardColors:Record<string,string>={flood_river:'#0072B2',flood_coast:'#56B4E9',landslide:'#8C510A',wildfire:'#E69F00',quake_pga:'#CC79A7',liquefaction:'#CC79A7',hot_days:'#F0E442'}
const protection:Record<string,{icon:string;color:string}>={
  cistern:{icon:'▣',color:'#56B4E9'},
  sprinkler:{icon:'⋰',color:'#56B4E9'},
  water_link:{icon:'↝',color:'#56B4E9'},
  slope_planting:{icon:'✿',color:'#009E73'},
  rockfall_barrier:{icon:'▧',color:'#E69F00'},
  access:{icon:'↔',color:'#56B4E9'},
  rapid_bus:{icon:'⇄',color:'#56B4E9'},
  cableway:{icon:'⌁',color:'#CC79A7'},
  ravine_park:{icon:'✿',color:'#009E73'},
  refuge:{icon:'✚',color:'#F0E442'},
  microgrid:{icon:'ϟ',color:'#F0E442'},
  gravity_reserve:{icon:'▣',color:'#56B4E9'},
  drainage:{icon:'↝',color:'#56B4E9'},
  fuel_break:{icon:'✿',color:'#009E73'},
  road_hardening:{icon:'▧',color:'#E69F00'},
  tsunami:{icon:'↑',color:'#0072B2'},
  living_coast:{icon:'≈',color:'#009E73'},
  marine_energy:{icon:'≈',color:'#F0E442'},
  heat_recovery:{icon:'♨',color:'#E69F00'},
  terrace_architecture:{icon:'▥',color:'#009E73'},
  feeder_stop:{icon:'▰',color:'#56B4E9'},
  convertible_interchange:{icon:'✚',color:'#009E73'},
  waterfront_interchange:{icon:'↑',color:'#0072B2'},
  cable_station:{icon:'⌁',color:'#CC79A7'},
  flood_gate:{icon:'▱',color:'#0072B2'},
}
export const changeIcon=(kind:string)=>protection[kind]?.icon??icons[kind]??icons.none
export function mapChanges(map:CityMap,original:Shapes,showCard:(id:string,round:number,popup:boolean)=>HTMLElement,showThread:(id:string,round:number)=>void){
  const pins=new Map<string,maplibregl.Marker>()
  const clusters:maplibregl.Marker[]=[]
  let city:City|null=null,visible=false,popup:maplibregl.Popup|null=null
  let frame=0,shown:City|null=null
  let shelterMode=false
  const mode=el('button','Show clean-air mode','refuge-toggle')
  mode.type='button';mode.hidden=true;mode.setAttribute('aria-pressed','false')
  document.querySelector('#views')?.append(mode)
  map.addSource('interventions',{type:'geojson',data:empty})
  map.addSource('civic-architecture',{type:'geojson',data:empty})
  // Homes taken down in the utopia stay visible as low red ghosts.
  map.addSource('removed',{type:'geojson',data:empty})
  map.addLayer({id:'removed-ghost',type:'fill-extrusion',source:'removed',minzoom:11,paint:{
    'fill-extrusion-height':3,'fill-extrusion-color':'#E2584D','fill-extrusion-opacity':.55}},'buildings')
  const typeFilter=(...kinds:string[]):ExpressionSpecification=>['in',['get','effect_class'],['literal',kinds]]
  map.addLayer({id:'intervention-fill',type:'fill',source:'interventions',filter:['==',['geometry-type'],'Polygon'],paint:{
    'fill-color':['coalesce',['get','design_color'],['match',['get','effect_class'],'green','#009E73','house','#F7F7F7','energy_site','#F0E442','#8d999a']],
    'fill-opacity':['case',['has','design_color'],.2,['match',['get','effect_class'],'green',.43,'none',.06,.12]]
  }},'buildings')
  map.addLayer({id:'intervention-line',type:'line',source:'interventions',filter:typeFilter('green','house','energy_site'),paint:{
    'line-color':['match',['get','effect_class'],'energy_site','#d9c400','#009E73'],'line-width':2.5}})
  map.addLayer({id:'intervention-dash',type:'line',source:'interventions',filter:typeFilter('relocate_out','none'),paint:{
    'line-color':['coalesce',['get','hazard_color'],'#b6c4c6'],'line-width':3,'line-dasharray':[2,1.5]}})
  map.addLayer({id:'intervention-focus',type:'line',source:'interventions',filter:['==',['get','intervention_id'],''],layout:{'line-join':'round'},paint:{'line-color':'#ffb020','line-width':4,'line-blur':.5}})
  const architectureLayers=['civic-structures','civic-glazing'] as const
  for(const id of architectureLayers){
    map.addLayer({id,type:'fill-extrusion',source:'civic-architecture',minzoom:10.5,paint:{
      'fill-extrusion-base':['get','base_m'],
      'fill-extrusion-height':['get','top_m'],
      'fill-extrusion-color':['get','color'],
      'fill-extrusion-opacity':id==='civic-glazing' ? .64 : 1,
      'fill-extrusion-vertical-gradient':true,
    }})
  }
  function setShelterMode(on:boolean){
    shelterMode=on
    mode.textContent=on?'Show everyday mode':'Show clean-air mode'
    mode.setAttribute('aria-pressed',String(on))
    for(const id of architectureLayers)map.setFilter(id,['all',
      ['==',['get','glazed'],id==='civic-glazing'],
      ['in',['get','mode'],['literal',['always',on?'shelter':'daily']]],
    ])
  }
  setShelterMode(false)
  mode.onclick=()=>setShelterMode(!shelterMode)
  const key=(id:string,round:number)=>round+'/'+id
  function focus(id='',round=-1){
    map.setFilter('intervention-focus',['all',['==',['get','intervention_id'],id],['==',['get','round'],round]])
    for(const [k,marker] of pins)marker.getElement().classList.toggle('selected',k===key(id,round))
  }
  function select(id:string,round?:number,fly=false){
    const f=city?.markers.features.find(f=>f.properties?.intervention_id===id&&(round===undefined||f.properties.round===round))
    if(!visible||!f||!f.properties)return
    const xy=f.geometry.coordinates as [number,number],r=Number(f.properties.round)
    popup?.remove();focus(id,r)
    const content=el('div',undefined,'change-popup')
    content.dataset.interventionId=id
    content.dataset.round=String(r)
    content.append(showCard(id,r,true))
    const link=el('button','Show in chat','text-button')
    link.onclick=()=>{popup?.remove();showThread(id,r);focus(id,r)}
    content.append(link)
    popup=new maplibregl.Popup({offset:17,maxWidth:'310px',closeOnClick:false}).setLngLat(xy).setDOMContent(content).addTo(map)
    popup.on('close',()=>focus())
    if(fly)map.easeTo({center:xy,zoom:Math.max(14,map.getZoom()),duration:450})
  }
  function clear(){
    popup?.remove();popup=null
    for(const marker of pins.values())marker.remove()
    pins.clear();focus()
    clearClusters()
  }
  function clearClusters(){
    for(const marker of clusters)marker.remove()
    clusters.length=0
  }
  function clusterPins(){
    clearClusters()
    const markers=[...pins.values()]
    for(const marker of markers)marker.getElement().hidden=false
    if(!visible||map.getZoom()>=14||markers.length<2)return
    const groups:{point:maplibregl.Point;markers:maplibregl.Marker[]}[]=[]
    for(const marker of markers){
      const point=map.project(marker.getLngLat())
      const group=groups.find(g=>g.point.dist(point)<36)
      if(group)group.markers.push(marker)
      else groups.push({point,markers:[marker]})
    }
    for(const {markers:members} of groups){
      if(members.length<2)continue
      for(const marker of members)marker.getElement().hidden=true
      const button=el('button',String(members.length),'change-cluster')
      button.type='button'
      button.style.setProperty('--size',Math.round(38+Math.min(34,Math.sqrt(members.length)*9))+'px')
      button.ariaLabel=members.length+' changes · zoom in'
      const center=members[0].getLngLat()
      button.onclick=event=>{
        event.stopPropagation()
        map.easeTo({center,zoom:Math.max(14.5,map.getZoom()+1),duration:400})
      }
      clusters.push(new maplibregl.Marker({element:button,anchor:'center',opacityWhenCovered:'1'}).setLngLat(center).addTo(map))
    }
  }
  function refresh(next:City|null,on:boolean){
    if(city===next&&visible===(on&&!!next))return
    city=next;visible=on&&!!city;clear()
    mode.hidden=!visible||!city?.interventions.features.some(f=>f.properties?.design_kind==='convertible_interchange')
    if(mode.hidden)setShelterMode(false)
    if(!frame)frame=requestAnimationFrame(updateSources)
    document.querySelector<HTMLElement>('#building')!.hidden=true
    for(const point of (visible?city?.markers.features:[])??[]){
      const p=point.properties;if(!p)continue
      const button=el('button',undefined,'change-pin');button.type='button'
      button.dataset.id=String(p.intervention_id);button.dataset.round=String(p.round)
      const symbol=protection[p.icon]
      button.style.setProperty('--pin',symbol?.color??colors[p.effect_class]??colors.none)
      if(symbol)button.dataset.protection=String(p.icon)
      button.classList.toggle('unscored',!p.scored)
      button.ariaLabel=String(p.title)+' · round '+p.round;button.title=button.ariaLabel
      button.append(el('span',changeIcon(p.icon??p.effect_class)),el('sup',String(p.round)))
      const marker=new maplibregl.Marker({element:button,anchor:'center',opacityWhenCovered:'1'}).setLngLat(point.geometry.coordinates as [number,number]).addTo(map)
      pins.set(key(p.intervention_id,p.round),marker)
      button.onpointerenter=()=>focus(p.intervention_id,p.round)
      button.onpointerleave=()=>{if(!popup?.isOpen())focus()}
      button.onclick=e=>{e.stopPropagation();select(p.intervention_id,p.round)}
    }
    clusterPins()
  }
  function updateSources(){
    frame=0
    const data=visible?city:null
    if(data===shown)return
    shown=data
    const architecture:Shapes={...empty,features:data?.interventions.features.flatMap(f=>{
      const p=f.properties
      if(!Array.isArray(p?.structures))return []
      return p.structures.map(({geometry,...style})=>({type:'Feature',geometry,properties:{
        ...style,intervention_id:p.intervention_id,round:p.round,
      }}))
    })??[]}
    const interventions=data?{...data.interventions,features:data.interventions.features.map(f=>{
      const p=f.properties
      if(p?.effect_class!=='none')return f
      const hazard=(p.addresses as string[]|undefined)?.find(h=>h in hazardColors)
      const symbol=protection[p.design_kind]
      const color=symbol?.color??(hazard?hazardColors[hazard]:undefined)
      return {...f,properties:{intervention_id:p.intervention_id,round:p.round,effect_class:p.effect_class,
        hazard_color:color,...(symbol?{design_color:symbol.color}:{})}}
    })}:empty
    const gardenSites=new Set(data?.interventions.features
      .filter(f=>f.properties?.design_kind==='terrace_architecture')
      .map(f=>f.properties?.design_inputs?.housing_id))
    const homes=data?.buildings??original
    const styledHomes=gardenSites.size?{...homes,features:homes.features.map(f=>{
      const p=f.properties
      return p?.src==='design_input'&&gardenSites.has(p.intervention_id)
        ?{...f,properties:{...p,garden_terrace:true}}:f
    })}:homes
    ;(map.getSource('footprints') as GeoJSONSource).setData(styledHomes)
    ;(map.getSource('interventions') as GeoJSONSource).setData(interventions)
    ;(map.getSource('removed') as GeoJSONSource).setData(data?.removed??empty)
    ;(map.getSource('civic-architecture') as GeoJSONSource).setData(architecture)
    // Coastal design extends past the detailed terrain crop. Reveal regional imagery there.
    const hasWaterfront=data?.interventions.features.some(f=>f.properties?.design_kind==='living_coast')
    if(map.getLayer('crop-mask'))map.setPaintProperty('crop-mask','fill-opacity',hasWaterfront?.3:1)
  }
  function showRound(round:number){
    // Frame every change of one round so moved homes are visible on arrival.
    const features=city?.interventions.features.filter(f=>Number(f.properties?.round)===round)??[]
    let w=Infinity,s=Infinity,e=-Infinity,n=-Infinity
    const walk=(c:unknown):void=>{
      if(Array.isArray(c)&&typeof c[0]==='number'){const [x,y]=c as number[];w=Math.min(w,x);e=Math.max(e,x);s=Math.min(s,y);n=Math.max(n,y)}
      else if(Array.isArray(c))c.forEach(walk)
    }
    for(const f of features)if(f.geometry&&'coordinates' in f.geometry)walk(f.geometry.coordinates)
    if(!Number.isFinite(w))return
    map.fitBounds([[w,s],[e,n]],{padding:{top:80,bottom:80,left:60,right:60},pitch:55,maxZoom:16,duration:1200})
  }
  map.on('click',['intervention-fill','intervention-line','intervention-dash',...architectureLayers],e=>{
    const p=e.features?.[0]?.properties;if(p)select(p.intervention_id,p.round)
  })
  map.on('moveend',clusterPins)
  return {refresh,select,focus,showRound}
}
