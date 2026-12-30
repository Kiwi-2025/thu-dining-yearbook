"""Private monthly aggregates and privacy-safe composable habit profiles.

No dates, raw transactions or money leave this module. Months with too little
evidence expose no associated percentages, including under strict privacy.
"""
from collections import Counter, defaultdict
from calendar import monthrange
from datetime import date
import re

PERIODS=('早餐','午餐','午后','晚餐','夜间')
WEEK=('周一','周二','周三','周四','周五','周六','周日')
DAY_PATTERN=('一餐','两餐','至少三餐')
HALF=tuple(f'{i//2:02d}:{30*(i%2):02d}' for i in range(48))


def period(h):
    return 0 if 5<=h<10 else 1 if 10<=h<14 else 2 if 14<=h<16 else 3 if 16<=h<20 else 4


def aggregate(items,meals,kinds):
    rows=[dict(half=[0]*48,weekday=[0]*7,food=dict.fromkeys(kinds,0),
               hall={},breakfast_days=0,dayhist=[0]*3) for _ in range(12)]
    days=defaultdict(list)
    for t,h,w,c in items:
        r=rows[t.month-1]
        r['hall'][h]=r['hall'].get(h,0)+1
    for t,ws in meals:
        r=rows[t.month-1];p=period(t.hour)
        r['half'][2*t.hour+t.minute//30]+=1
        r['weekday'][t.weekday()]+=1
        days[t.date()].append(p)
        if p in (1,3):
            for k,pat in kinds.items():
                r['food'][k]+=any(re.search(pat,w) for _,w in ws)
    for d,ps in days.items():
        r=rows[d.month-1]
        r['breakfast_days']+=0 in ps
        r['dayhist'][min(3,len(ps))-1]+=1
    return rows


def check(d,year,halls,kinds,require):
    rows=d['habits']
    require(type(rows) is list and len(rows)==12)
    def vector(v,n):
        require(type(v) is list and len(v)==n and all(type(x) is int and 0<=x<=5000 for x in v))
    for j,r in enumerate(rows):
        require(type(r) is dict and set(r)=={'half','weekday','food','hall','breakfast_days','dayhist'})
        vector(r['half'],48);vector(r['weekday'],7);vector(r['dayhist'],3)
        n,_,days=d['month'][j]
        require(sum(r['half'])==sum(r['weekday'])==n and sum(r['dayhist'])==days)
        require(type(r['breakfast_days']) is int and 0<=r['breakfast_days']<=days)
        require(r['breakfast_days']<=sum(r['half'][10:20]))
        require(type(r['food']) is dict and set(r['food'])==set(kinds))
        vector(list(r['food'].values()),len(kinds))
        main=sum(r['half'][20:28])+sum(r['half'][32:40])
        require(all(x<=main for x in r['food'].values()))
        require(type(r['hall']) is dict and set(r['hall'])<=set(halls))
        vector(list(r['hall'].values()),len(r['hall']))
        require(sum(r['hall'].values())>=n)
    require([sum(r['half'][2*h]+r['half'][2*h+1] for r in rows) for h in range(24)]==d['hours'])
    require([sum(r['weekday'][j] for r in rows) for j in range(7)]==[x[0] for x in d['week']])
    require([sum(r['dayhist'][j] for r in rows) for j in range(3)]==d['dayhist'])
    require({h:sum(r['hall'].get(h,0) for r in rows) for h,*_ in d['halls']}
            =={h:n for h,n,_,_ in d['halls']})
    require(set().union(*(r['hall'] for r in rows))=={h for h,*_ in d['halls']})
    require(all(sum(r['food'][k] for r in rows)==year['foods'][k] for k in kinds))


def project(raw,first,until):
    """Projection is identical for every money mode and contains no counts."""
    def pct(n,d):return round(100*n/d,1)
    end=date.fromisoformat(until)
    result=[]
    for m,r in enumerate(raw,1):
        # A first recorded month does not guarantee complete export coverage.
        # Don't use the unfinished last month for a trend.
        eligible=first<=m<=end.month and (m!=end.month or end.day==monthrange(end.year,m)[1])
        n=sum(r['half']);days=sum(r['dayhist'])
        if not eligible or n<20:
            result.append(None)
            continue
        periods=[sum(v for i,v in enumerate(r['half']) if period(i//2)==p) for p in range(5)]
        row={'month':m,'meal_period':{label:pct(v,n) for label,v in zip(PERIODS,periods)},
             'weekday':{label:pct(v,n) for label,v in zip(WEEK,r['weekday'])},
             'hall_visits':{h:pct(v,sum(r['hall'].values())) for h,v in sorted(r['hall'].items())},
             'meal_time':{}}
        if days>=15:
            row['breakfast_days']=pct(r['breakfast_days'],days)
            row['day_pattern']={k:pct(v,days) for k,v in zip(DAY_PATTERN,r['dayhist'])}
        main=periods[1]+periods[3]
        if main>=20:
            row['food']={k:pct(v,main) for k,v in r['food'].items() if v>=5}
        for p,denom in enumerate(periods):
            if denom>=15:
                row['meal_time'][PERIODS[p]]={key:pct(r['half'][i],denom)
                    for i,key in enumerate(HALF) if period(i//2)==p}
        result.append(row)
    return result
