"""Local-first THU dining card. Query adapted from leverimmy/THU-Annual-Eat, CC BY-NC-SA 4.0."""
import argparse
import getpass
import json
import os
import re
import sys
import warnings
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import metrics
from portal import Stop, online_records, read_export

HALLS = '桃李园 紫荆园 丁香园 清芬园 听涛园 澜园 玉树园 寓园 观畴园 荷园 南园 清青快餐'.split()
KINDS = dict(香锅='香锅', 拉面='拉面|清青牛拉', 西北面食='西北面食', 麻辣烫='麻辣烫',
             拌饭='拌饭', 米粉米线='米粉米线|^米线$', 饺子='手工饺子|水饺', 烧腊='烧腊',
             煎饼='煎饼', 冒菜='冒菜', 粥='粥档')
TODAY = datetime.now(timezone(timedelta(hours=8))).date()


def summarize(rows, end):
    items = []
    for r in rows:
        hall, _, window = (r.get('mername') or '').partition('_')
        if hall not in HALLS:
            continue
        when = datetime.fromisoformat(r['txdate'])
        cost = r['txamt']
        if when.year != end.year or when.date() > end or type(cost) is not int or cost <= 0:
            raise Stop('发现跨期、退款或金额异常，已停止，请在本地核实。')
        items.append((when, hall, window, cost))
    if not items:
        raise Stop('有年份未找到可确认的食堂记录，已停止。')
    if len(items) != len(set(items)):
        raise Stop('有疑似重复记录，请在本地核实。')
    items.sort()
    halls, foods = Counter(), Counter(dict.fromkeys(KINDS, 0))
    meals = []
    hot_days = set()
    for when, hall, window, cost in items:
        halls[hall] += cost
        if hall == '桃李园' and window == '麻辣香锅':
            hot_days.add(when.date())
        if (not meals or when.date() != meals[-1][0].date()
                or when - meals[-1][0] > timedelta(minutes=45)):
            meals.append((when, set()))
        meals[-1][1].add((hall, window))
    main = known = cold = paired = hot = morning = bread = 0
    for when, windows in meals:
        pot = ('桃李园', '麻辣香锅') in windows
        drink = ('桃李园', '冷饮组') in windows
        hot += pot
        cold += drink
        paired += pot and drink
        if 5 <= when.hour < 10:
            morning += 1
            bread += ('桃李园','烤烙组') in windows
        if 10 <= when.hour < 14 or 16 <= when.hour < 20:
            main += 1
            found = {k for _, w in windows for k, pattern in KINDS.items() if re.search(pattern, w)}
            foods.update(found)
            known += bool(found)
    return dict(detail=metrics.detail(items,meals,end,KINDS), year=end.year, first=items[0][0].month, until=end.isoformat(),
                days=len({r[0].date() for r in items}), tx=len(items), meals=len(meals),
                cents=sum(halls.values()), hall=min(halls, key=lambda h: (-halls[h], h)),
                main=main, known=known, foods=dict(foods), hot=hot, cold=cold, paired=paired,
                hot_days=len(hot_days), morning=morning, bread=bread)


def validate(data):
    keys = set('year first until days tx meals cents hall main known foods hot cold paired hot_days morning bread'.split())
    def require(test):
        if not test:
            raise Stop('摘要格式或合计校验失败，不会联网补取。')
    require(type(data) is list and 1 <= len(data) <= 4)
    for i, r in enumerate(data):
        require(type(r) is dict and set(r) in (keys, keys | {'detail'}) and r['hall'] in HALLS)
        require(type(r['foods']) is dict and set(r['foods']) == set(KINDS))
        for n in [r[k] for k in keys - {'until','hall','foods'}] + list(r['foods'].values()):
            require(type(n) is int and 0 <= n <= 99999999)
        if 'detail' in r:
            metrics.check(r, HALLS, require)
        end = date.fromisoformat(r['until'])
        require(r['until'] == end.isoformat() and 2000 <= r['year'] == end.year <= TODAY.year
                and end <= TODAY and 1 <= r['first'] <= end.month)
        require(not i or data[i-1]['year']+1 == r['year'])
        require(1 <= r['days'] <= min(366,r['meals']) and r['meals'] <= r['tx'] <= 5000 and r['cents'] >= r['tx'])
        require(r['paired'] <= min(r['cold'],r['hot']) <= max(r['cold'],r['hot']) <= r['meals'])
        require(r['hot_days'] <= min(r['hot'],r['days']) and r['bread'] <= r['morning'])
        require(max(r['foods'].values()) <= r['known'] <= min(r['main'],sum(r['foods'].values())))
        require(r['morning'] + r['main'] <= r['meals'])
    return data


def online(first, last, web_export=False):
    if not 2000 <= first <= last <= TODAY.year or last-first >= 4:
        raise Stop('仅支持已开始的连续 1 至 4 年。')
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise Stop('在线模式需要本机交互式终端，禁止通过管道或聊天传入凭据。')
    print('非官方工具，仅限本人授权使用。请输入学号后，在弹出的学校网页亲自登录。'
          '如校方不允许自动查询，请按 Ctrl+C。请确认登录的是本人账户。', file=sys.stderr)
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        uid = getpass.getpass('本人学号（隐藏输入，回车取消）: ').strip()
        if not re.fullmatch('[0-9]{8,12}', uid):
            raise Stop('已取消或学号格式无效。')
    return online_records(first, last, uid, TODAY, HALLS, summarize, web_export)


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '参数无效。请查看 --help，勿把凭据放进命令行。\n')


