"""Descriptive comparisons only. All percentages retain their own denominator."""
from datetime import date



def changes(data):
    candidates=[]
    def add(score,title,body):
        candidates.append((score,title,body))
    a,b=data[0],data[-1]
    if len(data)>1:
        def compare(keys,nums,den,threshold):
            if min(den)<threshold:
                return []
            out=[]
            for key in keys:
                counts=[nums(r,key) for r in data]
                shares=[100*n/base for n,base in zip(counts,den)]
                if sum(counts)>=10:
                    out.append((shares[-1]-shares[0],key,shares,counts))
            return sorted(out)
        def describe(item,what,bases):
            delta,k,values,counts=item
            direction='上升' if delta>0 else '下降'
            steady=len(values)>=3 and all((y-x)*delta>0 for x,y in zip(values,values[1:]))
            return (f"{k}{what}{'逐年' if steady else '首尾对比'}{direction}",
                    f"{a['year']} 年 {counts[0]}/{bases[0]} → {b['year']} 年 {counts[-1]}/{bases[-1]}，相差 {abs(delta):.1f} 个百分点。")
        base=[r['main'] for r in data]
        foods=compare(a['foods'],lambda r,k:r['foods'][k],base,30)
        if foods:
            for item in {0:foods[0],1:foods[-1]}.values():
                if abs(item[0])>=2:
                    add(25+abs(item[0]),*describe(item,'午晚餐占比',base))
                    if foods[0]==foods[-1]:break
        if all('detail' in r for r in data):
            halls=sorted({h[0] for r in data for h in r['detail']['halls']})
            cents=[r['cents'] for r in data]
            places=compare(halls,lambda r,k:sum(v[2] for v in r['detail']['halls'] if k==v[0]),cents,1)
            if places and min(r['meals'] for r in data)>=30:
                delta,h,v,_=max(places,key=lambda t:abs(t[0]))
                if abs(delta)>=4:
                    add(20+abs(delta),f'{h}的消费占比变化最大',f"{a['year']} 年 {v[0]:.1f}% → {b['year']} 年 {v[-1]:.1f}%，相差 {abs(delta):.1f} 个百分点。")
        if min(r['morning'] for r in data)>=15:
            p,q=(100*r['bread']/r['morning'] for r in (a,b))
            if abs(q-p)>=5:
                add(21,'只看早餐里的烤烙窗口',f"{a['year']} 年占 {p:.1f}%，{b['year']} 年占 {q:.1f}%。分母分别为 {a['morning']} 和 {b['morning']} 餐。")
    qualified=[r for r in data if r['hot']>=10]
    if len(qualified)>=2:
        steps=[(100*(y['paired']/y['hot']-x['paired']/x['hot']),x,y) for x,y in zip(qualified,qualified[1:]) if x['year']+1==y['year']]
        if steps:
            diff,x,y=max(steps,key=lambda z:abs(z[0]))
            if abs(diff)>=10:
                add(36,'桃李园香锅同餐刷冷饮的比例变了',f"{x['year']} 年 {x['paired']}/{x['hot']} → {y['year']} 年 {y['paired']}/{y['hot']}，相差 {abs(diff):.1f} 个百分点。")
    if b['cold']>=10 and b['paired']>=3:
        add(23,'换个方向看这对搭配',f"桃李园冷饮组出现的 {b['cold']} 餐中，有 {b['cold']-b['paired']} 餐没刷同园香锅。")
    if 'detail' in b:
        d=b['detail']
        m=d['month']
        if sum(v[0]>0 for v in m)>=2:
            x=max(range(12),key=lambda j:m[j][1])
            y=max(range(12),key=lambda j:m[j][0])
            if x!=y and m[x][0]<m[y][0] and m[x][1]>m[y][1]:
                add(29,'花得最多和吃得最勤的月份不同',f"{b['year']} 年 {x+1} 月花了 {m[x][1]/100:,.2f} 元，{y+1} 月则有 {m[y][0]} 餐。")
        if b['meals']>=20:
            add(19,'最集中的半小时',peak_text(d))
            if d['pairs'] and d['pairs'][0][3]>=3:
                h,u,w,n=d['pairs'][0]
                add(22,'同餐反复出现的两个窗口',f'{h}的{u}与{w}在 {b["year"]} 年同餐出现 {n} 次。')
    if comparable(data):
        older,latest=data[-2:]
        def cost(r):
            periods=r['detail']['autumn']
            return sum(c for n,c in periods)/sum(n for n,c in periods)/100
        def rate(r,i):
            n,c=r['detail']['autumn'][i]
            return c/n
        if all(r['detail']['autumn'][i][0]>=15 for r in (older,latest) for i in (1,3)):
            diff=cost(latest)-cost(older)
            if abs(diff)>.05 and all(diff*(rate(latest,i)-rate(older,i))<0 for i in (1,3)):
                add(60,'同期均价与午晚餐均价走势相反',f"9.01–12.30，近两年每餐 {cost(older):.2f} → {cost(latest):.2f} 元，午晚餐均价都{'下降' if diff>0 else '上升'}。")
        counts=[r['detail']['autumn'] for r in (a,b)]
        delta=[y[0]-x[0] for x,y in zip(*counts)]
        i=max(range(5),key=lambda i:abs(delta[i]))
        if abs(delta[i])>=10 and delta[i]*sum(delta)>0:
            label=['早餐','午餐','午后','晚餐','夜间'][i]
            add(35,f'同期餐次变化最大的是{label}',f"9.01–12.30，{a['year']} 年 {counts[0][i][0]} 餐，{b['year']} 年 {counts[1][i][0]} 餐。")
    return [(h,t) for _,h,t in sorted(candidates,reverse=True)]


