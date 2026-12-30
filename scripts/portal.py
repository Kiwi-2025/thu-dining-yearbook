"""Read official Excel exports. Authentication stays inside a temporary browser."""

import json
import sys
import warnings
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit
from zipfile import ZipFile

HOME = 'https://card.tsinghua.edu.cn/'
TRADE = HOME + 'userselftrade'
HEADER = ('交易地点', '交易金额（元）', '交易时间', '交易事件')
PURCHASES = {'持卡人消费', '离线码在线消费', '脱机流水上传'}
LIMIT = 5000


class Stop(Exception):
    """Only messages safe to display to the terminal."""


def read_export(path, halls, today, expected=None):
    """Parse one calendar year, ignoring unrelated merchants and all balance fields."""
    from openpyxl import load_workbook
    from openpyxl.xml import DEFUSEDXML

    if not DEFUSEDXML:
        raise Stop('读取工作簿需要启用 defusedxml。')

    if Path(path).stat().st_size > 16 * 1024**2:
        raise Stop('导出文件过大，请核对查询范围。')
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 64 * 1024**2:
            raise Stop('导出文件解压后过大。')
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', 'Workbook contains no default style')
        # Playwright downloads have opaque filenames without an .xlsx suffix.
        book = load_workbook(BytesIO(Path(path).read_bytes()), read_only=True, keep_links=False)
    try:
        if len(book.worksheets) != 1:
            raise Stop('只接受官网单表交易记录。')
        sheet = book.worksheets[0]
        # Some official files declare A1:A1 although the XML contains thousands of rows.
        sheet.reset_dimensions()
        rows = sheet.iter_rows(max_col=4, max_row=LIMIT + 11, values_only=True)
        for _ in range(10):
            if next(rows, None) == HEADER:
                break
        else:
            raise Stop('找不到校园卡交易表头，请使用官网的 EXCEL 导出。')
        result = []
        year = expected
        for i, (place, value, stamp, event) in enumerate(rows, 1):
            if i >= LIMIT:
                raise Stop('记录达到单年上限，无法确认完整性，已停止。')
            if place is None and stamp is None and value is None and event is None:
                continue
            try:
                at = stamp if isinstance(stamp, datetime) else datetime.fromisoformat(str(stamp))
            except ValueError:
                raise Stop('交易时间无法识别，请核对导出文件。') from None
            year = year or at.year
            if at.year != year or at.date() > today or at.tzinfo or not isinstance(place, str):
                raise Stop('导出记录跨期或格式异常，已停止。')
            if place.partition('_')[0] not in halls:
                continue
            if event not in PURCHASES:
                raise Stop('食堂记录含退款或未知交易类型，请先在本地核实。')
            try:
                cents = Decimal(str(value)) * 100
                if not (0 < cents <= 99999999 and cents == cents.to_integral_value()):
                    raise InvalidOperation
            except (InvalidOperation, OverflowError):
                raise Stop('交易金额不能精确转换为分。') from None
            result.append(dict(mername=place, txdate=at.isoformat(), txamt=int(cents)))
        if not result:
            raise Stop('该年度未找到食堂记录，请检查官网导出范围。')
        return result, min(today, date(year, 12, 31))
    finally:
        book.close()


def launch(pw, headless):
    from playwright.sync_api import Error

    # Use Playwright's Chromium if installed, otherwise try local Chrome.
    try:
        if Path(pw.chromium.executable_path).is_file():
            return pw.chromium.launch(headless=headless, executable_path=pw.chromium.executable_path)
        return pw.chromium.launch(headless=headless, channel='chrome')
    except Error:
        raise Stop('无法启动浏览器。请运行 python -m playwright install chromium。') from None


def is_card(url):
    return urlsplit(url).scheme == 'https' and urlsplit(url).netloc == 'card.tsinghua.edu.cn'


