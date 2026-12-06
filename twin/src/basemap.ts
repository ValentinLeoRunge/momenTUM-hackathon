import type {StyleSpecification,ExpressionSpecification} from 'maplibre-gl'

// The realistic map: the Sentinel-2 scene draped on the 3D terrain, graded and
// framed so it reads cleanly. Everything is drawn from data/baseline only.
type Corners=[[number,number],[number,number],[number,number],[number,number]]
type Sources={crop:GeoJSON.FeatureCollection;base:string;terrain:{bounds:[number,number,number,number];minzoom:number;maxzoom:number};sat:{coordinates:Corners;context:Corners}}

export const BACKDROP='#1b2b32'
export const HAZARD_BUILDING='#D7191C'
/** Today's buildings in soft, height-graded warm white; new homes from accepted rounds in green. */
export function neutralBuildings():ExpressionSpecification{
  return ['case',['==',['get','garden_terrace'],true],'#D9CBB0',['==',['get','h_src'],'design_input'],'#3DDC97',
    ['interpolate',['linear'],['to-number',['get','h'],6],3,'#efece6',12,'#e4e2dd',30,'#d6d8d9',60,'#c4cacd']]
}

// Road width follows zoom so streets stay sharp lines when the imagery softens.
const roadClass:ExpressionSpecification=['match',['get','class'],
  ['motorway','trunk'],1.7,['primary','secondary'],1.35,'tertiary',1.15,
  ['residential','living_street','unclassified','unknown','pedestrian'],.95,'service',.65,.45]
const width=(scale:number):ExpressionSpecification=>['interpolate',['exponential',1.7],['zoom'],
  12,['*',roadClass,.5*scale],15,['*',roadClass,2.2*scale],18,['*',roadClass,9*scale]]
const minor:ExpressionSpecification=['in',['get','class'],['literal',['footway','path','steps','track','cycleway','bridleway']]]
const major:ExpressionSpecification=['in',['get','class'],['literal',['motorway','trunk','primary','secondary']]]

export function baseStyle({crop:area,base,terrain,sat}:Sources):StyleSpecification{
  // Invert the crop polygon: a wide frame with the city as its hole.
  const frame=[[-80,-40],[-60,-40],[-60,-25],[-80,-25],[-80,-40]]
  const holes=area.features.flatMap(f=>f.geometry.type==='Polygon'?[f.geometry.coordinates[0]]:f.geometry.type==='MultiPolygon'?f.geometry.coordinates.map(p=>p[0]):[])
  const crop:GeoJSON.FeatureCollection={type:'FeatureCollection',features:[{type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[frame,...holes]}}]}
  return {version:8,
    light:{anchor:'map',position:[1.35,215,38],color:'#fff8ee',intensity:.4},
    // Sky, fog and the crop mask share one slate so the city polygon floats as an island.
    sky:{'sky-color':BACKDROP,'horizon-color':'#2a3e47','fog-color':BACKDROP,'fog-ground-blend':.7,'horizon-fog-blend':.4,'sky-horizon-blend':.5,'atmosphere-blend':0},
    sources:{
      dem:{type:'raster-dem',tiles:[base+'terrain/{z}/{x}/{y}.png'],tileSize:256,minzoom:terrain.minzoom,maxzoom:terrain.maxzoom,bounds:terrain.bounds,encoding:'mapbox'},
      // Hillshade gets its own copy: sharing the terrain source lowers render quality.
      shade:{type:'raster-dem',tiles:[base+'terrain/{z}/{x}/{y}.png'],tileSize:256,minzoom:terrain.minzoom,maxzoom:terrain.maxzoom,bounds:terrain.bounds,encoding:'mapbox'},
      context:{type:'image',url:base+'context.jpg',coordinates:sat.context},
      scene:{type:'image',url:base+'satellite.jpg',coordinates:sat.coordinates},
      extent:{type:'geojson',data:base+'extent.geojson'},
      crop:{type:'geojson',data:crop},
      tile:{type:'geojson',data:area},
      roads:{type:'geojson',data:base+'roads.geojson',maxzoom:16,tolerance:.25},
      waterways:{type:'geojson',data:base+'waterways.geojson'}
    },layers:[
      {id:'basemap',type:'background',paint:{'background-color':BACKDROP}},
      // The wide, coarser context fills the pentagon's tips beyond the detailed scene.
      {id:'context',type:'raster',source:'context',paint:{'raster-fade-duration':0,'raster-saturation':.16,'raster-contrast':.12,'raster-brightness-min':.02}},
      {id:'satellite',type:'raster',source:'scene',paint:{'raster-fade-duration':0,'raster-saturation':.16,'raster-contrast':.12,'raster-brightness-min':.02,'raster-resampling':'linear'}},
      {id:'relief',type:'hillshade',source:'shade',paint:{'hillshade-exaggeration':.24,'hillshade-shadow-color':'#0d1a1f','hillshade-highlight-color':'#fff6e6','hillshade-accent-color':'#0d1a1f','hillshade-illumination-anchor':'map','hillshade-illumination-direction':315}},
      {id:'waterways',type:'line',source:'waterways',paint:{'line-color':'#8fd6ea','line-width':['interpolate',['linear'],['zoom'],12,1,17,4]}},
      {id:'road-casing',type:'line',source:'roads',minzoom:14.5,filter:['!',minor],layout:{'line-cap':'round','line-join':'round'},paint:{
        'line-color':'#0f1b1f','line-opacity':['interpolate',['linear'],['zoom'],14.5,0,16,.35],'line-gap-width':width(1),'line-width':1}},
      {id:'road-path',type:'line',source:'roads',minzoom:15.5,filter:minor,layout:{'line-cap':'round'},paint:{
        'line-color':'#efe6cf','line-opacity':.5,'line-width':['interpolate',['linear'],['zoom'],15.5,.6,18,1.8],'line-dasharray':[2,1.6]}},
      {id:'road-sat',type:'line',source:'roads',minzoom:12,filter:['!',minor],layout:{'line-cap':'round','line-join':'round'},paint:{
        'line-color':['case',major,'#ffe0a0','#f4ecd9'],'line-width':width(1),'line-opacity':['interpolate',['linear'],['zoom'],12,.3,15,.6,17,.78]}},
      // Everything outside the pentagon tile is painted over; hazard overlays are inserted below this.
      {id:'crop-mask',type:'fill',source:'crop',paint:{'fill-color':BACKDROP,'fill-antialias':true}},
      {id:'tile-edge',type:'line',source:'tile',layout:{'line-join':'miter'},paint:{'line-color':'#e9f1f2','line-opacity':.55,'line-width':1.5}},
      {id:'outline-glow',type:'line',source:'extent',paint:{'line-color':'#ffffff','line-opacity':.16,'line-blur':4,'line-width':['interpolate',['linear'],['zoom'],10,6,15,10]}},
      {id:'outline',type:'line',source:'extent',paint:{'line-color':'#ffffff','line-opacity':.9,'line-width':['interpolate',['linear'],['zoom'],10,1.3,15,2.4]}}
    ]}
}