def comparable(data):
    return len(data)>1 and all('detail' in r and r['first']<=9 and r['until'][5:]>='12-30'
        and sum(n for n,c in r['detail']['autumn'])>=30 for r in data)


def peak_text(d):
    slot,n=d['peak']
    return f'{slot//2:02}:{30*(slot%2):02} 至 {slot//2:02}:{30*(slot%2)+29:02} 开始的有 {n} 餐。'


def pct(n,d):
    return round(100*n/d,1) if d else None


def rhythm(data):
    """Changes within meal periods, avoiding an apparent shift caused by fewer breakfasts."""
    results=[]
    if len(data)<2 or not all('detail' in r for r in data):
        return results
    for label,start,cut,end in [('午餐',10,12,14),('晚餐',16,18,20)]:
        vals=[]
        for r in data:
            hours=r['detail']['hours']
            n=sum(hours[start:end])
            k=sum(hours[start:cut])
            vals.append((n,k,pct(k,n)))
        if min(v[0] for v in vals)<20:
            continue
        x,y=vals[0],vals[-1]
        diff=y[2]-x[2]
        if abs(diff)>=5:
            results.append((f'{cut} 点前开始的{label}占比'+('增加' if diff>0 else '减少'),
                f"{data[0]['year']} 年 {x[1]}/{x[0]}（{x[2]}%），{data[-1]['year']} 年 {y[1]}/{y[0]}（{y[2]}%）。"))
    return results


def record(r):
    result=dict(r)
    m=r['meals']
    result.update(每餐元=round(r['cents']/100/m,2),每个消费日餐次=round(m/r['days'],2),
        百餐品类={k:pct(n,r['main']) for k,n in r['foods'].items()},
        识别覆盖率=pct(r['known'],r['main']),同园香锅配冷饮率=pct(r['paired'],r['hot']),
        烤烙早餐占比=pct(r['bread'],r['morning']))
    d=r.get('detail')
    if d:
        result['半小时峰值']=peak_text(d)
        result['食堂金额占比']={h:pct(c,r['cents']) for h,n,c,days in d['halls']}
        result['餐费中位数元']=d['med2']/200
        result['各时段餐次']=[sum(d['hours'][l:u]) for l,u in [(5,10),(10,14),(14,16),(16,20)]]+[sum(d['hours'][20:])+sum(d['hours'][:5])]
        result['截至月天数']=date.fromisoformat(r['until']).day
        result['月均餐费元']=[round(c/100/n,2) if n else None for n,c,_ in d['month']]
    return result


