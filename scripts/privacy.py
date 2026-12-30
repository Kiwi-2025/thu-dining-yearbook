"""Project from trusted numeric aggregates; never pass free-text source data to the image model."""
from discover import pct, report, rhythm, comparable

MODES=('relative','none','percent','full')


def present(data,mode='relative'):
    if mode not in MODES:
        raise ValueError()
    base=report(data)
    if mode=='full':
        return dict(base,展示模式=mode)
    strict=mode=='percent'
    spending=mode!='none'
    result={'展示模式':mode,'范围':base['范围'],'图集清单':base['图集清单'],
            '缺详细分组年份':base['缺详细分组年份'],'满足秋季同期条件':comparable(data),
            '各年':[],'规律候选':[],'分主题发现':[]}
    if not spending:
        annual = result['图集清单']['年度']
        annual[:] = [{'月消费':'月餐次', '结账单':'餐段构成'}.get(s,s) for s in annual]
    if not strict:
        result['总览']={k:base['总览'][k] for k in ('meals','tx','days','main','known','hot_days')}
    for r in data:
        m=r['meals']
        row=dict(year=r['year'],first=r['first'],until=r['until'],
            百餐品类={k:pct(n,r['main']) for k,n in r['foods'].items()},
            识别覆盖率=pct(r['known'],r['main']),同园香锅配冷饮率=pct(r['paired'],r['hot']),
            烤烙早餐占比=pct(r['bread'],r['morning']),早餐占比=pct(r['morning'],m),
            冷饮中同餐香锅率=pct(r['paired'],r['cold']),午晚餐样本充足=r['main']>=30,
            香锅样本充足=r['hot']>=10,早餐样本充足=r['morning']>=15,
            冷饮样本充足=r['cold']>=10,搭配样本充足=r['paired']>=3,年度样本充足=m>=30,
            品类样本标志={k:n>=10 for k,n in r['foods'].items()})
        if not strict:
            row.update({k:r[k] for k in ('days','meals','tx','main','known','foods','hot','hot_days','cold','paired','bread','morning')})
        d=r.get('detail')
        if d:
            halls = d['halls'] if spending else sorted(d['halls'], key=lambda x:(-x[1],x[0]))
            hours=d['hours']
            periods=[sum(hours[l:u]) for l,u in [(5,10),(10,14),(14,16),(16,20)]]+[sum(hours[20:])+sum(hours[:5])]
            row.update(餐段占比=[pct(n,m) for n in periods],整点占比=[pct(n,m) for n in hours],
                星期餐次占比=[pct(n,m) for n,_ in d['week']],月餐次占比=[pct(v[0],m) for v in d['month']],
                每日餐次分布=[pct(n,r['days']) for n in d['dayhist']],
                食堂笔数占比={h:pct(n,r['tx']) for h,n,c,days in halls},
                搭配餐次占比=[[h,a,b,pct(n,m)] for h,a,b,n in d['pairs']],
                午餐十二点前占比=pct(sum(hours[10:12]),periods[1]),
                晚餐十八点前占比=pct(sum(hours[16:18]),periods[3]),
                午餐样本充足=periods[1]>=20,晚餐样本充足=periods[3]>=20)
            if 'habits' in d:
                from habits import project
                row['月度生活习惯']=project(d['habits'],r['first'],r['until'])
            from calendar import monthrange
            from datetime import date
            end=date.fromisoformat(r['until'])
            row['月打卡率']=[pct(days,end.day if j==end.month else monthrange(end.year,j)[1]) if r['first']<=j<=end.month else None
                            for j,(_,_,days) in enumerate(d['month'],1)]
            if not strict:
                row.update(窗口数量=d['windows'],最长连续天数=d['streak'],半小时峰值=d['peak'],
                    食堂笔数与天数=[[h,n,days] for h,n,c,days in halls],
                    月度餐次与天数=[[n,days] for n,c,days in d['month']],搭配=d['pairs'],餐段次数=periods)
            if spending:
                row.update(食堂消费占比={h:pct(c,r['cents']) for h,n,c,days in halls},
                    支出前列窗口占比=[[h,w,pct(c,r['cents'])] for h,w,n,c,days in d['stalls']],
                    月消费占比=[pct(c,r['cents']) for n,c,days in d['month']],
                    星期消费占比=[pct(c,r['cents']) for n,c in d['week']])
            if comparable(data):
                a=d['autumn'];main=a[1][0]+a[3][0]
                row['同期餐段占比']=[pct(n,sum(t for t,c in a)) for n,c in a]
                row['同期麻辣粉面占比']=[pct(n,main) for n in d['groups']]
                row['同期午晚餐样本充足']=main>=30
                if not strict:row['同期餐段次数']=[n for n,c in a]
                if spending:
                    autumn_total = sum(cost for _, cost in a)
                    row['同期餐段消费占比'] = [pct(cost, autumn_total) for _, cost in a]
        result['各年'].append(row)
    # Only known, numeric comparisons built from the permitted projection.
    rows=result['各年']
    topics=result['分主题发现']
    def series(topic,title,values,threshold=5):
        if len(values)<2 or None in values or max(values)-min(values)<threshold:return
        direction='有波动'
        if len(values)>=3:
            if all(x<y for x,y in zip(values,values[1:])):direction='逐年上升'
            if all(x>y for x,y in zip(values,values[1:])):direction='逐年下降'
        elif len(values)==2:direction='上升' if values[-1]>values[0] else '下降'
        topics.append([topic,title+direction,'，'.join(f"{r['year']} 年 {v:.1f}%" for r,v in zip(rows,values))+'。'])
    if all(r['meals']>=30 for r in data):
        series('节奏','早餐的餐次占比',[r['早餐占比'] for r in rows])
        if all(r['main']>=30 for r in data):
            series('口味','可辨认窗口覆盖率',[r['识别覆盖率'] for r in rows])
            for k in data[0]['foods']:
                if sum(r['foods'][k] for r in data)>=10:
                    series('口味',k+'的午晚餐占比',[r['百餐品类'][k] for r in rows],2)
        if all('detail' in r for r in data):
            for i,key in [(1,'午餐十二点前占比'),(3,'晚餐十八点前占比')]:
                if min(r['各时段餐次'][i] for r in base['各年'])>=20:
                    series('节奏',key,[r[key] for r in rows])
            series('节奏','用餐日至少三餐的比例',[r['每日餐次分布'][2] for r in rows])
            key='食堂消费占比' if spending else '食堂笔数占比'
            series('食堂',key+'前两家合计',[round(sum(sorted(r[key].values(),reverse=True)[:2]),1) for r in rows],4)
            if comparable(data) and min(sum(r['detail']['autumn'][i][0] for i in (1,3)) for r in data)>=30:
                for j,k in enumerate(['麻辣','粉面']):
                    series('同期','同期午晚餐中'+k+'组占比',[r['同期麻辣粉面占比'][j] for r in rows],4)
    for title,key,minimum,source in [('香锅配冷饮','同园香锅配冷饮率',10,'hot'),('早餐烤烙','烤烙早餐占比',15,'morning')]:
        eligible=[r for r,t in zip(rows,data) if t[source]>=minimum]
        if len(eligible)>1:
            x,y=eligible[0],eligible[-1]
            if abs(x[key]-y[key])>=8:
                topics.append(['搭配',title+'比例变化',f"{x['year']} 年 {x[key]}%，{y['year']} 年 {y[key]}%。"])
    r=rows[-1]
    if '餐段占比' in r and data[-1]['meals']>=20:
        topics.append(['节奏','午餐和晚餐',f"{r['year']} 年，午餐占 {r['餐段占比'][1]}%，晚餐占 {r['餐段占比'][3]}%。"])
        if spending:
            p=r['月消费占比'];q=r['月餐次占比']
            if p.index(max(p))!=q.index(max(q)) and p.count(max(p))==q.count(max(q))==1:
                topics.append(['花费','两个不同的高峰',f"{p.index(max(p))+1} 月占全年支出的 {max(p)}%，{q.index(max(q))+1} 月占全年餐次的 {max(q)}%。"])
    if not strict:
        result['规律候选']=rhythm(data)
    return result

