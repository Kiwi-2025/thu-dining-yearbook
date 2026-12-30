"""Offline regression tests. No real browser profile, campus requests or personal fixtures."""

import base64
import json
import struct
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
