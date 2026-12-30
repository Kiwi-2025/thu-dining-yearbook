"""Offline regression tests. No real browser profile, campus requests or personal fixtures."""

import base64
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from openpyxl import Workbook
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import demo
import bonuses
import hypotheses
import portal
import posters
import privacy
import yearbook

END = date(2025, 12, 31)


def workbook(place='桃李园', value='8.05', stamp='2025-10-01 12:10:00', event='持卡人消费'):
    wb = Workbook()
    ws = wb.active
    ws.append(['用户交易记录'])
    ws.append(['生成时间'])
    ws.append([*portal.HEADER, '余额（元）'])
    ws.append([place, value, stamp, event, 'ignored'])
    ws.append(['其他商户', '0.01', stamp, '无关记录', 'ignored'])
    data = BytesIO()
    wb.save(data)
    # Reproduce the incorrect dimension in official exports.
    result = BytesIO()
    with ZipFile(data) as src, ZipFile(result, 'w') as dst:
        for name in src.namelist():
            dst.writestr(name, src.read(name).replace(b'A1:E5', b'A1:A1'))
    return result.getvalue()


class ImportTest(unittest.TestCase):
    def parse(self, **args):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'download-without-extension'
            path.write_bytes(workbook(**args))
            return portal.read_export(path, yearbook.HALLS, END, 2025)

    def test_parse(self):
        for event in portal.PURCHASES:
            rows, end = self.parse(event=event)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['txamt'], 805)
            self.assertEqual(end, END)

    def test_bad_record(self):
        for args in [
            dict(event='退款'),
            dict(value='0.011'),
            dict(value='-4'),
            dict(stamp='2024-12-01 00:00:00'),
        ]:
            with self.subTest(args=args), self.assertRaises(portal.Stop):
                self.parse(**args)

    def test_request_error(self):
        session = Mock()
        session.post.return_value.status = 429
        with self.assertRaises(portal.Stop):
            portal.read_page(session, '0' * 10, END)
        session.post.assert_called_once()
        opts = session.post.call_args.kwargs
        self.assertEqual((opts['max_redirects'], opts['max_retries']), (0, 0))
        self.assertNotIn('cookies', opts)
        session.post.return_value.dispose.assert_called_once()

    def test_response_format_and_truncation(self):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from cryptography.hazmat.primitives.padding import PKCS7

        session = Mock()
        response = session.post.return_value
        response.status = 200
        rows, _ = self.parse()
        for pages in (1, 2):
            key = b'x' * 16
            padded = PKCS7(128).padder()
            body = json.dumps(dict(resultData=dict(rows=rows, total=1, totalpage=pages))).encode()
            clear = padded.update(body) + padded.finalize()
            enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
            response.json.return_value = {
                'data': key.decode() + base64.b64encode(enc.update(clear) + enc.finalize()).decode()
            }
            if pages == 1:
                self.assertEqual(portal.read_page(session, '0' * 10, END), (rows, END))
            else:
                with self.assertRaises(portal.Stop):
                    portal.read_page(session, '0' * 10, END)

    def test_no_stdin_or_long_range(self):
        with patch.object(sys.stdin, 'isatty', return_value=False):
            for years in ((2025, 2025), (2019, 2025)):
                with self.assertRaises(portal.Stop):
                    yearbook.online(*years)


class ProjectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = yearbook.validate(demo.example(yearbook.summarize))

    def test_privacy(self):
        for mode in ('relative', 'percent', 'none'):
            view = privacy.present(self.data, mode)
            row = view['各年'][-1]
            pages = posters.annual(row, mode)
            self.assertEqual(len(pages), 9)
            text = ''.join(pages) + json.dumps(view, ensure_ascii=False)
            for marker in ('cents', '每餐元', '元', '均价', 'txamt', 'med2', 'mername', '¥'):
                self.assertNotIn(marker, text)
            if mode == 'none':
                for marker in ('支出', '消费占比', '结账单'):
                    self.assertNotIn(marker, text)
            if mode == 'percent':
                self.assertTrue({'days', 'meals', 'tx', '半小时峰值', '餐段次数'}.isdisjoint(row))
                self.assertNotIn('刷卡笔数<', text)
            if mode != 'none':
                for r in view['各年']:
                    self.assertAlmostEqual(sum(r['同期餐段消费占比']), 100, delta=0.25)
                    self.assertNotEqual(r['同期餐段消费占比'], r['同期餐段占比'])

    def test_missing_windows_and_duplicate_rows(self):
        entry = dict(mername='紫荆园', txdate='2025-11-21 18:20:00', txamt=435)
        row = yearbook.summarize([entry], END)
        for mode in ('relative', 'percent', 'none'):
            pages = posters.annual(privacy.present([row], mode)['各年'][0], mode)
            self.assertNotIn('窗口偏好', pages[2])
            self.assertIn('午晚餐对照', pages[3])
        with self.assertRaises(portal.Stop):
            yearbook.summarize([entry, entry], END)


    def test_bonus_selection_and_privacy(self):
        relative = bonuses.candidates(privacy.present(self.data, 'relative'))
        ids = [c['id'] for c in relative]
        self.assertIn('pair-directions', ids)
        self.assertIn('autumn-shift', ids)
        self.assertIn('hall-share-gap', ids)
        selected = bonuses.select(relative, 3)
        self.assertEqual(len(selected), 3)
        self.assertEqual(len({c['topic'] for c in selected}), 3)
        pair = next(c for c in relative if c['id'] == 'pair-directions')
        self.assertEqual([x['percent'] for x in pair['values']], [55.7, 100.0])
        self.assertEqual(bonuses.select(relative, ids=['autumn-shift'])[0]['id'], 'autumn-shift')
        for bad in (['not-a-candidate'], ['autumn-shift','autumn-shift'], ids[:1]*4):
            with self.assertRaises(portal.Stop):
                bonuses.select(relative, ids=bad)
        for mode in ('relative','percent','none'):
            cards = bonuses.candidates(privacy.present(self.data, mode))
            combined = json.dumps(cards, ensure_ascii=False) + ''.join(
                posters.bonus_card(c,i,True) for i,c in enumerate(cards,1))
            for marker in ('cents','每餐元','元','均价','txamt','mername','¥','<script'):
                self.assertNotIn(marker, combined)
            if mode == 'none':
                self.assertNotIn('支出', combined)
                self.assertNotIn('hall-share-gap', combined)
        small = privacy.present([yearbook.summarize(
            [dict(mername='紫荆园',txdate='2025-11-21 18:20:00',txamt=435)],END)],'percent')
        self.assertEqual(bonuses.candidates(small), [])
        self.assertEqual(bonuses.select([],3), [])

    def test_bonus_cli_preview_saved_demo(self):
        cli = [sys.executable, str(Path(yearbook.__file__))]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'summary.json'
            run=subprocess.run(cli+['--demo','--save-summary',str(path),'--insights','--extras','3'],
                               check=True,capture_output=True,text=True)
            preview=json.loads(run.stdout)
            self.assertTrue(preview['模拟数据'])
            self.assertEqual(len(preview['已选彩蛋']),3)
            chosen=preview['已选彩蛋'][0]
            replay=subprocess.run(cli+['--local',str(path),'--insights','--extra-id',chosen],
                                  check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(replay.stdout)['已选彩蛋'],[chosen])
            self.assertTrue(json.loads(replay.stdout)['模拟数据'])
            self.assertEqual(preview['年度彩蛋候选'],json.loads(replay.stdout)['年度彩蛋候选'])
            wrong=subprocess.run(cli+['--local',str(path),'--money','none','--insights'],
                                 capture_output=True,text=True)
            self.assertNotEqual(wrong.returncode,0)
            self.assertEqual(wrong.stdout,'')
            full=Path(tmp)/'full.json'
            subprocess.run(cli+['--demo','--money','full','--save-summary',str(full)],check=True)
            replay=subprocess.run(cli+['--local',str(full),'--money','relative','--insights'],
                                  check=True,capture_output=True,text=True)
            self.assertTrue(json.loads(replay.stdout)['模拟数据'])


    def test_agent_authored_hypotheses(self):
        def side(year, metric, keys=None):
            return dict(year=year,metric=metric,**({'keys':keys} if keys else {}))
        def query(a,b,direction='gt',gap=5):
            return dict(left=a,right=b,relation=direction,min_gap_pp=gap)
        probes=[
            query(side(2025,'early_lunch'),side(2024,'early_lunch'),gap=20),
            query(side(2025,'weekday',['周三','周四']),side(2024,'weekday',['周三','周四'])),
            query(side(2025,'day_pattern',['至少三餐']),side(2024,'day_pattern',['至少三餐']),'lt',10),
            query(side(2025,'early_dinner'),side(2024,'early_dinner'),gap=10),
            query(side(2025,'meal_period',['午餐','晚餐']),side(2025,'meal_period',['午餐'])),
            query(side(2025,'food',['拉面','饺子']),side(2024,'food',['拉面'])),
            query(side(2025,'unknown'),side(2024,'early_lunch')),
            dict(query(side(2025,'early_lunch'),side(2024,'early_lunch')),title='伪造金额'),
        ]
        view=privacy.present(self.data,'percent')
        cards,results=hypotheses.evaluate(view,probes)
        self.assertEqual([r['status'] for r in results],['accepted']*3+['rejected']*5)
        self.assertEqual([v['percent'] for v in results[0]['values']],[72.8,45.1])
        self.assertEqual([v['percent'] for v in results[1]['values']],[30.1,24.3])
        self.assertEqual([v['percent'] for v in results[2]['values']],[18.1,38.6])
        self.assertEqual(len(cards),3)
        snap=hypotheses.snapshot(view)
        self.assertEqual(snap[1]['metrics']['early_lunch']['percent'],72.8)
        self.assertEqual(snap[1]['metrics']['weekday']['percent_by_key']['周三'],14.1)
        self.assertNotIn('hall_spend',hypotheses.snapshot(privacy.present(self.data,'none'))[1]['metrics'])
        self.assertNotIn('cents',json.dumps(snap))
        self.assertNotIn('伪造金额',json.dumps(results,ensure_ascii=False))
        for c in cards:
            text=posters.bonus_card(c,1,True)
            self.assertIn('分母：',text)
            self.assertNotIn('元',text)
        blocked=[query(side(2025,'hall_spend',['紫荆园']),side(2025,'hall_visits',['紫荆园']),gap=3)]
        self.assertEqual(hypotheses.evaluate(privacy.present(self.data,'none'),blocked)[0],[])
        # Same year labels are allowed only with comparable date coverage.
        view['各年'][0]['until']='2024-11-30'
        self.assertEqual(hypotheses.evaluate(view,probes[:1])[0],[])

    def test_monthly_heuristic_series(self):
        view=privacy.present(self.data,'percent')
        self.assertEqual(view['图集清单']['收尾'],['AI最想和你说的话（文字）'])
        self.assertNotIn('祝福卡',view['图集清单']['历年'])
        query={'series':[dict(year=2025,month=m,metric='breakfast_days') for m in (5,6,7)],
               'relation':'decreasing','min_gap_pp':10}
        hall={'series':[dict(year=2025,month=m,metric='hall_visits',keys=['紫荆园']) for m in (5,6,7)],
              'relation':'increasing','min_gap_pp':10}
        def early(year,month):
            return dict(year=year,month=month,metric='meal_time',period='晚餐',
                        keys=['16:00','16:30','17:00','17:30'])
        dinner={'left':early(2025,4),'right':early(2024,4),'relation':'gt','min_gap_pp':15}
        false={'series':[early(2025,m) for m in (5,6,7)],'relation':'increasing','min_gap_pp':5}
        skipped={'series':[dict(year=2025,month=m,metric='breakfast_days') for m in (3,5,7)],
                 'relation':'decreasing','min_gap_pp':3}
        cards,checks=hypotheses.evaluate(view,[query,hall,dinner,false,skipped])
        self.assertEqual([r['status'] for r in checks],['accepted']*3+['rejected']*2)
        self.assertEqual([v['percent'] for v in checks[0]['values']],[37.9,29.6,23.1])
        self.assertEqual([v['percent'] for v in checks[1]['values']],[28.6,38.9,44.4])
        self.assertEqual([v['percent'] for v in checks[2]['values']],[65.2,42.3])
        self.assertEqual(len(cards),3)
        self.assertIn('逐月',next(c for c in cards if c['id']=='hypothesis-01')['subtitle'])
        snap=hypotheses.snapshot(view)
        self.assertTrue(snap[1]['monthly'])
        self.assertNotIn('breakfast_days',snap[1]['monthly'][0]['metrics'].get('meal_time',{}))
        raw=json.dumps(snap,ensure_ascii=False)
        for marker in ('cents','txamt','mername','dayhist','breakfast_days_count','每餐元'):
            self.assertNotIn(marker,raw)
        # Legacy summary remains valid, but cannot fabricate missing months.
        from copy import deepcopy
        old=deepcopy(self.data)
        for r in old:r['detail'].pop('habits')
        yearbook.validate(old)
        self.assertEqual(hypotheses.evaluate(privacy.present(old,'relative'),[query])[0],[])
        broken=deepcopy(self.data)
        broken[0]['detail']['habits'][0]['half'][0]+=1
        with self.assertRaises(portal.Stop):yearbook.validate(broken)

