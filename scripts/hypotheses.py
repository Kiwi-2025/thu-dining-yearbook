"""Validate agent-authored comparisons using only approved aggregate ratios.

The JSON is a declarative query, not a program, and cannot provide card text,
numeric results, paths, SQL, or executable expressions. All display content is
derived from the validated query and projected records.
"""
from calendar import monthrange
from datetime import date
import json
from pathlib import Path

from bonuses import ratio, PERIODS, FOOD_GROUPS
from portal import Stop

# Public, composable operands. Tuple: projection key, category, denominator,
# allowed indices/labels (None for scalar), whether summing is meaningful.
MONTHS = tuple(f'{i}月' for i in range(1, 13))
WEEK = ('周一', '周二', '周三', '周四', '周五', '周六', '周日')
HOURS = tuple(f'{i:02d}时' for i in range(24))
FIELDS = {
    'meal_period': ('餐段占比', '餐段', '全年记录餐次', PERIODS, True),
    'hour': ('整点占比', '开饭时刻', '全年记录餐次', HOURS, True),
    'weekday': ('星期餐次占比', '星期餐次', '全年记录餐次', WEEK, True),
    'month': ('月餐次占比', '月餐次', '全年记录餐次', MONTHS, True),
    'day_pattern': ('每日餐次分布', '每天餐次', '有食堂记录的天数', ('一餐','两餐','至少三餐'), True),
    'hall_visits': ('食堂笔数占比', '食堂笔数', '全年食堂刷卡笔数', 'halls', True),
    'hall_spend': ('食堂消费占比', '食堂支出', '全年食堂支出', 'halls', True),
    'month_spend': ('月消费占比', '月支出', '全年食堂支出', MONTHS, True),
    'weekday_spend': ('星期消费占比', '星期支出', '全年食堂支出', WEEK, True),
    'food': ('百餐品类', '窗口品类', '全部午晚餐', 'foods', False),
    'recognized_food': ('识别覆盖率', '可识别窗口覆盖率', '全部午晚餐', None, False),
    'early_lunch': ('午餐十二点前占比', '12点前午餐', '全部午餐', None, False),
    'early_dinner': ('晚餐十八点前占比', '18点前晚餐', '全部晚餐', None, False),
    'hot_to_cold': ('同园香锅配冷饮率', '桃李园香锅餐配冷饮', '该园香锅出现餐次', None, False),
    'cold_to_hot': ('冷饮中同餐香锅率', '桃李园冷饮餐配香锅', '该园冷饮出现餐次', None, False),
    'bread_breakfast': ('烤烙早餐占比', '桃李园烤烙早餐', '全部早餐', None, False),
    'autumn_period': ('同期餐段占比', '秋季餐段', '9.01–12.30同期餐次', PERIODS, True),
    'autumn_taste': ('同期麻辣粉面占比', '秋季窗口品类', '9.01–12.30同期午晚餐', FOOD_GROUPS, False),
    'autumn_spend': ('同期餐段消费占比', '秋季餐段支出', '9.01–12.30同期食堂支出', PERIODS, True),
}
SPENDING = {'hall_spend', 'month_spend', 'weekday_spend', 'autumn_spend'}
SAMPLE_FLAG = {
    'food':'午晚餐样本充足', 'recognized_food':'午晚餐样本充足',
    'early_lunch':'午餐样本充足', 'early_dinner':'晚餐样本充足',
    'hot_to_cold':'香锅样本充足', 'cold_to_hot':'冷饮样本充足',
    'bread_breakfast':'早餐样本充足', 'autumn_taste':'同期午晚餐样本充足',
}
AUTUMN = {'autumn_period','autumn_taste','autumn_spend'}