def authenticate(context, uid, timeout=300):
    """Wait only for visible login state. No cookies, network interception or saved profile."""
    from playwright.sync_api import Error

    page = context.new_page()
    page.goto(HOME, wait_until='domcontentloaded')
    clicked = set()
    filled = False
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if not context.pages:
            raise Stop('登录窗口已关闭。')
        current = context.pages[-1]
        url = urlsplit(current.url)
        try:
            if is_card(current.url):
                if current.get_by_text('退出', exact=True).filter(visible=True).first.is_visible():
                    return current
                for label in ('统一身份认证登录', '统一身份认证', '统一身份认证平台登录', '登录'):
                    button = current.get_by_text(label, exact=True).filter(visible=True).first
                    if (url.path, label) not in clicked and button.is_visible():
                        clicked.add((url.path, label))
                        button.click(timeout=3000)
                        break
            elif (
                not filled
                and url.scheme == 'https'
                and url.netloc in {'id.tsinghua.edu.cn', 'auth.tsinghua.edu.cn'}
            ):
                field = current.locator(
                    'input#i_user:visible, input[name="username"]:visible, '
                    'input[autocomplete="username"]:visible, input[placeholder*="学号"]:visible'
                ).first
                if (
                    field.is_visible()
                    and field.is_editable()
                    and field.get_attribute('type') in (None, 'text', 'email', 'tel', 'number')
                    and not field.input_value()
                ):
                    field.fill(uid, timeout=2000)
                    filled = True
        except Error:
            # A redirect can dispose the previous document during a DOM check.
            if current in context.pages and current.url == url.geturl():
                raise
        # Keep Playwright's event loop running while SSO redirects or closes a popup.
        if not current.is_closed():
            try:
                current.wait_for_timeout(350)
            except Error:
                if not current.is_closed():
                    raise
    raise Stop('登录超时，未导出交易。')


def export_year(page, year, end, halls):
    if not is_card(page.url) or urlsplit(page.url).path != '/userselftrade':
        raise Stop('不在校园卡官网交易查询页，已停止。')
    fields = page.locator('input[type="date"]:visible')
    if fields.count() != 2:
        raise Stop('官网日期选择器发生变化，已停止。')
    start, until = f'{year}-01-01', end.isoformat()
    for index, value in enumerate((start, until)):
        fields.nth(index).fill(value)
        fields.nth(index).blur()
    if [fields.nth(i).input_value() for i in range(2)] != [start, until] or not is_card(page.url):
        raise Stop('官网没有接受日期范围，已停止。')
    with page.expect_download(timeout=60000) as pending:
        page.get_by_text('EXCEL导出', exact=True).click()
    download = pending.value
    try:
        if not download.suggested_filename.lower().endswith('.xlsx'):
            raise Stop('未收到官网 Excel 工作簿。')
        return read_export(download.path(), halls, end, expected=year)
    finally:
        download.delete()


def read_page(session, uid, end):
    import base64

    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7

    params = dict(
        pageNumber=0,
        pageSize=5000,
        starttime=f'{end.year}-01-01',
        endtime=end.isoformat(),
        idserial=uid,
        tradetype=-1,
    )
    # The browser context sends its own session. Never copy cookies into Python.
    response = session.post(
        'https://card.tsinghua.edu.cn/business/querySelfTradeList',
        params=params,
        timeout=30000,
        max_redirects=0,
        max_retries=0,
    )
    try:
        if response.status != 200:
            raise Stop('站点未接受请求，已停止，不会重试。')
        payload = response.json().get('data')
    finally:
        response.dispose()
    if not isinstance(payload, str) or len(payload) <= 16:
        raise Stop('未收到有效数据，请在官网检查会话状态。')
    dec = Cipher(algorithms.AES(payload[:16].encode()), modes.ECB()).decryptor()
    unpad = PKCS7(128).unpadder()
    buf = dec.update(base64.b64decode(payload[16:])) + dec.finalize()
    page = json.loads(unpad.update(buf) + unpad.finalize())['resultData']
    rows = page['rows']
    if not rows or int(page['total']) != len(rows) or int(page['totalpage']) != 1 or len(rows) > LIMIT:
        raise Stop('结果为空或单页不完整，已停止，不会翻页。')
    return rows, end


def online_records(first, last, uid, today, halls, summarize, web_export):
    from playwright.sync_api import Error, sync_playwright

    try:
        with sync_playwright() as pw:
            browser = launch(pw, headless=False)
            try:
                context = browser.new_context(accept_downloads=True, locale='zh-CN')
                page = authenticate(context, uid)
                if web_export:
                    if urlsplit(page.url).path != '/userselftrade':
                        page.goto(TRADE, wait_until='domcontentloaded')
                    page.get_by_text('EXCEL导出', exact=True).wait_for(timeout=20000)
                    page.get_by_text('所有', exact=True).filter(visible=True).first.wait_for(timeout=5000)
                data = []
                for year in range(first, last + 1):
                    if data:
                        page.wait_for_timeout(5000)
                    print(f'正在查询 {year} 年…', file=sys.stderr)
                    end = min(today, date(year, 12, 31))
                    if page.is_closed() or not is_card(page.url):
                        raise Stop('已离开校园卡官网，停止查询。')
                    if web_export:
                        rows, end = export_year(page, year, end, halls)
                    else:
                        rows, end = read_page(context.request, uid, end)
                    data.append(summarize(rows, end))
                    del rows
                return data
            finally:
                browser.close()
    except Error:
        raise Stop('浏览器已关闭、页面变化或导出超时。不会自动重试，可改用 --xlsx。') from None