def report(data):
    d=data[-1]
    keys=['days','meals','tx','cents','known','main','hot_days']
    totals={k:sum(r[k] for r in data) for k in keys}
    totals['每餐元']=round(totals['cents']/100/totals['meals'],2)
    topics=changes(data)+rhythm(data)
    annual=['年度开饭记录','食堂榜','窗口榜','同餐搭配','月消费','打卡日历','开饭时刻','一周七天','结账单',
            '年度饭卡','九宫格','年度长图']
    timeline=['跨年总览','同期分析','祝福卡']+[str(r['year'])+'年食堂变化' for r in data]
    taste=['口味热力图','粉面与麻辣','冷饮搭配','早餐偏好','口味长图']
    motion=['逐年食堂变化','逐年口味变化'] if len(data)>1 else []
    if len(data)==1:
        timeline=['年度总览','分月对照','祝福卡',str(d['year'])+'年食堂占比']
    if 'detail' not in d:
        annual=['年度开饭记录','年度饭卡']
    if not all('detail' in r for r in data):
        timeline=timeline[:1]+['祝福卡']
        taste.remove('粉面与麻辣')
        motion=[m for m in motion if '食堂' not in m]
    return {'范围':[data[0]['year'],d['year']],'金额单位':'分，标注元的除外','总览':totals,
        '图集清单':{'年度':annual,'历年':timeline,'口味':taste,'收尾':['综合纪念卡'],'动画':motion},
        '缺详细分组年份':[r['year'] for r in data if 'detail' not in r],
        '满足秋季同期条件':comparable(data),'规律候选':topics,'分主题发现':explore(data),
        '各年':[record(r) for r in data]}



