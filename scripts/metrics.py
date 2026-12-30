"""Non-identifying grouped measures for the complete album."""
from collections import Counter, defaultdict
from itertools import combinations, groupby
from statistics import median
from datetime import date
import habits
import re

# Never copy free-text merchant fields into persistent files.
WINDOWS = set("""大伙 一层大伙 二层大伙 三层大伙 四层大伙 基本伙 自选大伙组 主食组 大菜组 冷饮组 冷荤冷饮
冷荤组 主食酱货 大菜1组 大菜2组 10号风味小吃 1号南粉北面 2号河南风味 4号烤肉拌饭 5号广东风味
家常菜 小炒 点菜 特色冒菜 香锅 麻辣香锅 麻辣烫组 副食组 快餐组 朝鲜拌饭 江南风味 清青牛拉 陕西风味
水饺组 特色风味组 手工饺子 日式拉面 果茶 湘菜组 烤烙组 煎饼组 福州组 米粉米线组 糕点组 雷椒拌饭 韩式风味
一层主食 一层冷饮 二层主食 二层冷饮 川渝小吃 江西风味 皖闽风味 西北面食 西餐组 三层川湘风味 三层广东风味
三层日韩风味 二层基本伙 冒菜组 套餐 热荤组 米线 粥档 风味组 包子饺子 拉面组 广式风味 淮扬风味 港记烧腊
澳门美食 西饼糕点 水吧 自选组 联营组 牛肉面 过桥米线 拉面 饺子 烧腊 麻辣烫 烤肉拌饭 粥 煎饼 米线组
自选1组 自选2组 自选3组 自选4组 自选5组 联营1 联营2 其他窗口""".split())


def window(w):
    return w if w in WINDOWS else '其他窗口'


def detail(items, meals, end, kinds):
    places, stalls, costs = defaultdict(list), defaultdict(list), []
    pairs, hours, half = Counter(), [0]*24, [0]*48
    month, week = [[0]*3 for _ in range(12)], [[0,0] for _ in range(7)]
    autumn, hist, day = [[0,0] for _ in range(5)], [0]*7, Counter()
    groups = [0,0]
    index = -1
    for t,h,w,c in items:
        places[h].append((t.date(),c))
        stalls[h,window(w)].append((t.date(),c))
        if index+1<len(meals) and t==meals[index+1][0]:
            costs.append(0)
            index+=1
        costs[index]+=c
    def rank(counter):
        return sorted([[*([k] if isinstance(k,str) else k),len(v),sum(c for _,c in v),len({d for d,_ in v})]
                       for k,v in counter.items()],key=lambda r:(-r[-2],-r[-3],r[0]))
    for (t,ws),c in zip(meals,costs):
        h=t.hour
        day[t.date()]+=1
        hours[h]+=1
        half[2*h+t.minute//30]+=1
        hist[min(6,c//500)]+=1
        for a in [week[t.weekday()],month[t.month-1]]:
            a[0]+=1
            a[1]+=c
        for hall in sorted({x for x,w in ws}):
            labels=sorted({w for x,w in ws if x==hall and w in WINDOWS and w!='其他窗口'})
            pairs.update((hall,x,y) for x,y in combinations(labels,2))
        if (9,1)<=(t.month,t.day)<=(12,30):
            p=0 if 5<=h<10 else 1 if 10<=h<14 else 2 if 14<=h<16 else 3 if 16<=h<20 else 4
            autumn[p][0]+=1
            autumn[p][1]+=c
            if p in (1,3):
                for j,keys in enumerate([['香锅','麻辣烫','冒菜'],['拉面','米粉米线','西北面食']]):
                    groups[j]+=any(re.search(kinds[k],w) for _,w in ws for k in keys)
    for d in day:
        month[d.month-1][2]+=1
    streak=max(len(list(g)) for _,g in groupby(enumerate(sorted(day)),lambda x:x[1].toordinal()-x[0]))
    top=rank(stalls)
    return dict(halls=rank(places),stalls=top[:8],windows=len(top),pairs=[[*k,n] for k,n in pairs.most_common(5)],
                month=month,week=week,hours=hours,peak=[half.index(max(half)),max(half)],hist=hist,
                med2=int(median(costs)*2),streak=streak,dayhist=[sum(v==i for v in day.values()) for i in (1,2)]+[sum(v>=3 for v in day.values())],
                autumn=autumn,groups=groups,habits=habits.aggregate(items,meals,kinds))


def check(r,halls,require):
    d=r['detail']
    keys=set('halls stalls windows pairs month week hours peak hist med2 streak dayhist autumn groups'.split())
    require(type(d) is dict and set(d) in (keys,keys|{'habits'}))
    def vec(x,n):
        require(type(x) is list and len(x)==n and all(type(v) is int and 0<=v<=200000000 for v in x))
    for k,n in [('hist',7),('hours',24),('dayhist',3),('peak',2),('groups',2)]:
        vec(d[k],n)
    for k,n,w in [('month',12,3),('week',7,2),('autumn',5,2)]:
        require(len(d[k])==n)
        for a in d[k]:
            vec(a,w)
        if k!='autumn':
            require([sum(col) for col in zip(*d[k])]==[r['meals'],r['cents'],r['days']][:w])
    require(sum(d['hist'])==sum(d['hours'])==r['meals'] and sum(d['dayhist'])==r['days'])
    require(0<=d['peak'][0]<48 and 0<d['peak'][1]<=r['meals'])
    require(sum(n for n,c in d['autumn'])<=r['meals'] and max(d['groups'])<=d['autumn'][1][0]+d['autumn'][3][0])
    vec([d['med2'],d['streak'],d['windows']],3)
    require(0<d['streak']<=r['days'] and 0<d['windows']<=r['tx'])
    for k,n,limit in [('halls',1,len(halls)),('stalls',2,8),('pairs',3,5)]:
        require(type(d[k]) is list and len(d[k])<=limit and (k=='pairs' or d[k]))
        for line in d[k]:
            require(type(line) is list and line[0] in halls and all(w in WINDOWS for w in line[1:n]))
            vec(line[n:],1 if k=='pairs' else 3)
            require(all(v>0 for v in line[n:]))
    require(sum(a[2] for a in d['halls'])==r['cents'] and sum(a[1] for a in d['halls'])==r['tx'])

    if 'habits' in d:
        habits.check(d,r,halls,r['foods'],require)
