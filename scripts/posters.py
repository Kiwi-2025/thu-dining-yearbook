"""Typeset the nine annual cards from privacy-filtered statistics, entirely offline."""

from calendar import monthrange
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from art import (
    GOLD,
    INK,
    LILAC,
    LIME,
    MILK,
    ORANGE,
    PURPLE,
    bowl,
    calendar_icon,
    circle,
    clock,
    cover,
    flower,
    pot,
    rect,
    shop,
    tea,
    text,
)
from portal import Stop, launch

BG = [INK, MILK, LIME, PURPLE, MILK, INK, LILAC, MILK, PURPLE]
PERIODS = ['早餐', '午餐', '午后', '晚餐', '夜间']
WEEK = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']


def percent(v):
    return '—' if v is None else f'{v:.1f}%'


def frame(n, year, title, body, note, end, demo, background=None, sequence=None):
    bg = background or BG[n - 1]
    fg = MILK if bg in (INK, PURPLE) else INK
    accent = LIME if fg == MILK else PURPLE
    seq = sequence or (f'{n:02d} / 09' if n else '对比')
    header = '清华食堂年鉴' + (' · 模拟' if demo else '')
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1440">'
        + rect(0, 0, 1080, 1440, bg)
        + flower(84, 71, 42, accent, bg)
        + text(122, 82, header, 32, fg, width=292)
        + text(434, 82, year, 31, fg, width=206)
        + text(887, 82, title, 31, fg, 'end', 226)
        + text(1016, 82, seq, 27, fg, 'end', 110)
        + rect(64, 114, 952, 3, fg)
        + body
        + rect(64, 1317, 952, 2, fg)
        + text(64, 1368, note, 25, fg, width=738, weight=550)
        + text(1016, 1368, end, 25, fg, 'end', 203)
        + '</svg>'
    )


def heading(first, second, fg=INK, accent=PURPLE, icon=None):
    if icon is None:
        icon = bowl(884, 280, 0.69, LIME if fg == MILK else GOLD, 9)
    return text(64, 250, first, 79, fg, width=702) + text(64, 357, second, 79, accent, width=702) + icon


def band(label, y=423, color=INK, fg=MILK):
    return rect(64, y, 952, 88, color, 44) + text(540, y + 57, label, 34, fg, 'middle', 888)


def stats(items, y=1040, height=212, bg=MILK):
    part = 952 / len(items)
    result = rect(64, y, 952, height, bg, 42)
    for i, (value, label) in enumerate(items):
        x = 64 + part * (i + 0.5)
        if i:
            result += rect(x - part / 2, y + height * 0.22, 3, height * 0.56, LILAC)
        result += text(
            x,
            y + height * 0.51,
            value,
            66 if len(items) <= 3 else 50,
            PURPLE if i == 1 else INK,
            'middle',
            part - 24,
        )
        result += text(x, y + height * 0.76, label, 27, INK, 'middle', part - 16, 600)
    return result


def bars(items, top=572, height=648, fill=PURPLE, fg=INK, track='#e9dfed'):
    """All bars have a common zero and scale. The numeric labels retain their units."""
    peak = max((v for _, v, _ in items), default=0) or 1
    out = ''
    step = min(124, height / max(1, len(items)))
    for i, (label, v, value) in enumerate(items):
        y = top + (i + 0.5) * step
        out += text(68, y + 13, label, 35, fg, width=219)
        out += rect(303, y - 18, 500, 36, track, 18)
        if v:
            out += rect(303, y - 18, 500 * v / peak, 36, ORANGE if i == 0 else fill, 18)
        out += text(1012, y + 13, value, 36, fg, 'end', 195)
    return out


def columns(values, labels, bottom=942, height=252, fills=None, fg=INK):
    peak = max((v or 0 for v in values), default=0) or 1
    step = 946 / len(labels)
    out = rect(64, bottom, 952, 3, fg)
    for i, (value, name) in enumerate(zip(values, labels)):
        x = 67 + step * (i + 0.5)
        fill = fills[i] if fills else (ORANGE if value == peak else PURPLE)
        if value is None:
            out += text(x, bottom - 25, '—', 29, '#937fa8', 'middle')
        if value:
            h = height * value / peak
            out += rect(x - step * 0.31, bottom - h, step * 0.62, h, fill, min(11, h / 2))
            out += text(x, bottom - h - 18, percent(value), 31, fg, 'middle', step - 4)
        out += text(x, bottom + 49, name, 29, fg, 'middle', step - 3)
    return out