class BrowserTest(unittest.TestCase):
    def test_auth_and_export_using_intercepted_pages(self):
        # The browser never reaches a server. Simulate a user completing SSO after autofill.
        sso = 'https://id.tsinghua.edu.cn/login'
        payload = base64.b64encode(workbook()).decode()
        allowed = {
            portal.HOME: '<a href="' + sso + '">登录</a>',
            sso: '<input name="username" oninput="if(this.value.length==10) setTimeout(()=>location.href=\''
            + portal.TRADE
            + '\', 50)">',
            portal.TRADE: '<span>退出</span><input type="date"><input type="date"><a download="demo.xlsx" href="data:application/octet-stream;base64,'
            + payload
            + '">EXCEL导出</a>',
        }
        requested = []

        def route(req):
            url = req.request.url
            if url in allowed:
                req.fulfill(body='<meta charset="utf-8">' + allowed[url], content_type='text/html')
            else:
                req.abort()

        with sync_playwright() as pw:
            browser = portal.launch(pw, True)
            try:
                ctx = browser.new_context(accept_downloads=True, service_workers='block')
                ctx.route('**/*', route)
                page = portal.authenticate(ctx, '0' * 10, timeout=8)
                page.on('download', lambda _: requested.append(1))
                rows, _ = portal.export_year(page, 2025, END, yearbook.HALLS)
                self.assertEqual(len(rows), 1)
                self.assertEqual(len(requested), 1)
                self.assertEqual(page.locator('input').first.input_value(), '2025-01-01')
                self.assertEqual(page.locator('input').last.input_value(), '2025-12-31')
                self.assertFalse(portal.is_card('https://card.tsinghua.edu.cn.example.com/'))
            finally:
                browser.close()

    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'album'
            data = demo.example(yearbook.summarize)
            posters.render(privacy.present(data), path, demo=True)
            self.assertEqual(len(list(path.glob('*.png'))), 12)
            for item in path.iterdir():
                self.assertEqual(struct.unpack('>II', item.read_bytes()[16:24]), (1080, 1440))

    def test_render_bonus_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'album'
            view=privacy.present(demo.example(yearbook.summarize),'percent')
            cards=bonuses.select(bonuses.candidates(view),3)
            posters.render(view,path,demo=True,bonuses=cards)
            self.assertEqual(len(list(path.glob('*.png'))),12+len(cards))
            for i in range(1,len(cards)+1):
                image=(path/f'extra-{i:02d}.png').read_bytes()
                self.assertEqual(struct.unpack('>II',image[16:24]),(1080,1440))
