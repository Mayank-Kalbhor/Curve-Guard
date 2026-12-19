from pydantic import Field
from typing import Annotated,Literal
from .simulation import Schema
from .sensors import ID

Money=Annotated[int,Field(ge=0,le=10**10)]
TIERS=["Defer","Passive signs, reflectors and GPS","Outdoor radar and warning lights","AI camera, radar backup and SOS review"]
class Cost(Schema):
    install: Money
    annual: Money
    protection: Money

class Conditions(Schema):
    power: bool|None=None
    network: bool|None=None
    infrastructure: bool|None=None
    harsh: bool=False
    tamper: bool=False
    evidence: bool=False
    maintenance: bool=True

class Plan(Schema):
    region: ID
    budget: Money=600000
    years: int=Field(3,ge=1,le=30)
    count: int=Field(12,ge=1,le=100)
    costs: list[Cost]=Field(default_factory=lambda:[
        Cost(install=15000,annual=1500,protection=1000),
        Cost(install=75000,annual=7500,protection=8000),
        Cost(install=200000,annual=25000,protection=20000)],min_length=3,max_length=3)
    conditions: Conditions=Conditions()
    overrides: dict[ID,Conditions]={}
    ids: list[ID]=Field(default_factory=list,max_length=100)

def options(site,req):
    cond=req.overrides.get(site["id"],req.conditions)
    risk=site["score"]
    exposure=site["survey"].get("traffic") if site["verified"] else None
    high=exposure is not None and exposure>=5000
    base=10+risk
    values=[0,.46*base]
    reasons=["Signage requires no continuous detection"]
    if cond.power and cond.maintenance:
        values.append(base*(.82 if risk>=22 or high else .42))
        reasons.append("Dynamic radar feasible with power and maintenance")
        if cond.network and cond.infrastructure is not False:
            factor=.75+.22*(risk>=38)+.25*cond.evidence+.12*high-.2*cond.harsh-.18*cond.tamper
            values.append(base*factor)
            reasons.append("Hybrid value reflects evidence needs, exposure and environmental constraints")
        else:
            reasons.append("Hybrid excluded without confirmed connectivity or supporting infrastructure")
    else:
        reasons.append("Active equipment requires confirmed power and servicing")
    if high:
        reasons.append("Verified high traffic exposure")
    if cond.harsh or cond.tamper:
        reasons.append("Review weatherproofing and tamper protection")
    choices=[]
    for tier,value in enumerate(values):
        cost=req.costs[tier-1] if tier else Cost(install=0,annual=0,protection=0)
        maintenance=cost.annual*req.years
        total=cost.install+maintenance+cost.protection
        if total<=req.budget and (req.budget or tier==0):
            choices.append(dict(tier=tier,configuration=TIERS[tier],utility=round(value,3),
                install=cost.install,maintenance=maintenance,protection=cost.protection,total=total))
    return choices,". ".join(reasons)

def optimize(hazards,req):
    if len({h["id"] for h in hazards})!=len(hazards):
        raise ValueError("Duplicate location ID")
    selected=sorted((h for h in hazards if not req.ids or h["id"] in req.ids),
                    key=lambda h:(-h["score"],h["id"]))[:req.count]
    # Sparse multiple-choice knapsack. Discard dominated partial plans.
    frontier={0:(0,())}
    table=[]
    for i,h in enumerate(selected):
        choices,reason=options(h,req)
        table.append(dict(id=h["id"],priority=i+1,score=h["score"],point=h["point"],reason=reason,
                          preferred=max(choices,key=lambda x:(x["utility"],-x["total"]))["tier"]))
        candidates={}
        for spent,(value,path) in frontier.items():
            for c in choices:
                total=spent+c["total"]
                val=round(value+c["utility"],3)
                if total<=req.budget and (total not in candidates or candidates[total][0]<val):
                    candidates[total]=(val,path+(c,))
        frontier={}
        best=-1
        for price in sorted(candidates):
            if candidates[price][0]>best:
                frontier[price]=candidates[price]
                best=candidates[price][0]
    spent=max(frontier)
    value,path=frontier[spent]
    rows=[row|c for row,c in zip(table,path)]
    totals={k:sum(r[k] for r in rows) for k in ("install","maintenance","protection")}
    return dict(rows=rows,spent=spent,remaining=req.budget-spent,utility=value,**totals,
                deferred=sum(r["tier"]==0 for r in rows),settings=req.model_dump(),
                objective="Maximize illustrative site utility within budget. Costs in INR are editable assumptions.")