def main():
    p = SafeParser(allow_abbrev=False, description='清华食堂年鉴 · 仅本人本地使用')
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--local', type=Path, help='读取本工具的去标识汇总，完全离线')
    source.add_argument('--online', nargs=2, type=int, metavar=('FIRST','LAST'))
    source.add_argument('--xlsx', type=Path, nargs='+', help='离线读取官网按自然年导出的 Excel 文件')
    source.add_argument('--demo', action='store_true', help='使用虚构示例，无需登录')
    p.add_argument('--web-export', action='store_true', help='在线时改用官网 Excel 导出，可能缺少窗口名')
    p.add_argument('--posters', type=Path, help='将九张海报和预览输出到新目录')
    p.add_argument('--save-summary', type=Path, help='明确选择保存汇总，供离线重绘')
    extras = p.add_mutually_exclusive_group()
    extras.add_argument('--extras', type=int, choices=range(4), default=None,
                        help='自动挑选最多 0 至 3 张有证据的年度彩蛋（默认 0）')
    extras.add_argument('--extra-id', action='append', help='从 --insights 候选中选编号，可重复指定最多三项')
    p.add_argument('--analysis-data', action='store_true', help='明确允许 Agent 查看可组合的安全比例与分母，提出假设')
    p.add_argument('--hypotheses', type=Path, help='Agent 自拟的结构化比较假设 JSON，验证通过才有彩蛋')
    p.add_argument('--insights', action='store_true', help='明确允许在终端输出经隐私过滤的彩蛋候选及已选编号')

    from privacy import MODES, present
    p.add_argument('--money',choices=MODES,default='relative',help='relative 只显示消费占比，percent 仅比例，none 隐藏消费信息，full 明示金额')
    args = p.parse_args()
    if args.web_export and not args.online:
        raise Stop('--web-export 需要同时指定 --online。')
    if (args.extras or args.extra_id or args.hypotheses) and not (args.posters or args.insights or args.analysis_data):
        raise Stop('彩蛋需要 --posters 成图或 --insights 预览。')
    if args.local and args.save_summary:
        raise Stop('离线模式无需再保存汇总。')
    path=args.save_summary
    if path and (path.suffix.lower()!='.json' or path.exists() or not path.parent.is_dir()):
        raise Stop('请使用现有目录下未占用的 JSON 文件名。')
    if args.posters and path and args.posters.resolve()==path.resolve():
        raise Stop('汇总文件和图片目录不能使用同一路径。')
    if args.posters and args.posters.exists():
        raise Stop('请指定尚不存在的海报目录。')
    is_demo = args.demo
    if args.local:
        data=json.loads(args.local.read_text(encoding='utf-8-sig'))
        if isinstance(data,dict) and set(data)=={'模拟数据','完整汇总'} and data['模拟数据'] is True:
            data=data['完整汇总']
            is_demo=True
        elif isinstance(data,dict):
            is_demo=data.get('模拟数据') is True
    elif args.xlsx:
        if len(args.xlsx)>4:
            raise Stop('一次只支持连续 1 至 4 年。')
        data=sorted((summarize(*read_export(f,HALLS,TODAY)) for f in args.xlsx),key=lambda r:r['year'])
    elif args.demo:
        from demo import example
        data=example(summarize)
    else:
        data=online(*args.online, web_export=args.web_export)
    if isinstance(data, dict):
        if data.get('展示模式') != args.money or args.money=='full' or not (args.posters or args.insights or args.analysis_data):
            raise Stop('已过滤汇总只能使用原展示模式和 --posters 重绘或明确的 --insights / --analysis-data 分析。')
        view=data
    else:
        validate(data)
        view=present(data,args.money)
    if is_demo:
        view=dict(view, 模拟数据=True)
    available, selected, checks = [], [], []
    if args.insights or args.extras or args.extra_id or args.hypotheses or args.analysis_data:
        from bonuses import candidates, select
        projected=present(data,'relative') if args.money=='full' else view
        if args.hypotheses:
            from hypotheses import read_queries,evaluate
            available,checks=evaluate(projected,read_queries(args.hypotheses))
            limit=args.extras if args.extras is not None else 3
            selected=(select(available,ids=args.extra_id) if args.extra_id else available[:limit])
        else:
            available=candidates(projected)
            selected=select(available,args.extras or 0,args.extra_id)
    if path:
        saved = data if args.money=='full' else view
        if is_demo and args.money=='full':
            saved = {'模拟数据':True,'完整汇总':data}
        with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf8') as f:
            json.dump(saved,f,ensure_ascii=False)
    if args.posters:
        from posters import render
        render(view, args.posters, demo=is_demo, full_data=data if args.money=='full' else None, bonuses=selected)
        print('海报已生成。', file=sys.stderr)
    if args.insights or args.analysis_data:
        payload={'展示模式':args.money,'模拟数据':is_demo}
        if args.insights:
            payload.update(年度彩蛋候选=available,已选彩蛋=[c['id'] for c in selected],假设验证=checks)
        if args.analysis_data:
            from hypotheses import snapshot
            payload['可组合分析数据']=snapshot(projected)
        print(json.dumps(payload,ensure_ascii=False))
    elif not args.posters and not path:
        print(json.dumps(view,ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except ModuleNotFoundError:
        sys.exit('缺少依赖，请运行 python -m pip install -r requirements.txt。')
    except Stop as e:
        sys.exit(str(e))
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        sys.exit('已安全取消。')
    except Exception:
        sys.exit('已停止。请核对依赖、摘要或官网会话。为保护隐私，不打印原始异常，不自动重试。')

