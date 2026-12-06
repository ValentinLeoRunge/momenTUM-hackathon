import type {Map as CityMap,StyleSpecification,ExpressionSpecification,SkySpecification} from 'maplibre-gl'

// Two looks for the same local files: a clean vector "map" (default) and the
// Sentinel-2 "satellite" drape. Everything is drawn from data/baseline only.
export type Basemap='map'|'satellite'
type Corners=[[number,number],[number,number],[number,number],[number,number]]
type Sources={base:string;terrain:{bounds:[number,number,number,number];minzoom:number;maxzoom:number};sat:{coordinates:Corners;context:Corners}}

const stored=(()=>{try{return localStorage.getItem('qv-basemap')}catch{return null}})()
let current:Basemap=stored==='satellite'?'satellite':'map'
export const basemap=()=>current

export const HAZARD_BUILDING='#e5484d'
/** Neutral extrusion colour: height-shaded on the vector map, flat grey on satellite. */
export function neutralBuildings():ExpressionSpecification{
  if(current==='satellite')return ['case',['==',['get','h_src'],'design_input'],'#F7F7F7','#D9D9D9']
  return ['case',['==',['get','h_src'],'design_input'],'#ffffff',
    ['interpolate',['linear'],['to-number',['get','h'],6],3,'#dfe4e6',12,'#cdd5d9',30,'#b6c2c8',60,'#97a7af']]
}

// Road width scales with zoom so streets stay crisp and legible close up.
const roadClass:ExpressionSpecification=['match',['get','class'],
  ['motorway','trunk'],1.7,['primary','secondary'],1.35,'tertiary',1.15,
  ['residential','living_street','unclassified','unknown','pedestrian'],.95,'service',.65,.45]
const width=(scale:number):ExpressionSpecification=>['interpolate',['exponential',1.7],['zoom'],
  10,['*',roadClass,.35*scale],13,['*',roadClass,1.1*scale],16,['*',roadClass,5*scale],18,['*',roadClass,15*scale]]
const minor:ExpressionSpecification=['in',['get','class'],['literal',['footway','path','steps','track','cycleway','bridleway']]]
const major:ExpressionSpecification=['in',['get','class'],['literal',['motorway','trunk','primary','secondary']]]

const looks:Record<Basemap,{show:string[];sky:SkySpecification;paint:Record<string,Record<string,unknown>>}>={
  map:{
    show:['relief-color','road-casing','road-fill','road-path'],
    sky:{'sky-color':'#d6eaf0','horizon-color':'#f3f7f7','fog-color':'#eef3f3','fog-ground-blend':.55,'horizon-fog-blend':.7,'sky-horizon-blend':.6,'atmosphere-blend':0},
    paint:{
      basemap:{'background-color':'#e9eeee'},
      context:{'raster-saturation':-1,'raster-contrast':-.45,'raster-brightness-min':.8,'raster-brightness-max':1,'raster-opacity':1},
      relief:{'hillshade-exaggeration':.62,'hillshade-shadow-color':'#5a7076','hillshade-highlight-color':'#ffffff','hillshade-accent-color':'#7f9398'},
      waterways:{'line-color':'#93c6d9'},
      outline:{'line-color':'#0e7c86','line-opacity':.75},
      buildings:{'fill-extrusion-opacity':1}
    }
  },
  satellite:{
    show:['satellite','road-sat'],
    sky:{'sky-color':'#a9cadb','horizon-color':'#e2eaec','fog-color':'#cfdadd','fog-ground-blend':.6,'horizon-fog-blend':.6,'sky-horizon-blend':.7,'atmosphere-blend':0},
    paint:{
      basemap:{'background-color':'#28404b'},
      context:{'raster-saturation':.1,'raster-contrast':.08,'raster-brightness-min':0,'raster-brightness-max':1,'raster-opacity':1},
      relief:{'hillshade-exaggeration':.18,'hillshade-shadow-color':'#000000','hillshade-highlight-color':'#ffffff','hillshade-accent-color':'#000000'},
      waterways:{'line-color':'#87d9ec'},
      outline:{'line-color':'#ffffff','line-opacity':.85},
      buildings:{'fill-extrusion-opacity':.93}
    }
  }
}
const toggled=['satellite','relief-color','road-casing','road-fill','road-path','road-sat']

