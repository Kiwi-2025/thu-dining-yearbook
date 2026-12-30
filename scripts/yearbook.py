"""Local-first THU dining card. Query adapted from leverimmy/THU-Annual-Eat, CC BY-NC-SA 4.0."""
import argparse
import logging
import base64
import getpass
import json
import os
import re
import sys
import time
import warnings
from collections import Counter
import metrics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HALLS = '桃李园 紫荆园 丁香园 清芬园 听涛园 澜园 玉树园 寓园 观畴园 荷园 南园 清青快餐'.split()
KINDS = dict(香锅='香锅', 拉面='拉面|清青牛拉', 西北面食='西北面食', 麻辣烫='麻辣烫',
             拌饭='拌饭', 米粉米线='米粉米线|^米线$', 饺子='手工饺子|水饺', 烧腊='烧腊',
             煎饼='煎饼', 冒菜='冒菜', 粥='粥档')
URL = 'https://card.tsinghua.edu.cn/business/querySelfTradeList'
TODAY = datetime.now(timezone(timedelta(hours=8))).date()


class Stop(Exception):
    pass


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


def read_page(session, uid, token, end):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7
    params = dict(pageNumber=0, pageSize=5000, starttime=f'{end.year}-01-01',
                  endtime=end.isoformat(), idserial=uid, tradetype=-1)
    with session.post(URL, params=params, cookies={'servicehall': token},
                      timeout=(8, 30), allow_redirects=False) as response:
        if response.status_code != 200:
            raise Stop('站点未接受请求，已停止，不会重试。')
        payload = response.json().get('data')
    if not isinstance(payload, str) or len(payload) <= 16:
        raise Stop('未收到有效数据，请在官网检查会话状态。')
    dec = Cipher(algorithms.AES(payload[:16].encode()), modes.ECB()).decryptor()
    unpad = PKCS7(128).unpadder()
    buf = dec.update(base64.b64decode(payload[16:])) + dec.finalize()
    page = json.loads(unpad.update(buf) + unpad.finalize())['resultData']
    rows = page['rows']
    if int(page['total']) != len(rows) or int(page['totalpage']) != 1 or len(rows) > 5000:
        raise Stop('结果为空或单页不完整，已停止，不会翻页。')
    return summarize(rows, end)


def online(first, last):
    if not 2000 <= first <= last <= TODAY.year or last-first >= 4:
        raise Stop('仅支持已开始的连续 1 至 4 年。')
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise Stop('在线模式需要本机交互式终端，禁止通过管道或聊天传入凭据。')
    logging.disable(logging.CRITICAL)
    import requests
    import cryptography.hazmat.primitives.ciphers
    print(f'非官方工具，仅限本人授权的非商业使用。将串行读取 {last-first+1} 个年份，'
          '不保存凭据或逐笔流水。遵守校方规定，不能确认许可时请退出。')
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        uid = getpass.getpass('本人学号（隐藏输入，回车取消）: ').strip()
        if not re.fullmatch('[0-9]{8,12}', uid):
            raise Stop('已取消或学号格式无效。')
        token = getpass.getpass('仅输入 servicehall=<当前会话值>（隐藏输入）: ').strip()
    if not re.fullmatch(r'servicehall=[a-zA-Z0-9_+.~/%=-]{16,512}', token):
        raise Stop('请只填写指定会话字段，勿粘贴完整 Cookie。')
    result = []
    with requests.Session() as session:
        session.trust_env = False
        for y in range(first, last+1):
            if y > first:
                time.sleep(5)
            session.cookies.clear()
            result.append(read_page(session, uid, token.split('=',1)[1], min(TODAY,date(y,12,31))))
    return result


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '参数无效。请查看 --help，勿把凭据放进命令行。\n')


def main():
    p = SafeParser(allow_abbrev=False, description='清华食堂年鉴 · 仅本人本地使用')
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--local', type=Path, help='读取本工具的去标识汇总，完全离线')
    source.add_argument('--online', nargs=2, type=int, metavar=('FIRST','LAST'))
    p.add_argument('--save-summary', type=Path, help='明确选择保存汇总，供离线重绘')

    from privacy import MODES, present
    p.add_argument('--money',choices=MODES,default='relative',help='relative 只显示消费占比，percent 仅比例，none 隐藏消费信息，full 明示金额')
    args = p.parse_args()
    if args.local and args.save_summary:
        raise Stop('离线模式无需再保存汇总。')
    path=args.save_summary
    if path and (path.suffix.lower()!='.json' or path.exists() or not path.parent.is_dir()):
        raise Stop('请使用现有目录下未占用的 JSON 文件名。')
    if args.local:
        data=json.loads(args.local.read_text(encoding='utf-8-sig'))
    else:
        data=online(*args.online)
    validate(data)
    view=present(data,args.money)
    if path:
        with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf8') as f:
            json.dump(data if args.money=="full" else view,f,ensure_ascii=False)
    print(json.dumps(view,ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Stop as e:
        sys.exit(str(e))
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        sys.exit('已安全取消。')
    except Exception:
        sys.exit('已停止。请核对依赖、摘要或官网会话。为保护隐私，不打印原始异常，不自动重试。')

