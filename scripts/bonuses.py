"""Evidence-backed optional cards, built only from the privacy projection.

No free-form title, text, HTML, raw amounts or transaction data from an agent is
accepted. The agent chooses stable IDs; the renderer recomputes their evidence.
"""
from datetime import date
from math import isfinite

from portal import Stop

PERIODS = ('早餐', '午餐', '午后', '晚餐', '夜间')
FOOD_GROUPS = ('麻辣组', '粉面组')


def ratio(value):
    return type(value) in (int, float) and isfinite(value) and 0 <= value <= 100


def candidates(view):
    from yearbook import HALLS, KINDS

    rows = view.get('各年', [])
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4:
        return []
    if not all(isinstance(r, dict) and type(r.get('year')) is int
               and 2000 <= r['year'] <= 9999 for r in rows):
        return []
    out = []

    def add(id, topic, score, years, title, subtitle, note, items):
        if len(items) < 2 or len(items) > 4 or not all(ratio(v) for _, v in items):
            return
        out.append(dict(id=id, topic=topic, score=round(score, 3), years=years,
                        title=title, subtitle=subtitle, note=note,
                        values=[dict(label=label, percent=v) for label, v in items]))

    def enough(row, flag, count, threshold):
        return row.get(flag) is True or (type(row.get(count)) is int and row[count] >= threshold)

    mode = view.get('展示模式')
    if mode not in ('relative', 'percent', 'none'):
        return []
    last = rows[-1]
    # A conditional probability and its converse have different denominators.
    a, b = last.get('同园香锅配冷饮率'), last.get('冷饮中同餐香锅率')
    if (enough(last, '香锅样本充足', 'hot', 10)
            and enough(last, '冷饮样本充足', 'cold', 10)
            and (last.get('搭配样本充足') is True or
                 type(last.get('paired')) is int and last['paired'] >= 3)
            and ratio(a) and ratio(b) and abs(a-b) >= 10):
        add('pair-directions', '搭配', abs(a-b), str(last['year']),
            '两种搭配方向，', '原来并不一样。',
            '桃李园窗口 · 各自以出现该窗口的餐次为分母 · 不代表确切套餐',
            [('香锅餐配冷饮', a), ('冷饮餐配香锅', b)])

    # Spending-only cross-metric contrasts. Never even inspect spending in none.
    if mode != 'none':
        gaps = []
        for row in rows:
            if not enough(row, '年度样本充足', 'meals', 30):
                continue
            cost, visits = row.get('食堂消费占比'), row.get('食堂笔数占比')
            if not isinstance(cost, dict) or not isinstance(visits, dict):
                continue
            for hall in HALLS:
                a, b = cost.get(hall), visits.get(hall)
                if ratio(a) and ratio(b) and max(a,b) >= 10 and abs(a-b) >= 5:
                    gaps.append((abs(a-b), row['year'], hall, a, b))
        if gaps:
            score, year, hall, a, b = max(gaps)
            add('hall-share-gap', '食堂', score, str(year), hall+'的两种占比，',
                '不完全相同。', '支出份额与刷卡笔数份额分母不同 · 不等同于价格变化',
                [('支出占比', a), ('笔数占比', b)])
        # Only covered, complete months; tied peaks do not get a fabricated winner.
        spend, meals = last.get('月消费占比'), last.get('月餐次占比')
        try:
            end = date.fromisoformat(last['until'])
            first = last['first']
            from calendar import monthrange
            covered = range(first, end.month if end.day == monthrange(end.year,end.month)[1] else end.month-1)
            usable = [i for i in covered if 0 <= i < 12 and ratio(spend[i]) and ratio(meals[i])]
        except (KeyError, TypeError, ValueError, IndexError):
            usable = []
        if enough(last, '年度样本充足', 'meals', 30) and len(usable)>=2:
            x,y=max(usable,key=lambda i:spend[i]),max(usable,key=lambda i:meals[i])
            if (x!=y and sum(spend[i]==spend[x] for i in usable)==1
                    and sum(meals[i]==meals[y] for i in usable)==1
                    and spend[x]-spend[y]>=1 and meals[y]-meals[x]>=1):
                add('month-peak-gap', '月度', spend[x]-spend[y]+meals[y]-meals[x]+5,
                    str(last['year']), '两个不同的高峰，', '花费和餐次错开。',
                    '首个记录月与未结束末月除外 · 比例分母为当年全部记录',
                    [(f'{x+1}月支出',spend[x]),(f'{x+1}月餐次',meals[x]),
                     (f'{y+1}月支出',spend[y]),(f'{y+1}月餐次',meals[y])])

    # Cross-year comparison uses exactly the shared autumn window or full years.
    if len(rows)>=2 and view.get('满足秋季同期条件') is True:
        try:
            valid = all(r['first']<=9 and r['until'][5:]>='12-30' for r in rows)
            series = [r['同期餐段占比'] for r in rows]
            if valid and all(len(v)==5 and all(ratio(x) for x in v) for v in series):
                i=max(range(5),key=lambda j:abs(series[-1][j]-series[0][j]))
                delta=series[-1][i]-series[0][i]
                if abs(delta)>=5:
                    add('autumn-shift','饭点',abs(delta),f"{rows[0]['year']}–{last['year']}",
                        '同一段秋天，', PERIODS[i]+'占比'+('高了。' if delta>0 else '低了。'),
                        '每年9月1日到12月30日 · 分母为各年同期全部餐次',
                        [(str(r['year']),v[i]) for r,v in zip(rows,series)])
            groups=[r['同期麻辣粉面占比'] for r in rows]
            if valid and all(r.get('同期午晚餐样本充足') is True for r in rows) and all(
                    len(v)==2 and all(ratio(x) for x in v) for v in groups):
                i=max(range(2),key=lambda j:abs(groups[-1][j]-groups[0][j]))
                delta=groups[-1][i]-groups[0][i]
                if abs(delta)>=4:
                    add('autumn-taste','口味',abs(delta),f"{rows[0]['year']}–{last['year']}",
                        '同期窗口偏好，', FOOD_GROUPS[i]+'占比'+('高了。' if delta>0 else '低了。'),
                        '每年9月1日到12月30日 · 分母为同期午晚餐 · 按窗口推测',
                        [(str(r['year']),v[i]) for r,v in zip(rows,groups)])
        except (KeyError, TypeError, ValueError, IndexError):
            pass

    def complete(row):
        return row.get('first')==1 and row.get('until')==f"{row['year']}-12-31"

    if len(rows)>=2 and all(complete(r) and enough(r,'午晚餐样本充足','main',30) for r in rows):
        shifts=[]
        for food in KINDS:
            vals=[r.get('百餐品类',{}).get(food) for r in rows]
            supported=any(r.get('品类样本标志',{}).get(food) is True or
                          type(r.get('foods',{}).get(food)) is int and r['foods'][food]>=10 for r in rows)
            if supported and all(ratio(v) for v in vals) and max(vals)>=5 and abs(vals[-1]-vals[0])>=5:
                shifts.append((abs(vals[-1]-vals[0]),food,vals))
        if shifts:
            score,food,vals=max(shifts)
            add('taste-shift','口味',score,f"{rows[0]['year']}–{last['year']}",
                '窗口偏好变化，', food+('更常出现。' if vals[-1]>vals[0] else '更少出现。'),
                '各年记录跨1至12月 · 分母为全部午晚餐 · 品类可重叠',
                [(str(r['year']),v) for r,v in zip(rows,vals)])
    return sorted(out,key=lambda c:(-c['score'],c['id']))


def select(available, limit=0, ids=None):
    by_id={c['id']:c for c in available}
    if ids is not None:
        if len(ids)>3 or len(set(ids))!=len(ids) or any(i not in by_id for i in ids):
            raise Stop('彩蛋编号无效、重复或当前数据证据不足（最多三张）。')
        return [by_id[i] for i in ids]
    selected=[]
    for c in available:
        if len(selected)>=limit:
            break
        if not any(x['topic']==c['topic'] for x in selected):
            selected.append(c)
    return selected