def series_pair(left, right, bg=LILAC):
    out = rect(64, 456, 952, 470, bg, 52)
    for x, (label, value, color) in zip([304, 776], [left, right]):
        if label in ('午餐', '晚餐'):
            out += clock(x, 635, 0.91, 12 if label == '午餐' else 6)
        elif '饮' in label or '茶' in label or '水吧' in label:
            out += tea(x, 635, 0.79)
        elif '锅' in label or '麻辣' in label:
            out += pot(x, 635, 0.84)
        else:
            out += bowl(x, 635, 0.82, color, -8 if x == 304 else 8)
        out += text(x, 812, label, 45, INK, 'middle', 395) + text(x, 878, value, 41, PURPLE, 'middle', 375)
    sign = '和' if left[0] == '午餐' else '+'
    return out + circle(540, 648, 48, INK) + text(540, 665, sign, 50, LIME, 'middle')


def calendar(row, strict):
    end = date.fromisoformat(row['until'])
    out = ''
    for i, rate in enumerate(row['月打卡率']):
        month = i + 1
        x, y = 64 + 326 * (i % 3), 567 + 185 * (i // 3)
        out += text(x, y, f'{month} 月', 32, MILK)
        if rate is None:
            out += text(x + 280, y, '—', 30, LILAC, 'end')
            continue
        cap = end.day if month == end.month else monthrange(end.year, month)[1]
        if strict:
            out += text(x + 280, y, percent(rate), 31, LIME, 'end')
            out += rect(x, y + 34, 280, 46, '#60477a', 16) + rect(x, y + 34, 2.8 * rate, 46, LIME, 16)
        else:
            days = row['月度餐次与天数'][i][1]
            out += text(x + 280, y, f'{days} / {cap} 天', 30, LIME if days == cap else LILAC, 'end')
            for j in range(cap):
                out += rect(
                    x + 25 * (j % 11), y + 25 + 26 * (j // 11), 21, 21, LIME if j < days else '#60477a', 5
                )
    return out


def annual(r, mode, demo=False, amounts=None):
    from yearbook import HALLS, KINDS

    y = r['year']
    end = date.fromisoformat(r['until'])
    if not 1 <= r['first'] <= end.month or end.year != y:
        raise Stop('摘要日期不一致。')
    strict = mode == 'percent'
    spending = mode != 'none'
    period = r['餐段占比']
    place = r['食堂笔数占比']
    hall = r['食堂消费占比'] if spending else place
    if not hall or not set(hall) <= set(HALLS) or not set(place) <= set(HALLS):
        raise Stop('摘要中有无法确认的食堂。')
    ranked = sorted(hall.items(), key=lambda e: (-e[1], e[0]))
    first, share = ranked[0]
    unit = '支出占比' if spending else '刷卡笔数占比'
    span = f'{r["first"]:02d} 月至 {end:%m.%d}'
    pages = []

    def add(title, body, note):
        pages.append(frame(len(pages) + 1, y, title, body, note, span, demo))

    tagline = '看看这一年的开饭节奏' if strict else f'在清华园，吃了约 {r["meals"]:,} 餐'
    totals = (
        [(percent(period[i]), PERIODS[i] + '占比') for i in (0, 1, 3)]
        if strict
        else [(f'{r["tx"]:,}', '刷卡笔数'), (r['days'], '用餐天数'), (len(place), '去过的食堂')]
    )
    if amounts:
        totals[0] = (f'{amounts["cents"] / 100:,.2f}', '食堂支出 / 元')
    add(
        '年度开饭记录',
        text(540, 253, '我的清华食堂年鉴', 99, MILK, 'middle', 944)
        + text(540, 351, tagline, 48, LIME, 'middle', 930)
        + cover()
        + stats(totals, 1028, 231),
        '仅统计可识别的食堂 · 同日从首笔起 45 分钟内合为一餐',
    )

    top = '位居前列' if len(ranked) > 1 and ranked[1][1] == share else '排在第一'
    lead = f'{first}{top}'
    prices = {k: c for k, _, c, _ in amounts['detail']['halls']} if amounts else {}
    entries = [(h, v, f'{prices[h] / 100:,.2f} 元' if amounts else percent(v)) for h, v in ranked[:7]]
    add(
        '我的食堂榜',
        heading('这一年的食堂榜，', lead + '。', icon=shop())
        + band(f'{first}的{unit}为 {percent(share)}')
        + bars(entries, 564, 683),
        f'按{unit}排序 · 最多展示前七家' if not strict else f'按{unit}排序',
    )

    foods = sorted(
        ((k, v) for k, v in r['百餐品类'].items() if v and k in KINDS), key=lambda e: (-e[1], e[0])
    )
    if foods:
        label, ratio = foods[0]
        caption = '午晚餐的窗口里，'
        add(
            '窗口偏好',
            heading(
                caption,
                f'{label}有记录。' if not r['午晚餐样本充足'] or ratio < 5 else f'{label}常出场。',
                icon=pot(),
            )
            + band(f'可识别品类的午晚餐占 {percent(r["识别覆盖率"])}')
            + bars([(k, v, percent(v)) for k, v in foods[:6]], fill=PURPLE, track='#c9e25b'),
            '按窗口名估计 · 分母为全部午晚餐 · 同餐可出现多个品类',
        )
    elif not strict:
        visits = sorted(r['食堂笔数与天数'], key=lambda e: (-e[2], e[0]))
        if any(h not in HALLS for h, n, d in visits):
            raise Stop('食堂名称未通过校验。')
        favorite, _, days = visits[0]
        add(
            '常去的食堂',
            heading(
                '按到访天数看，',
                f'最常去{favorite}。' if len(visits) == 1 or visits[1][2] < days else f'{favorite}并列第一。',
                icon=calendar_icon(),
            )
            + band(f'有 {days} 天在{favorite}刷过卡')
            + bars([(k, d, f'{d} 天') for k, n, d in visits[:7]], track='#c9e25b'),
            '按食堂分别计算打卡天数 · 同一天可能去过多家食堂',
        )
    else:
        order = sorted(place.items(), key=lambda e: (-e[1], e[0]))
        add(
            '刷卡足迹',
            heading('看刷卡笔数，', f'{order[0][0]}在前列。', icon=calendar_icon())
            + band('每家食堂占全部食堂刷卡笔数的比例')
            + bars([(k, v, percent(v)) for k, v in order[:7]], fill=PURPLE, track='#c9e25b'),
            '缺少可辨认的食品窗口 · 一餐可以刷卡多次',
        )

    pairs = r['搭配餐次占比']
    if pairs:
        from metrics import WINDOWS

        h, a, b, v = pairs[0]
        if h not in HALLS or not {a, b} <= WINDOWS:
            raise Stop('摘要中的窗口不在允许的范围内。')
        add(
            '年度搭档',
            heading(h + '的', '同餐组合。', MILK, LIME, tea(scale=0.73))
            + series_pair((a, h, LIME), (b, h, GOLD))
            + text(540, 1060, '这组搭配占全部餐次的', 43, MILK, 'middle')
            + text(540, 1214, percent(v), 145, LIME, 'middle'),
            '同餐只计一次 · 不能据此推断具体套餐',
        )
    else:
        add(
            '午晚餐对照',
            heading('午餐和晚餐，', '几点就开动？', MILK, LIME)
            + series_pair(('午餐', '中午十二点前', LIME), ('晚餐', '傍晚六点前', GOLD))
            + stats(
                [
                    (percent(r['午餐十二点前占比']), '占全部午餐'),
                    (percent(r['晚餐十八点前占比']), '占全部晚餐'),
                ]
            ),
            '按每餐第一笔记录统计 · 两个比例各用对应餐段作分母',
        )

    monthly = r['月消费占比'] if spending else r['月餐次占比']
    high = monthly.index(max(monthly))
    metric = '支出' if spending else '餐次'
    message = (
        f'{high + 1} 月{metric}占比最高。'
        if monthly.count(max(monthly)) == 1
        else f'{high + 1} 月{metric}占比居前。'
    )
    add(
        '十二个月',
        heading('把一年摊开看，', message, icon=calendar_icon())
        + band(f'各月{metric}占本年已记录{metric}的比例')
        + columns(
            [v if r['first'] <= j <= end.month else None for j, v in enumerate(monthly, 1)],
            [f'{i + 1}月' for i in range(12)],
        )
        + stats(
            [
                (percent(max(monthly)), f'{high + 1} 月{metric}占比'),
                (percent(r['月餐次占比'][high]), f'{high + 1} 月餐次占比')
                if spending
                else (percent(r['月打卡率'][high]), f'{high + 1} 月打卡率'),
            ],
            bg=LILAC,
        ),
        '当月未结束时只计至截止日 · 灰色横线表示未覆盖',
    )

    title = (
        ('按月看打卡率，', '哪月来得最勤？')
        if strict
        else (f'连续打卡 {r["最长连续天数"]} 天，', f'共来了 {r["days"]} 天。')
    )
    add(
        '用餐日历',
        heading(*title, MILK, LIME)
        + text(
            65, 453, '各月有食堂记录的天数占比' if strict else '亮格代表有记录的天数，按月汇总排列', 33, MILK
        )
        + calendar(r, strict),
        '当月有记录的天数除以截至当日的日数' if strict else '方格按数量排列，不对应具体日期 · 空白月份无覆盖',
    )

    if strict:
        i = period.index(max(period))
        title, sub = '一天的饭点，', f'{PERIODS[i]}占比最高。'
        line = '各整点时段占全年餐次的比例'
        face = clock(887, 265, 0.98, [8, 12, 15, 18, 22][i])
    else:
        slot, count = r['半小时峰值']
        h, m = divmod(slot * 30, 60)
        title, sub = '最热闹的半小时，', f'{h:02d}:{m:02d} 开始。'
        line = f'{h:02d}:{m:02d} 至 {h:02d}:{m + 29:02d}，共记录 {count} 餐'
        face = clock(887, 265, 0.98, h, m)
    hours = r['整点占比']
    lo = min([6] + [i for i, v in enumerate(hours) if v])
    hi = max([21] + [i for i, v in enumerate(hours) if v]) + 1
    colors = [PURPLE if 10 <= i < 14 else ORANGE if 16 <= i < 20 else INK for i in range(lo, hi)]
    add(
        '开饭时刻',
        heading(title, sub, INK, INK, face)
        + band(line)
        + text(65, 610, '每小时开餐占比', 32)
        + text(1015, 610, '按每餐首笔时间统计', 26, INK, 'end')
        + columns(hours[lo:hi], [f'{i:02d}' for i in range(lo, hi)], 925, 235, colors)
        + stats([(percent(period[i]) if strict else r['餐段次数'][i], p) for i, p in enumerate(PERIODS)]),
        '早餐 05–10 · 午餐 10–14 · 午后 14–16 · 晚餐 16–20 · 夜间 20–05',
    )

    week = r['星期餐次占比']
    day = WEEK[week.index(max(week))]
    day_title = f'{day}占比最高。' if week.count(max(week)) == 1 else f'{day}占比居前。'
    add(
        '一周七天',
        heading('一周里的饭点，', day_title, icon=calendar_icon())
        + band('按星期汇总全年餐次')
        + columns(week, WEEK, 930, 290)
        + stats(
            [
                (percent(v), label)
                for v, label in zip(r['每日餐次分布'], ['一天一餐', '一天两餐', '至少三餐'])
            ],
            bg=LILAC,
        ),
        '上图按餐次统计 · 下图按有食堂记录的天数统计',
    )

    closing = '年度结账单' if spending else '年度餐单'
    summary = [(first, share)]
    if len(ranked) > 1:
        summary.append(ranked[1])
    if len(ranked) > 2:
        summary.append(('其余食堂', round(max(0, 100 - sum(v for _, v in summary)), 1)))
    bill = rect(64, 469, 952, 738, MILK, 44)
    for i in range(25):
        bill += circle(94 + 37 * i, 1206, 12, PURPLE)
    bill += text(124, 571, unit, 40) + text(951, 571, y, 40, PURPLE, 'end')
    bill += rect(124, 614, 827, 4, INK)
    for i, (name, v) in enumerate(summary):
        by = 716 + 107 * i
        bill += circle(147, by - 12, 15, [PURPLE, ORANGE, INK][i]) + text(193, by, name, 45)
        bill += text(947, by, percent(v), 52, INK, 'end')
    bill += rect(125, 1008, 826, 3, INK)
    last = (
        f'合计 {amounts["cents"] / 100:,.2f} 元 · 每餐 {amounts["cents"] / 100 / amounts["meals"]:.2f} 元'
        if amounts
        else '愿下一餐，也吃得热气腾腾。'
    )
    bill += text(540, 1120, last, 44, PURPLE, 'middle', 810)
    add(
        closing,
        heading('今天吃什么？', '明天接着想。', MILK, LIME) + bill,
        '按本年已记录的食堂数据汇总 · 百分比经四舍五入',
    )
    return pages


def comparison(rows, demo, autumn=False):
    years = f'{rows[0]["year"]}–{rows[-1]["year"]}'
    body = (
        heading('每年同一段秋天，', '三餐各占多少？', MILK, LIME)
        if autumn
        else heading('这几年的饭点，', '有没有提前？', MILK, LIME, clock(890, 265, 0.91, 11, 30))
    )
    body += band(
        '每年 9 月 1 日至 12 月 30 日 · 各餐段占同期餐次的比例'
        if autumn
        else '早餐占全部餐次的比例，午晚餐分别看开饭时间',
        color=LIME,
        fg=INK,
    )
    labels = ('早餐', '午餐', '晚餐') if autumn else ('早餐占比', '午餐 12 点前', '晚餐 18 点前')
    for x, label in zip((360, 610, 860), labels):
        body += text(x, 615, label, 35, MILK, 'middle')
    for i, r in enumerate(rows):
        values = (
            [r['同期餐段占比'][k] for k in (0, 1, 3)]
            if autumn
            else [r['早餐占比'], r['午餐十二点前占比'], r['晚餐十八点前占比']]
        )
        y = 724 + 153 * i
        body += text(66, y, r['year'], 47, MILK)
        if not autumn:
            body += text(68, y + 49, f'{r["first"]}–{date.fromisoformat(r["until"]).month} 月', 25, LILAC)
        for x, j, c in ((360, 0, LIME), (610, 1, LILAC), (860, 2, ORANGE)):
            body += text(x, y, percent(values[j]), 47, c, 'middle', 232)
            body += rect(x - 99, y + 27, 198, 22, '#60477a', 11) + rect(
                x - 99, y + 27, (values[j] or 0) * 1.98, 22, c, 11
            )
    return frame(
        0,
        years,
        '秋季同期' if autumn else '历年饭点',
        body,
        '各列同尺度 · 午后和夜间计入分母，未单列'
        if autumn
        else '午餐、晚餐的比例各以该餐段为分母 · 横线表示无记录',
        '食堂年鉴',
        demo,
        INK,
    )


def bonus_card(candidate, index, demo):
    """Use the same type system and a fixed 0–100% axis for all evidence."""
    icons={'搭配':tea(884,280,.78),'饭点':clock(884,280,.90,11,30),
           '食堂':shop(),'月度':calendar_icon(),'口味':pot(884,280,.8)}
    body=heading(candidate['title'],candidate['subtitle'], MILK,LIME,icons.get(candidate['topic']))
    body+=band('从真实记录找到的额外观察' if not demo else '虚构记录中的额外观察',
               color=LIME,fg=INK)
    if candidate.get('series'):
        # Full verified series: equal-width columns, fixed 0–100% scale.
        vals=candidate['values']
        step=952/len(vals);bottom=1020;height=390
        body+=rect(64,bottom,952,3,MILK)
        body+=text(64,570,'各时间点占比 · 同一比例尺度',32,LILAC)
        for i,item in enumerate(vals):
            x=64+step*(i+.5);value=item['percent'];h=height*value/100
            body+=rect(x-step*.26,bottom-height,step*.52,height,'#60477a',10)
            if value:
                body+=rect(x-step*.26,bottom-h,step*.52,h,LIME if i%2==0 else ORANGE,8)
            body+=text(x,bottom-h-15,percent(value),34,MILK,'middle',step-4)
            body+=text(x,bottom+53,item['label'],29,MILK,'middle',step-4)
        body+=text(64,1150,'每个时间点分母：'+vals[0]['denominator'],32,LILAC,width=952)
    else:
        for i, item in enumerate(candidate['values']):
            y=600+i*(190 if 'denominator' in item else 153)
            value=item['percent']
            body+=text(64,y,item['label'],38,MILK,width=650)
            body+=text(1016,y,percent(value),46,LIME,'end',250)
            body+=rect(64,y+34,952,37,'#60477a',18)
            body+=rect(64,y+34,952*value/100,37,LIME if i%2==0 else ORANGE,18)
            if 'denominator' in item:
                body+=text(64,y+113,'分母：'+item['denominator'],30,LILAC,width=950)
    if len(candidate['values'])==2:
        a,b=(v['percent'] for v in candidate['values'])
        body+=stats([(f'{abs(a-b):.1f}', '两项占比相差 · 百分点')],y=955,height=190,bg=LILAC)
    body+=text(64,1225,'所有色条从 0% 到 100% · 按标注口径比较',31,LILAC)
    return frame(0,candidate['years'],'年度彩蛋',body,candidate['note'],'额外发现',
                 demo,INK,sequence=f'EX {index:02d}')


def render(view, target, demo=False, full_data=None, bonuses=()):
    from playwright.sync_api import sync_playwright
    from privacy import present

    mode = view['展示模式']
    amounts = None
    if mode == 'full':
        # The CLI validates the original array before projecting it.
        if not full_data:
            raise Stop('金额版需要使用完整汇总。')
        amounts = full_data[-1]
        view = present(full_data, 'relative')
    rows = view['各年']
    for r in rows:
        if (
            type(r.get('year')) is not int
            or not 2000 <= r['year'] <= 9999
            or type(r.get('first')) is not int
            or not 1 <= r['first'] <= 12
        ):
            raise Stop('年份或月份无效。')
        if mode != 'percent' and '餐段占比' in r:
            counts = [r[k] for k in ('tx', 'days', 'meals', '最长连续天数')]
            counts += r['餐段次数'] + r['半小时峰值']
            counts += [x for _, n, d in r['食堂笔数与天数'] for x in (n, d)]
            if not all(type(n) is int and 0 <= n <= 5000 for n in counts):
                raise Stop('摘要计数无效。')
        for k in (
            '餐段占比',
            '整点占比',
            '星期餐次占比',
            '月餐次占比',
            '每日餐次分布',
            '同期餐段占比',
            '月消费占比',
            '月打卡率',
        ):
            if not all(v is None or (type(v) in (float, int) and 0 <= v <= 100) for v in r.get(k, [])):
                raise Stop('摘要比例无效。')
        ratios = [r[k] for k in ('早餐占比', '午餐十二点前占比', '晚餐十八点前占比') if k in r]
        for key in ('食堂消费占比', '食堂笔数占比', '百餐品类'):
            ratios.extend(r.get(key, {}).values())
        if any(v is not None and (type(v) not in (int, float) or not 0 <= v <= 100) for v in ratios):
            raise Stop('摘要比例无效。')
    if not 1 <= len(rows) <= 4 or not all('餐段占比' in r for r in rows):
        raise Stop('缺少年度分组，无法生成完整九图。')
    pages = annual(rows[-1], mode, demo, amounts)
    documents = {f'{n:02d}.png': page for n, page in enumerate(pages, 1)}
    documents['grid.png'] = ''.join(pages)
    for i, candidate in enumerate(bonuses,1):
        documents[f'extra-{i:02d}.png'] = bonus_card(candidate,i,demo)
    if len(rows) > 1:
        documents['years.png'] = comparison(rows, demo)
        if view['满足秋季同期条件']:
            documents['autumn.png'] = comparison(rows, demo, True)
    target = Path(target)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp, sync_playwright() as pw:
        browser = launch(pw, headless=True)
        try:
            page = browser.new_page(
                viewport={'width': 1080, 'height': 1440}, offline=True, java_script_enabled=False
            )
            for name, content in documents.items():
                grid = name == 'grid.png'
                width = '360px' if grid else '1080px'
                page.set_content(f"""<!doctype html><meta charset="utf-8">
                <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
                <style>body{{margin:0;display:grid;grid-template-columns:repeat({3 if grid else 1},{width})}}
                svg{{width:{width};font-family:Arial,'PingFang SC','Microsoft YaHei','Noto Sans CJK SC',sans-serif}}
                </style>{content}""")
                page.screenshot(path=Path(tmp) / name)
        finally:
            browser.close()
        if target.exists():
            raise Stop('输出目录已存在，未覆盖。')
        Path(tmp).rename(target)