class Invalid(ValueError):
    """Error text is static; never include untrusted hypothesis input."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def read_queries(path):
    path=Path(path)
    if path.stat().st_size>65536:
        raise Stop('假设文件过大。')
    try:
        spec=json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError,UnicodeError):
        raise Stop('假设文件不是有效 JSON。') from None
    if type(spec) is not list or not 1<=len(spec)<=20:
        raise Stop('假设文件必须为 1 至 20 项的 JSON 数组。')
    return spec


def operand(view, expression):
    from yearbook import HALLS, KINDS

    require(type(expression) is dict and set(expression) in
            ({'year','metric'},{'year','metric','keys'}), '操作数格式不支持。')
    year, metric=expression['year'],expression['metric']
    require(type(year) is int and 2000<=year<=9999 and type(metric) is str and metric in FIELDS,
            '年份或指标不支持。')
    require(not (view['展示模式']=='none' and metric in SPENDING),'隐私模式不允许支出指标。')
    matches=[r for r in view['各年'] if r.get('year')==year]
    require(len(matches)==1,'当前摘要不含指定年份。')
    row=matches[0]
    field,category,denom,labels,additive=FIELDS[metric]
    require(field in row,'当前摘要无此分组。')
    flag=SAMPLE_FLAG.get(metric,'年度样本充足')
    if metric in AUTUMN:
        require(view.get('满足秋季同期条件') is True,'同期范围或样本不满足要求。')
    require(row.get(flag) is True,'分母样本不足或摘要无样本标志。')
    try:
        end=date.fromisoformat(row['until'])
        first=row['first']
    except (TypeError,KeyError,ValueError):
        raise Invalid('日期覆盖无效。') from None
    require(type(first) is int and 1<=first<=end.month and end.year==year,'日期覆盖无效。')
    vals=row[field]
    keys=expression.get('keys',[])
    require(type(keys) is list and all(type(k) is str for k in keys)
            and len(set(keys))==len(keys),'分组键无效或重复。')
    if labels is None:
        require(not keys,'该指标不需要分组键。')
        selected=[vals]
        label=f'{year} {category}'
    else:
        dictionary=labels in ('halls','foods')
        allowed=HALLS if labels=='halls' else tuple(KINDS) if labels=='foods' else labels
        require(1<=len(keys)<=len(allowed) and set(keys)<=set(allowed),
                '分组键不在该指标允许范围内。')
        require(additive or len(keys)==1,'该指标的类别可重叠，不允许加总。')
        require(len(keys)<len(allowed) or len(keys)==1,'全部互斥类别合计没有新的信息。')
        if labels==MONTHS:
            require(all(first <= MONTHS.index(k)+1 <= end.month for k in keys),'包含未覆盖月份。')
            require(end.day==monthrange(end.year,end.month)[1] or MONTHS[end.month-1] not in keys,
                    '包含未结束末月。')
        if labels=='foods':
            require(row.get('品类样本标志',{}).get(keys[0]) is True,'品类记录不足。')
        if dictionary:
            require(type(vals) is dict,'分组格式不正确。')
            # Every allowed food is explicitly represented. Halls absent from
            # a valid complete ranking have no records for that year.
            selected=[vals.get(k,0 if labels=='halls' else None) for k in keys]
        else:
            require(type(vals) is list and len(vals)==len(allowed),'分组格式不正确。')
            selected=[vals[allowed.index(k)] for k in keys]
        label=f"{year} {category}·{'＋'.join(keys)}"
    require(all(ratio(v) for v in selected),'比例缺失或不合法。')
    error=.05*len(selected)  # rounding uncertainty in displayed percentage points
    value=sum(selected)
    require(value<=100+error+1e-9,'比例加总超过允许范围。')
    value=round(min(value,100),1)
    coverage=('同期',) if metric in AUTUMN else (first,end.strftime('%m-%d'))
    return {'label':label,'percent':value,'denominator':denom},coverage,error,metric


def evaluate(view, queries):
    """Return cards and a rejection report. Unsupported/false claims never render."""
    cards=[]; checks=[]; used=set()
    for i,q in enumerate(queries,1):
        id=f'hypothesis-{i:02d}'
        try:
            require(type(q) is dict and set(q) in
                    ({'left','right','relation'},{'left','right','relation','min_gap_pp'}),
                    '假设仅接受左右操作数、比较关系和差异门槛。')
            relation=q['relation'];gap=q.get('min_gap_pp',5)
            require(type(relation) is str and relation in ('gt','lt','different'),
                    '比较关系必须为 gt、lt 或 different。')
            require(type(gap) in (int,float) and 3<=gap<=100,'差异门槛须在3–100个百分点之间。')
            left,lc,le,lm=operand(view,q['left'])
            right,rc,re,rm=operand(view,q['right'])
            require(lc==rc,'比较时间窗不一致；请选共同覆盖范围或同期指标。')
            require(left['label']!=right['label'],'不能将同一操作数与自身比较。')
            # Refuse a pure share-sum-vs-component tautology from the same field.
            if q['left']['year']==q['right']['year'] and lm==rm:
                a,b=set(q['left'].get('keys',[])),set(q['right'].get('keys',[]))
                require(not (a<=b or b<=a),'同指标集合包含关系是必然差异，不是新发现。')
            delta=round(left['percent']-right['percent'],1)
            direction={'gt':delta>0,'lt':delta<0,'different':delta!=0}[relation]
            if not direction or abs(delta)+1e-9<gap+le+re:
                checks.append({'id':id,'status':'rejected','reason':'方向或差异门槛未通过（计入显示舍入）',
                               'values':[left,right]})
                continue
            signature=tuple(sorted((left['label'],right['label'])))
            require(signature not in used,'同一对指标已验证，避免重复出图。')
            used.add(signature)
            years=sorted({q['left']['year'],q['right']['year']})
            span=str(years[0]) if len(years)==1 else f'{years[0]}–{years[-1]}'
            shared=lm==rm and set(q['left'].get('keys',[]))==set(q['right'].get('keys',[]))
            if shared and len(years)==2:
                later_higher=(delta>0)==(q['left']['year']>q['right']['year'])
                subtitle='后一年占比更高。' if later_higher else '后一年占比更低。'
                display=[left,right] if q['left']['year']<q['right']['year'] else [right,left]
            else:
                subtitle='第一项占比更高。' if delta>0 else '第二项占比更高。'
                display=[left,right]
            card=dict(id=id,topic='自主发现',score=abs(delta),years=span,
                      title=FIELDS[lm][1]+'的对照，' if lm==rm else '两个指标的对照，',
                      subtitle=subtitle,
                      note=('共同同期' if lc==('同期',) else f'记录范围：{lc[0]}月至{lc[1]}')+
                            ' · 描述性比较，不代表因果或显著性',
                      values=display)
            cards.append(card)
            checks.append({'id':id,'status':'accepted','values':[left,right],'gap_pp':abs(delta)})
        except Invalid as e:
            checks.append({'id':id,'status':'rejected','reason':str(e)})
        except (KeyError,TypeError,ValueError,IndexError,AttributeError):
            checks.append({'id':id,'status':'rejected','reason':'缺少安全的比较数据或格式不正确。'})
    return sorted(cards,key=lambda c:(-c['score'],c['id'])),checks


def snapshot(view):
    """Expose only composable, eligible, numeric operands on explicit request."""
    from yearbook import HALLS,KINDS
    result=[]
    for row in view.get('各年',[]):
        year=row.get('year')
        if type(year) is not int or not 2000<=year<=9999:
            continue
        metrics={}
        for metric,(_,category,denom,labels,additive) in FIELDS.items():
            keys=HALLS if labels=='halls' else tuple(KINDS) if labels=='foods' else labels
            if keys is None:
                try:
                    val,coverage,_,_=operand(view,{'year':year,'metric':metric})
                    metrics[metric]={'label':category,'denominator':denom,'percent':val['percent'],
                                     'coverage':coverage}
                except (Invalid,KeyError,TypeError,ValueError,IndexError,AttributeError):
                    pass
                continue
            eligible={}
            for key in keys:
                try:
                    val,coverage,_,_=operand(view,{'year':year,'metric':metric,'keys':[key]})
                    eligible[key]=val['percent']
                except (Invalid,KeyError,TypeError,ValueError,IndexError,AttributeError):
                    pass
            if eligible:
                metrics[metric]={'label':category,'denominator':denom,'percent_by_key':eligible,
                                 'can_sum':additive,'coverage':coverage}
        result.append({'year':year,'metrics':metrics})
    return result
