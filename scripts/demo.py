"""Deterministic fictional data for the README and offline smoke tests."""

from datetime import date, timedelta
from random import Random


def example(summarize):
    random = Random(17)
    result = []
    for y in (2024, 2025):
        rows = []
        day = date(y, 1, 1)
        while day.year == y:

            def add(clock, place, value, day=day, rows=rows):
                rows.append(dict(mername=place, txdate=f'{day} {clock}:00', txamt=value))

            if day.month not in (2, 8) and (day.month == 4 or random.random() < 0.84):
                if random.random() < (0.5 if y == 2024 else 0.28):
                    add('07:26', '桃李园_烤烙组', 430)
                if random.random() < 0.92:
                    clock = random.choice(['11:21', '11:42', '12:14', '12:31'])
                    if y == 2025 and random.random() < 0.48:
                        clock = '11:36'
                    add(
                        clock,
                        random.choice(
                            [
                                '紫荆园_米粉米线组',
                                '紫荆园_拉面',
                                '清芬园_水饺组',
                                '听涛园_基本伙',
                                '紫荆园_西北面食',
                            ]
                        ),
                        random.randrange(750, 1800),
                    )
                if random.random() < 0.76:
                    if random.random() < 0.4:
                        add('17:38', '桃李园_麻辣香锅', 1850)
                        if random.random() < 0.65:
                            add('17:44', '桃李园_冷饮组', 350)
                    else:
                        add(
                            random.choice(['17:18', '18:06', '18:35']),
                            random.choice(['清芬园_日式拉面', '丁香园_大菜组', '紫荆园_家常菜']),
                            1280,
                        )
            day += timedelta(days=1)
        result.append(summarize(rows, date(y, 12, 31)))
    return result
