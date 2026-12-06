# PangeAI layer catalogue

Receipt e4ed8844b6adfe00

|name|group|unit|grain_m|worst_case|in_zone_rule|comparison|licence|
|---|---|---|---|---|---|---|---|
|flood_river|hazard|m|90|1-in-500-year river flood (RP500)|flood_river > 0 and not permanent water|yes|JRC global river flood hazard v2.1; reported CC BY 4.0, terms not read|
|flood_river_rp100|hazard|m|90|—|—|n/a|JRC global river flood hazard v2.1; reported CC BY 4.0, terms not read|
|flood_river_rp10|hazard|m|90|—|—|n/a|JRC global river flood hazard v2.1; reported CC BY 4.0, terms not read|
|flood_coast|hazard|m|30|1-in-1000-year storm tide on 2100 sea level (SSP5-8.5, 83rd percentile)|below the coastal flood level, connected to the sea, with the level falling 0.5 m per km inland|yes|Derived from Copernicus GLO-30 DEM, COAST-RP (CC BY 4.0) and IPCC AR6 sea level (CC BY 4.0)|
|sea_level_2100|hazard|m|—|83rd percentile, medium confidence|—|n/a|IPCC AR6 sea-level projections (Garner et al.), CC BY 4.0 with the required acknowledgement|
|storm_tide_rp1000|hazard|m|—|1-in-1000-year storm tide|—|n/a|COAST-RP (4TU.ResearchData), CC BY 4.0|
|quake_pga|hazard|g|5000|475-year PGA on rock (10% chance in 50 years)|quake_pga >= 0.1|via liquefaction|GEM Global Seismic Hazard Map 2023, CC BY-NC-SA 4.0 (non-commercial)|
|liquefaction|hazard|class|1000|the map, where 475-year shaking reaches 0.1 g|liquefaction is high or very high (codes 4, 5) and quake_pga >= 0.1|yes|Zorn and Koks global liquefaction susceptibility (Zenodo 2583746), ODbL 1.0 (share-alike)|
|landslide|hazard|class|1000|the map|landslide is moderate or above (codes 3, 4, 5)|yes|NASA global landslide susceptibility (Stanley and Kirschbaum); licence not stated by the publisher|
|wildfire|hazard|class|10|WUI 2020, and any burn 2017-2024|wildfire is a WUI class (codes 1, 2, 3, 4) or burned in any year 2017-2024 (MODIS burn day 1-366)|yes|Global WUI 2020 (Schug et al., Zenodo 7941460), CC BY 4.0; NASA MODIS MCD64A1, CC0|
|hot_days|hazard|days per year|27800|90th percentile of the climate models|hot_days >= 30|no, city-wide|NASA NEX-GDDP-CMIP6, processed by PangeAI; CC0 since Sept 2022 (earlier copies CC BY-SA 4.0)|
|population|people|people per hectare (GHSL 100 m Mollweide cell, resampled to lat-lon)|100|—|—|n/a|JRC GHSL R2023A; licence ambiguous, publisher terms not read|
|built_surface|people|m2 per hectare (GHSL 100 m Mollweide cell, resampled to lat-lon)|100|—|—|n/a|JRC GHSL R2023A; licence ambiguous, publisher terms not read|
|night_lights|people|—|500|—|—|n/a|Colorado School of Mines EOG VIIRS; CC BY 4.0 for many products, this one unconfirmed|
|travel_time|people|—|—|—|—|n/a|pending|
|land_cover|land|class|10|—|—|n/a|ESA WorldCover 2021 v200, CC BY 4.0|
|tree_height|land|m|10|—|—|n/a|ETH Zurich global canopy height; reported CC BY 4.0, terms not read|
|greenness|land|NDVI|250|—|—|n/a|NASA MODIS MOD13Q1 (CC0), 2024 annual median by PangeAI|
|water_occurrence|land|% of months with water, 1984-2021|30|—|—|n/a|JRC Global Surface Water v1.4, credit EC JRC/Google|
|elevation|land|m|30|—|—|n/a|Copernicus DEM GLO-30 (free use with attribution; excludes Armenia and Azerbaijan)|
|slope|land|degrees|30|—|—|n/a|Derived from Copernicus DEM GLO-30|
|biomass|land|Mg C per hectare (above-ground living biomass carbon)|300|—|—|n/a|NASA ORNL DAAC (Spawn and Gibbs 2020), openly shared, no named licence|
|soil_carbon|land|—|250|—|—|n/a|OpenLandMap, CC BY-SA 4.0|
|solar_pvout|energy|kWh per kWp per day|1000|—|—|n/a|Global Solar Atlas 2.0 (Solargis, World Bank/ESMAP), CC BY 4.0 with a WIPO/UNCITRAL dispute clause|
|solar_ghi|energy|kWh per m2 per day|250|—|—|n/a|Global Solar Atlas 2.0 (Solargis, World Bank/ESMAP), CC BY 4.0 with a WIPO/UNCITRAL dispute clause|
|wind_speed_100m|energy|m/s|1000|—|—|n/a|Global Wind Atlas 3 (DTU, World Bank/ESMAP), CC BY 4.0|
|wind_power_100m|energy|W/m2|1000|—|—|n/a|Global Wind Atlas 3 (DTU, World Bank/ESMAP), CC BY 4.0|
|cooling_degree_days|climate|degree days per year (base 18 C)|27800|90th percentile of the climate models|—|n/a|NASA NEX-GDDP-CMIP6, processed by PangeAI; CC0 since Sept 2022 (earlier copies CC BY-SA 4.0)|
|street_heat|climate|—|—|—|—|n/a|pending|
|air_quality|climate|—|—|—|—|n/a|pending|
|buildings|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|building_height_100m|infrastructure|m|100|—|—|n/a|JRC GHSL building height 2018, CC BY 4.0|
|roads|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|railways|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|substations|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|power_lines|infrastructure|kV (voltage_kv_max)|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|power_plants|infrastructure|MW (capacity_mw)|—|—|—|n/a|CC BY 4.0, WRI Global Power Plant Database v1.3.0|
|waterways|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|protected_areas|infrastructure|—|—|—|—|n/a|ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation|
|scene|imagery|true-colour RGB, 8-bit|10|—|—|n/a|Copernicus Sentinel-2 via Earth Search, free and open|