export function baseStyle({base,terrain,sat}:Sources):StyleSpecification{
  const look=looks[current]
  const style:StyleSpecification={version:8,
    light:{anchor:'map',position:[1.4,210,35],color:'#ffffff',intensity:.42},
    sky:look.sky,
    sources:{
      dem:{type:'raster-dem',tiles:[base+'terrain/{z}/{x}/{y}.png'],tileSize:256,minzoom:terrain.minzoom,maxzoom:terrain.maxzoom,bounds:terrain.bounds,encoding:'mapbox'},
      context:{type:'image',url:base+'context.jpg',coordinates:sat.context},
      scene:{type:'image',url:base+'satellite.jpg',coordinates:sat.coordinates},
      extent:{type:'geojson',data:base+'extent.geojson'},
      roads:{type:'geojson',data:base+'roads.geojson',maxzoom:16,tolerance:.25},
      waterways:{type:'geojson',data:base+'waterways.geojson'}
    },layers:[
      {id:'basemap',type:'background',paint:{}},
      {id:'context',type:'raster',source:'context',paint:{'raster-fade-duration':0}},
      {id:'satellite',type:'raster',source:'scene',paint:{'raster-fade-duration':0,'raster-saturation':.12,'raster-contrast':.08}},
      // Elevation tint: sea below 0.5 m, warm paper on land, slightly darker on the hills.
      {id:'relief-color',type:'color-relief',source:'dem',paint:{'color-relief-opacity':1,'color-relief-color':['interpolate',['linear'],['elevation'],
        -20,'#b9d7e2',0.4,'#c6dfe7',0.6,'#f3f2ec',100,'#ecebe2',300,'#e2e3d6',600,'#d6d9ca']}},
      {id:'relief',type:'hillshade',source:'dem',paint:{'hillshade-illumination-anchor':'map','hillshade-illumination-direction':315}},
      {id:'waterways',type:'line',source:'waterways',paint:{'line-width':['interpolate',['linear'],['zoom'],12,1,17,5]}},
      {id:'road-path',type:'line',source:'roads',minzoom:14,filter:minor,layout:{'line-cap':'round'},paint:{'line-color':'#97a4a8','line-width':['interpolate',['linear'],['zoom'],14,.6,18,2.2],'line-dasharray':[2,1.6]}},
      {id:'road-casing',type:'line',source:'roads',minzoom:11,filter:['!',minor],layout:{'line-cap':'round','line-join':'round'},paint:{
        'line-color':['case',major,'#d1ad6a','#bcc5c9'],'line-gap-width':width(1),'line-width':['interpolate',['linear'],['zoom'],13,0,14,.8,16,1.2,18,1.8]}},
      {id:'road-fill',type:'line',source:'roads',minzoom:10,filter:['!',minor],layout:{'line-cap':'round','line-join':'round'},paint:{
        'line-color':['interpolate',['linear'],['zoom'],11,['case',major,'#dcae5c','#a7b2b6'],13.5,['case',major,'#f4cf8a','#ffffff'],15,['case',major,'#fde3ad','#ffffff']],'line-width':width(1)}},
      {id:'road-sat',type:'line',source:'roads',minzoom:12,layout:{'line-cap':'round','line-join':'round'},paint:{
        'line-color':['case',major,'#ffe3a3','#f2ead6'],'line-width':width(.45),'line-opacity':['interpolate',['linear'],['zoom'],12,.35,16,.7]}},
      {id:'outline',type:'line',source:'extent',paint:{'line-width':['interpolate',['linear'],['zoom'],10,1.4,15,2.6],'line-dasharray':[3,2]}}
    ]}
  applyPaint(style)
  return style
}
function applyPaint(style:StyleSpecification){
  const look=looks[current]
  for(const layer of style.layers){
    const p=look.paint[layer.id];if(p)Object.assign((layer as {paint:Record<string,unknown>}).paint,p)
    if(toggled.includes(layer.id))(layer as {layout?:Record<string,unknown>}).layout={...(layer as {layout?:Record<string,unknown>}).layout,visibility:look.show.includes(layer.id)?'visible':'none'}
  }
}
export function setBasemap(map:CityMap,next:Basemap){
  current=next
  try{localStorage.setItem('qv-basemap',next)}catch{/* private mode */}
  const look=looks[next]
  for(const id of toggled)if(map.getLayer(id))map.setLayoutProperty(id,'visibility',look.show.includes(id)?'visible':'none')
  for(const [id,paint] of Object.entries(look.paint))if(map.getLayer(id))for(const [k,v] of Object.entries(paint))map.setPaintProperty(id,k,v)
  map.setSky(look.sky)
  document.documentElement.dataset.basemap=next
}
