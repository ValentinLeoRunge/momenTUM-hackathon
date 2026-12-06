"""Capacity-limited largest remainder, including fractional GHSL residents."""
import math

def allocate(moved, weights, capacities):
    if len(weights)!=len(capacities) or not math.isfinite(moved) or moved<0:
        raise ValueError("Invalid housing allocation")
    if any(not math.isfinite(v) or v<0 for v in [*weights,*capacities]):
        raise ValueError("Invalid housing allocation inputs")
    if moved==0:return [0.0]*len(weights)
    active=[i for i,w in enumerate(weights) if w>0 and capacities[i]>0]
    if math.fsum(capacities[i] for i in active)+1e-9<moved:
        raise ValueError("Insufficient housing capacity")
    quota=[0.0]*len(weights)
    while active:
        remaining=moved-math.fsum(quota)
        weight=math.fsum(weights[i] for i in active)
        full=[i for i in active if remaining*weights[i]/weight>=capacities[i]]
        if not full:
            for i in active:quota[i]=remaining*weights[i]/weight
            break
        for i in full:quota[i]=capacities[i]
        active=[i for i in active if i not in full]
    placed=[math.floor(v) for v in quota]
    order=sorted(range(len(quota)),key=lambda i:(-(quota[i]-placed[i]),i))
    for i in order:
        if weights[i]>0:
            placed[i]+=min(1, capacities[i]-placed[i],max(0,moved-math.fsum(placed)))
    if abs(moved-math.fsum(placed))>1e-8:raise ValueError("Housing allocation did not balance")
    return placed
