import maplibregl,{type Map as CityMap,type GeoJSONSource,type ExpressionSpecification} from 'maplibre-gl'
import type {City,Shapes} from './utopia-data'
import {el} from './utopia-data'

const empty:Shapes={type:'FeatureCollection',features:[]}
const colors:Record<string,string>={house:'#009E73',green:'#009E73',energy_site:'#F0E442',relocate_out:'#a1abaa',none:'#b6c4c6'}
const icons:Record<string,string>={house:'⌂',green:'✿',energy_site:'ϟ',relocate_out:'↗',none:'◇'}
const hazardColors:Record<string,string>={flood_river:'#0072B2',flood_coast:'#56B4E9',landslide:'#8C510A',wildfire:'#E69F00',quake_pga:'#CC79A7',liquefaction:'#CC79A7',hot_days:'#F0E442'}
export const changeIcon=(kind:string)=>icons[kind]??icons.none
export function mapChanges(map:CityMap,original:Shapes,showCard:(id:string,round:number,popup:boolean)=>HTMLElement,showThread:(id:string,round:number)=>void){
  const pins=new Map<string,maplibregl.Marker>()
  const clusters:maplibregl.Marker[]=[]
  let city:City|null=null,visible=false,popup:maplibregl.Popup|null=null
  let frame=0,shown:City|null=null
  map.addSource('interventions',{type:'geojson',data:empty})
  // Homes taken down in the utopia stay visible as low red ghosts.
  map.addSource('removed',{type:'geojson',data:empty})
  map.addLayer({id:'removed-ghost',type:'fill-extrusion',source:'removed',minzoom:11,paint:{
    'fill-extrusion-height':3,'fill-extrusion-color':'#E2584D','fill-extrusion-opacity':.55}},'buildings')
  const typeFilter=(...kinds:string[]):ExpressionSpecification=>['in',['get','effect_class'],['literal',kinds]]
  map.addLayer({id:'intervention-fill',type:'fill',source:'interventions',filter:['==',['geometry-type'],'Polygon'],paint:{
    'fill-color':['match',['get','effect_class'],'green','#009E73','house','#F7F7F7','energy_site','#F0E442','#8d999a'],
    'fill-opacity':['match',['get','effect_class'],'green',.43,'none',.06,.12]
  }},'buildings')
  map.addLayer({id:'intervention-line',type:'line',source:'interventions',filter:typeFilter('green','house','energy_site'),paint:{
    'line-color':['match',['get','effect_class'],'energy_site','#d9c400','#009E73'],'line-width':2.5}})
  map.addLayer({id:'intervention-dash',type:'line',source:'interventions',filter:typeFilter('relocate_out','none'),paint:{
    'line-color':['coalesce',['get','hazard_color'],'#b6c4c6'],'line-width':3,'line-dasharray':[2,1.5]}})
  map.addLayer({id:'intervention-focus',type:'line',source:'interventions',filter:['==',['get','intervention_id'],''],layout:{'line-join':'round'},paint:{'line-color':'#ffb020','line-width':4,'line-blur':.5}})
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
    if(!frame)frame=requestAnimationFrame(updateSources)
    document.querySelector<HTMLElement>('#building')!.hidden=true
    for(const point of (visible?city?.markers.features:[])??[]){
      const p=point.properties;if(!p)continue
      const button=el('button',undefined,'change-pin');button.type='button'
      button.dataset.id=String(p.intervention_id);button.dataset.round=String(p.round)
      button.style.setProperty('--pin',colors[p.effect_class]??colors.none)
      button.classList.toggle('unscored',!p.scored)
      button.ariaLabel=String(p.title)+' · round '+p.round;button.title=button.ariaLabel
      button.append(el('span',changeIcon(p.effect_class)),el('sup',String(p.round)))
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
    const interventions=data?{...data.interventions,features:data.interventions.features.map(f=>{
      const p=f.properties
      if(p?.effect_class!=='none')return f
      const hazard=(p.addresses as string[]|undefined)?.find(h=>h in hazardColors)
      return {...f,properties:{...p,hazard_color:hazard?hazardColors[hazard]:undefined}}
    })}:empty
    ;(map.getSource('footprints') as GeoJSONSource).setData(data?.buildings??original)
    ;(map.getSource('interventions') as GeoJSONSource).setData(interventions)
    ;(map.getSource('removed') as GeoJSONSource).setData(data?.removed??empty)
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
  map.on('click',['intervention-fill','intervention-line','intervention-dash'],e=>{
    const p=e.features?.[0]?.properties;if(p)select(p.intervention_id,p.round)
  })
  map.on('moveend',clusterPins)
  return {refresh,select,focus,showRound}
}