def explore(data):
    """Additional candidates for the interviewer, with explicit denominators."""
    findings=[]
    def add(topic, title, evidence):
        findings.append([topic,title,evidence])
    last=data[-1]
    if 'detail' not in last:
        return []
    d=last['detail']
    y=last['year']
    if last['meals']>=30:
        counts=d['dayhist']
        j=counts.index(max(counts))
        if counts.count(counts[j])==1:
            add('节奏','一个消费日通常刷出几餐',f"{y} 年 {last['days']} 个食堂消费日里，{counts[j]} 天有{['一餐','两餐','至少三餐'][j]}。")
        h=d['halls']
        if len(h)>=2:
            top=max(h,key=lambda v:v[3])
            if top[3]>h[0][3]:
                add('食堂','花得最多的地方不一定最常去',f'{y} 年 {h[0][0]} 支出最高，去过 {h[0][3]} 天。{top[0]} 去了 {top[3]} 天。')
            if h[1][2]/h[0][2]>.90:
                add('食堂','前两家食堂的支出接近',f'{y} 年 {h[0][0]} 和 {h[1][0]} 仅差 {(h[0][2]-h[1][2])/100:.2f} 元。')
        avg=last['cents']/last['meals']/100
        med=d['med2']/200
        if med and abs(avg-med)/med>=.10:
            add('花费','均价和中位数有距离',f'{y} 年每餐均价 {avg:.2f} 元，中位数 {med:.2f} 元。可结合价格分布看高低价餐次。')
        n=sum(d['hist'][:3])
        add('花费','餐费分布',f"{y} 年低于 15 元的有 {n}/{last['meals']} 餐，30 元及以上有 {d['hist'][-1]} 餐。")
        wk=d['week']
        w=[(sum(n for n,c in q),sum(c for n,c in q)) for q in (wk[:5],wk[5:])]
        if min(n for n,c in w)>=15:
            a,b=[c/n/100 for n,c in w]
            if abs(a-b)>=.5:
                add('花费','周末与周一至周五的每餐差异',f'{y} 年周末 {w[1][0]} 餐，均价 {b:.2f} 元。周一至周五 {w[0][0]} 餐，均价 {a:.2f} 元。')
        full=[(i+1,n,c) for i,(n,c,days) in enumerate(d['month']) if n>=20]
        if len(full)>=3:
            x,z=sorted(full,key=lambda v:v[2]/v[1])[::len(full)-1]
            if z[2]/z[1]-x[2]/x[1]>=150:
                add('花费','每餐均价差距最大的两个月',f'{y} 年 {x[0]} 月 {x[1]} 餐均价 {x[2]/x[1]/100:.2f} 元，{z[0]} 月 {z[1]} 餐均价 {z[2]/z[1]/100:.2f} 元。仅比较至少 20 餐的月份。')
    if len(data)<2 or any('detail' not in r for r in data):
        return findings
    first=data[0]
    if min(r['meals'] for r in data)>=30:
        def trend(topic, title, numerator, denominator, threshold=5):
            bases=[denominator(r) for r in data]
            if min(bases)<15:return
            vals=[100*numerator(r)/denominator(r) for r in data]
            if max(vals)-min(vals)<threshold:return
            series='，'.join(f"{r['year']} 年 {val:.1f}%" for r,val in zip(data,vals))
            add(topic,title,series+'。')
        trend('食堂','每年支出最高的两家合计占比',lambda r:sum(v[2] for v in r['detail']['halls'][:2]),lambda r:r['cents'])
        trend('节奏','早餐在食堂餐次中的占比',lambda r:r['morning'],lambda r:r['meals'])
        trend('节奏','一天至少三餐的消费日占比',lambda r:r['detail']['dayhist'][2],lambda r:r['days'])
        trend('口味','可辨认的食品窗口覆盖率',lambda r:r['known'],lambda r:r['main'])
        trend('花费','单餐 20 元及以上的比例',lambda r:sum(r['detail']['hist'][4:]),lambda r:r['meals'])
        rates=[r['meals']/r['days'] for r in data]
        if max(rates)-min(rates)>=.2:
            add('节奏','每个食堂消费日平均几餐','，'.join(f"{r['year']} 年 {v:.2f} 餐" for r,v in zip(data,rates))+'。')
        if len(data)>=3 and min(r['main'] for r in data)>=30:
            peaks=[]
            for k in first['foods']:
                values=[100*r['foods'][k]/r['main'] for r in data]
                j=values.index(max(values))
                if 0<j<len(values)-1 and data[j]['foods'][k]>=10:
                    gap=values[j]-max(values[j-1],values[j+1])
                    if gap>=1.5:peaks.append((gap,j,k,values))
            if peaks:
                gap,j,k,vs=max(peaks)
                add('口味',f'{k}阶段性走高',f"以 {data[j]['year']} 年为中心，连续三年午晚餐占比 {vs[j-1]:.1f}% → {vs[j]:.1f}% → {vs[j+1]:.1f}%。")
    if comparable(data):
        a,b=data[-2:]
        pa,pb=a['detail']['autumn'],b['detail']['autumn']
        def cash(p):
            n=sum(t for t,c in p)
            c=sum(c for t,c in p)/100
            return n,c,c/n
        n0,c0,m0=cash(pa)
        n1,c1,m1=cash(pb)
        add('花费','同期总额的变动来自哪里',f"9.01–12.30，{a['year']} 至 {b['year']} 年，支出变动 {c1-c0:+.2f} 元。按前期均价拆分，餐次数量项 {(n1-n0)*m0:+.2f} 元，均价项 {n1*(m1-m0):+.2f} 元。")
        if all(q[i][0]>=10 for i in (1,3) for q in (pa,pb)):
            for label,i in [('午餐',1),('晚餐',3)]:
                old,new=(q[i][1]/q[i][0]/100 for q in (pa,pb))
                if abs(old-new)>=1:
                    add('花费',f'同期{label}均价变化',f"9.01–12.30，{a['year']} 年 {old:.2f} 元（{pa[i][0]} 餐），{b['year']} 年 {new:.2f} 元（{pb[i][0]} 餐）。")
        counts=[r['detail']['autumn'][1][0]+r['detail']['autumn'][3][0] for r in data]
        if min(counts)>=30:
            for i,label in enumerate(['香锅、麻辣烫、冒菜','拉面、米粉米线、西北面食']):
                vals=[100*r['detail']['groups'][i]/n for r,n in zip(data,counts)]
                if max(vals)-min(vals)>=4:
                    add('口味',f'同期午晚餐中{label}的占比','9.01–12.30，'+'，'.join(f"{r['year']} 年 {v:.1f}%" for r,v in zip(data,vals))+'。')
    return findings


