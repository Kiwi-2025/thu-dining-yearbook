# 清华食堂年鉴

哪家食堂去得最勤？午饭常在十二点前还是十二点后？用本人的清华校园卡记录，在电脑上生成 **九张年度海报、一张九宫格和跨年对比图**。默认隐藏金额。支持浏览器认证、官网 Excel 和本地汇总，无需图片 API 或模型密钥。
推荐使用GPT或者其他可以生图的模型。

<p align="center">
  <a href="assets/demo/grid.png"><img width="720" src="assets/demo/grid.png" alt="虚构数据生成的九张食堂年鉴海报，依次是封面、食堂榜、窗口偏好、同餐组合、月份、日历、开饭时刻、星期分布和年度小票"></a>
</p>

<p align="center">用 <code>--demo</code> 生成的虚构示例，点图查看大图</p>

## 先试一遍

在仓库根目录使用 Python 3.10 或更高版本。以下命令适用于 macOS 和 Linux。Windows 可用 `.venv\Scripts\activate` 激活环境。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python scripts/yearbook.py --demo --posters ../demo-album
```

打开 `../demo-album/grid.png` 查看排版。所有图片为 **1080 × 1440 PNG**。海报用本地浏览器排版，页面禁用网络和脚本。程序也可以使用已安装的 Chrome。Linux 如果显示方框，请安装简体中文字体，如 Noto Sans CJK SC。

## 年度彩蛋：发现意料之外的规律

基础九图不变。添加 `--extras 3` 后，脚本从经过隐私过滤的统计中选择最多三条不同主题、有足够样本且达到差异门槛的观察，额外输出 `extra-01.png` 等。可能只有一两张，也可能没有，不为了凑满而生成图。彩蛋不进入原九宫格。

```sh
python scripts/yearbook.py --demo --extras 3 --posters ../demo-with-extras
```

候选包括同餐搭配的两个条件方向、食堂支出与刷卡份额差异、不同月份的支出和餐次高峰、可比秋季的餐段/口味变化，以及完整年度的品类变化。以实际证据为准，不推断物价、健康或私人行踪。彩蛋统一展示百分比；none 不生成支出类彩蛋。

**让 Agent 自己提出并验证假设（推荐）**：不是让 Agent 只从固定规律里挑选。它可以从年度、月度安全比例出发，组合年份、月份、类别、互斥分组、条件半小时时段与比较方向；也可以自拟多点趋势、稳定性和中间峰谷。示例不是固定问题清单，Agent 先启发式浏览数据再决定哪些生活习惯最有意思。程序重新计算比例，检查样本、隐私、时间窗和差异门槛；不接受 Agent 填入的结果数字，验证失败不出图。

一次取数后明确允许 Agent 查看安全比例时，使用：

```sh
python scripts/yearbook.py --demo --money percent --analysis-data --save-summary ../hypothesis-demo-summary.json
```

示例：Agent 发现虚构年鉴中午餐饭点似乎提前，提出可证伪的假设“2025 年 12 点前开午餐的占比比 2024 年高至少 20 个百分点”。将下面保存为 `hypotheses.json`：

```json
[
  {
    "left": {"year": 2025, "metric": "early_lunch"},
    "right": {"year": 2024, "metric": "early_lunch"},
    "relation": "gt",
    "min_gap_pp": 20
  },
  {
    "left": {"year": 2025, "metric": "early_dinner"},
    "right": {"year": 2024, "metric": "early_dinner"},
    "relation": "gt",
    "min_gap_pp": 10
  }
]
```

```sh
python scripts/yearbook.py --local ../hypothesis-demo-summary.json --money percent --hypotheses hypotheses.json --insights --posters ../hypothesis-album
```

真实运行测试：第一条 72.8% 对 45.1%，差 27.7 个百分点，通过；第二条 61.4% 对 57.0%，只差 4.4 个百分点，拒绝，不生成图。以上为虚构示例。真实 Agent 可检查数据并自行构造新的分组（例如两天或多个食堂的合计份额），不局限于这两个假设。原九图和对照图始终保留。更多指标、分母、样本门槛和隐私规则见[结构化假设协议](references/hypotheses.md)。

### 看见日常生活里的变化

年内和跨年都能自主探索。比如比较同一个人在不同月份的某个饭点、某家食堂的份额或用餐日结构；Agent 也可以完全换一个观察方向。使用 `--analysis-data` 会提供满足样本门槛的月度聚合比例，不能读取逐日轨迹。趋势声明要有连续的有效时间点，不能只拿首尾两点就声称“越来越”。

例如，一个 Agent 从虚构数据自拟“有早餐记录的食堂消费日占比在 5–7 月连续降低”：

```json
[
  {
    "series": [
      {"year": 2025, "month": 5, "metric": "breakfast_days"},
      {"year": 2025, "month": 6, "metric": "breakfast_days"},
      {"year": 2025, "month": 7, "metric": "breakfast_days"}
    ],
    "relation": "decreasing",
    "min_gap_pp": 10
  }
]
```

实际测试为 37.9% → 29.6% → 23.1%，通过。另一项“5–7 月18点前开始的晚餐占比连续上升”，实际为 56.0% → 61.1% → 55.5%，拒绝。Agent 不需使用这些示例，可以自己选任何可组合指标、比较范围与阈值。详见[月度和趋势假设](references/hypotheses.md)；旧摘要可照常绘图但不能补推此前未存的月度交叉统计。

### AI 最想和你说的话

完整年鉴收尾不再默认生成祝福图片。Agent 从本人授权、已验证的生活习惯出发，写一小段专属年末寄语，直接以文字交付。可以是一段真实变化、一项小习惯或者简单祝福，没有证据不编造“为什么”，不推断健康、朋友或作息。不允许向模型提供统计时，保持本地模式，只写不带私人数据的祝福（或省略）。

虚构数据的寄语示例（不是对真实用户的判断）：五月到七月，有食堂早餐记录的用餐日越来越少见，紫荆园的刷卡份额却慢慢多了。也许最值得保存的，恰恰是这些平常到不会特意记录的变化。希望新的一年，不论常去的食堂会不会变，你都能留一点时间给自己，坐下来吃一顿喜欢的热饭。

**只选内置候选**：经本人同意查看筛选后的候选后，可在一次取数时加 `--insights`，并在许可保留汇总时加 `--save-summary`。以下用虚构数据示范：

```sh
python scripts/yearbook.py --demo --insights --save-summary ../demo-summary.json
python scripts/yearbook.py --local ../demo-summary.json --extra-id pair-directions --extra-id autumn-shift --posters ../chosen-album
```

`--extra-id` 只接受本次候选中的编号，最多三个，不允许 Agent 自行填入未经验证的数字或文字。也可使用 `--extras 3 --insights --posters 新目录` 在一次取数时自动选图并输出候选及已选编号；不希望向模型展示任何统计时不要用 `--insights`，直接本地自动选图即可。不要为补做彩蛋重复登录取数。已过滤摘要只能按原隐私模式重绘；保存的 Demo 摘要在重绘时仍显示模拟标识。GPT 插画版可以在获准的汇总范围内自行提出其它有据可查的彩蛋，并实际用原生生图工具完成。

## 用自己的数据

每次只选一种来源。输出目录必须是新目录。请将个人文件放在仓库外的私有、非同步位置。

### 在浏览器登录

```sh
python scripts/yearbook.py --online 2023 2026 --posters ../my-album
```

1. 在本机交互终端输入本人学号，输入内容不回显。单年把两个年份写成相同的值。
2. 在弹出的[清华校园卡官网](https://card.tsinghua.edu.cn/)窗口完成学校认证。请核对本人账号。页面支持时会预填学号，密码、扫码和验证操作由你完成。若停在登录选择页，点击统一身份认证。五分钟内未登录会退出。
3. 返回校园卡网站后，程序使用这次浏览器会话查询本人交易，按年度汇总并关闭临时浏览器，再在本机出图。无需复制 Cookie，也不会读取日常浏览器的个人资料目录。

默认沿用原项目的本人交易查询接口，可保留食堂窗口名。若希望通过网页上的 **EXCEL导出** 获取数据，在执行前选用 `--web-export`。这个模式只处理官网临时下载的工作簿，读取后删除临时下载。它可能只有食堂名。

**非官方、非商业个人工具。** 仅在学校允许的情况下使用在线功能。一次最多查询连续四个自然年，每年一次，间隔至少五秒。会话失效、拒绝访问、记录异常或结果不完整时停止，不自动翻页或切换来源重试。无法确认权限时使用本地文件。

### 已有官网 Excel

```sh
python scripts/yearbook.py --xlsx ../2024.xlsx ../2025.xlsx --posters ../offline-album
```

每年一份，先在官网选好全年日期和所有交易类型。程序按交易时间确定年份，不会修改已有工作簿。Excel 本身无法证明导出覆盖全年，请自行确认所选起止日期。仅有食堂名时，窗口榜换成到访天数或笔数占比，同餐组合换成午晚餐饭点对照。

### 保存汇总，离线重绘

需要重绘时，在首次运行时加 `--save-summary`。以下两条使用同一份本地数据。

```sh
python scripts/yearbook.py --xlsx ../2025.xlsx --money relative --save-summary ../summary.json
python scripts/yearbook.py --local ../summary.json --money relative --posters ../redrawn-album
```

不指定 `--posters` 或 `--save-summary` 时只在终端输出汇总。汇总文件不会覆盖同名文件。已过滤的汇总只能按原模式重绘，完整数组可重新过滤。汇总仍含个人习惯，请勿提交到 Git、上传到公开知识库或放入分享包。

## 选择展示内容

| `--money` | 输出内容 |
| --- | --- |
| `relative`（默认） | 显示消费占比、天数和餐次，隐藏钱数 |
| `percent` | 只显示比例及必要的类别和时间标签，隐藏天数、笔数和餐次 |
| `none` | 只讲用餐习惯和刷卡频率，隐藏支出和支出排名 |
| `full` | 明确选择后展示金额与均价，保存的完整汇总含金额 |

## 怎样读图

`01.png` 至 `09.png` 使用最后一年的记录，`grid.png` 为九宫格。跨年时另有 `years.png`，比较早餐占比和午晚餐分别在 12 点、18 点前开始的比例。满足样本和日期条件时还会生成 `autumn.png`，比较每年 9 月 1 日到 12 月 30 日的饭点构成。

<p align="center">
  <img width="31%" src="assets/demo/06.png" alt="按月汇总的打卡日历，格子不对应具体日期">
  <img width="31%" src="assets/demo/07.png" alt="各小时开餐比例与半小时高峰">
  <img width="31%" src="assets/demo/years.png" alt="各年早餐占比与午晚餐开饭时间对照">
</p>

- 同一天从首笔起 45 分钟内合并为一餐。午餐为 10–14 时，晚餐为 16–20 时，含起点、不含终点。
- 只统计支持的食堂。食品类别从窗口名称推测，同餐可以有多个类别。未知窗口、校外餐饮或未刷卡的饭不在相应统计里。
- 首个记录月份不代表入学月份。月历的亮格数表示当月有记录的天数，不还原逐日轨迹。跨年优先核对各年的覆盖范围。

## 在 Codex 或 GPT 中使用

本仓库本身就是一个 [Codex Skill](SKILL.md)。将仓库目录以 `thu-dining-yearbook` 为名放到 `~/.codex/skills/` 下并完成安装，重启 Codex 后可以这样调用。

> 用 $thu-dining-yearbook 给我做一套食堂年鉴。比较最近两年，保留天数和餐次，只展示消费占比。

本地版使用[九图排版规范](references/local-album.md)。希望制作 AI 插画、祝福卡和长图时，可选择原有的 [GPT 插画流程](references/album.md)。自定义 GPT 的指令和知识文件分别为 [GPT指令.txt](GPT指令.txt) 和 [GPT知识.md](GPT知识.md)。仅向模型提供经本人同意、当前页面必需的去标识汇总。不要发送凭据、原始流水或登录截图。

## 开发与验证

```sh
python -m unittest discover -s tests -v
```

测试使用模拟登录页、虚构交易和内存工作簿，检查登录跳转、导出、单页完整性、隐私过滤、开放式比较、连续月度趋势、拒绝无效假设和成图尺寸。真实校方页面变化仍可能影响登录和导出。

## 署名与许可

本人交易查询和响应处理参考 [leverimmy/THU-Annual-Eat](https://github.com/leverimmy/THU-Annual-Eat/blob/613ff23/main.py)，感谢 leverimmy、Ze-en Xiong、原创意作者 Rose-max111 和其他贡献者。本次改动加入临时浏览器认证、Excel 读取、本地海报排版与模拟预览，并修正同期支出占比。

沿用 [CC BY-NC-SA 4.0](LICENSE)。非商业再分发请保留署名、来源、改动和相同许可。许可不授予访问他人数据或使用学校商标的权利。
