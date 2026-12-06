from baseline import result, number
doc=result('read_sites')
site=doc['payload']['sites'][0]
layers={l['name']:l for l in result('list_layers')['payload']['layers']}
for h,stats in site['values'].items():
    base='payload.sites.0.values.'+h+'.'
    if layers[h]['group']=='hazard':
        if stats['max'] is not None:
            number('hazard.'+h+'.max',doc,'read_sites',base+'max',layers[h]['unit'])
        for label in stats['shares'] or {}:
            number('hazard.'+h+'.class.'+label,doc,'read_sites',base+'shares.'+label,'fraction')
    elif stats['mean'] is not None:
        number('info.'+h+'_mean',doc,'read_sites',base+'mean',layers[h]['unit'])
city=result('check_city',doc['payload']['sites'][0]['properties'].get('ref') or result('find_place')['payload']['candidates'][0]['ref'])
number('hazard.flood_coast.water_level',city,'check_city','payload.coastal.level_m','m')
