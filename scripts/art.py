"""Original vector motifs for the local yearbook. Coordinates use a 1080 × 1440 canvas."""

from html import escape
from math import cos, pi, sin
from unicodedata import east_asian_width

INK = '#30174c'
MILK = '#fff6e3'
LIME = '#e3fa73'
PURPLE = '#7242c1'
LILAC = '#cdb6ff'
ORANGE = '#ff7955'
GOLD = '#ffda81'


def text(x, y, label, size=32, color=INK, align='start', width=960, weight=800):
    value = str(label)
    units = sum(1.02 if east_asian_width(c) in 'WF' else 0.66 for c in value)
    size = min(size, width / max(units, 1))
    return (
        f'<text x="{x}" y="{y}" font-size="{size:.2f}" font-weight="{weight}" '
        f'fill="{color}" text-anchor="{align}">{escape(value)}</text>'
    )


def rect(x, y, w, h, color, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def circle(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def group(x, y, scale, content, rotation=0):
    return f'<g transform="translate({x},{y}) scale({scale}) rotate({rotation})">{content}</g>'


def flower(x, y, size, color, center=INK):
    petals = ''.join(circle(12 * cos(n * pi / 4), 12 * sin(n * pi / 4), 8, color) for n in range(8))
    return group(x, y, size / 40, petals + circle(0, 0, 5, center))


def spark(x, y, size, color):
    return group(
        x, y, size / 50, f'<path d="M0 -25 Q3 -3 25 0 Q3 3 0 25 Q-3 3 -25 0 Q-3 -3 0 -25" fill="{color}"/>'
    )


def bowl(x, y, scale=1, color=LIME, angle=-6):
    return group(
        x,
        y,
        scale,
        f"""
    <g stroke="{INK}" stroke-width="6" stroke-linejoin="round">
      <path fill="{GOLD}" d="M45 6L134 -120L145 -113L63 13ZM60 15L170 -83L179 -74L75 25Z"/>
      <path fill="{LILAC}" d="M-56 78L-62 104Q0 116 62 104L56 78Z"/>
      <path fill="{MILK}" d="M-140 6Q-143 -26 -116 -31Q-114 -61 -85 -59Q-64 -100 -32 -82Q0 -120 31 -89Q60 -104 84 -69Q113 -69 117 -43Q148 -40 140 6Z"/>
      <path fill="white" d="M-77 5Q-86 -32 -50 -32Q-35 -69 -4 -56Q31 -78 51 -38Q85 -36 69 4Z"/>
      <circle cx="-4" cy="-19" r="25" fill="{ORANGE}"/>
      <path fill="{color}" d="M-151 1Q-132 95 0 95Q132 95 151 1Z"/>
      <rect x="-158" y="-12" width="316" height="22" rx="11" fill="{color}"/>
      <path d="M-12 55Q0 72 12 55" fill="none" stroke-linecap="round"/>
    </g>
    <g fill="{INK}"><ellipse cx="-38" cy="43" rx="7" ry="14"/><ellipse cx="38" cy="43" rx="7" ry="14"/></g>
    <g fill="{ORANGE}"><ellipse cx="-63" cy="58" rx="14" ry="6"/><ellipse cx="63" cy="58" rx="14" ry="6"/></g>
    <path d="M-97 -25l6 -6M-57 -64l7 5M72 -46l6 6M102 -29l-7 6" stroke="{PURPLE}" stroke-width="4" stroke-linecap="round"/>
    """,
        angle,
    )


def gate():
    left = f"""
    <g stroke="{INK}" stroke-width="6">
      <path fill="{MILK}" d="M-340 0H-159V197H-340ZM-270 197V88a41 41 0 0 1 82 0V197Z" fill-rule="evenodd"/>
      {rect(-350, -12, 200, 23, LILAC)}{rect(-344, 8, 65, 18, LILAC)}{rect(-344, 164, 65, 32, LILAC)}
      {rect(-187, -75, 48, 271, MILK)}{rect(-194, -72, 62, 23, LILAC)}{rect(-194, 157, 62, 38, LILAC)}
    </g>"""
    return group(
        540,
        611,
        1,
        left
        + '<g transform="scale(-1,1)">'
        + left
        + '</g>'
        + f"""
    <g stroke="{INK}" stroke-width="6" fill="{MILK}">
      <path d="M-140 186V-82L0 -148L140 -82V186H94V22a94 94 0 0 0 -188 0V186Z"/>
      <path d="M-215 -72V-99H-125L0 -169L125 -99H215V-72H119L0 -140L-119 -72Z"/>
      {rect(-74, -103, 148, 50, MILK)}<path d="M-374 194H374L390 215H-390Z"/>
    </g>"""
        + text(0, -66, '園 華 清', 32, INK, 'middle', 130),
    )


def clock(x, y, scale, hour, minute=0):
    ticks = ''.join(group(0, 0, 1, rect(-3, -94, 6, 17, INK, 3), i * 30) for i in range(12))
    return group(
        x,
        y,
        scale,
        circle(0, 0, 109, INK)
        + circle(0, 0, 103, LIME)
        + ticks
        + group(0, 0, 1, rect(-6, -78, 12, 83, INK, 6), minute * 6)
        + group(0, 0, 1, rect(-8, -60, 16, 68, INK, 8), hour * 30 + minute * 0.5)
        + circle(0, 0, 7, ORANGE),
    )


def ticket(x, y, label, color, angle):
    return group(
        x, y, 1, rect(-105, -36, 210, 72, color, 36) + text(0, 12, label, 32, INK, 'middle', 180), angle
    )


def cover():
    return (
        gate()
        + rect(0, 824, 1080, 5, LILAC)
        + rect(255, 926, 570, 42, PURPLE, 26)
        + bowl(540, 748, 1.57)
        + flower(874, 439, 68, LILAC)
        + flower(135, 670, 63, ORANGE)
        + spark(134, 495, 86, LIME)
        + spark(948, 580, 77, ORANGE)
        + ticket(172, 906, '清华园限定', ORANGE, -9)
        + ticket(905, 906, '开饭啦！', LIME, 9)
    )


def shop(x=884, y=274):
    roof = ''.join(rect(i * 38 - 114, -40, 38, 47, ORANGE if i % 2 == 0 else MILK, 14) for i in range(6))
    return group(
        x,
        y,
        1,
        f"""
      <g stroke="{INK}" stroke-width="6" stroke-linejoin="round">
      {rect(-96, -36, 192, 134, MILK, 12)}{rect(-68, 26, 52, 72, LILAC, 5)}{rect(5, 26, 66, 44, LIME, 8)}
      <path d="M-114 -36L-89 -90H89L114 -36Z" fill="{GOLD}"/>{roof}
      </g>"""
        + spark(98, -101, 47, PURPLE),
        -6,
    )


def tea(x=884, y=272, scale=1):
    pearls = ''.join(circle(i, j, 10, INK) for i, j in [(-36, 78), (-10, 94), (12, 69), (39, 87)])
    return group(
        x,
        y,
        scale,
        f"""
      <g stroke="{INK}" stroke-width="8" stroke-linejoin="round">
      <path d="M18 -51L37 -142H54L39 -51Z" fill="{LIME}"/>
      <path d="M-80 -54Q-78 -105 -42 -94Q-22 -140 8 -103Q53 -122 76 -54Z" fill="{MILK}"/>
      <path d="M-78 -58H78L57 117H-57Z" fill="{ORANGE}"/>
      <path d="M-78 -52H78L71 -4Q40 13 0 -4T-72 -4Z" fill="{MILK}"/>
      {rect(-91, -74, 182, 31, LIME, 14)}
      <path d="M-9 38Q0 50 10 38" fill="none" stroke-linecap="round"/>
      </g>"""
        + circle(-30, 26, 7, INK)
        + circle(30, 26, 7, INK)
        + pearls,
        10,
    )


def calendar_icon():
    out = rect(-109, -87, 218, 182, INK, 24) + rect(-102, -80, 204, 168, MILK, 19)
    out += rect(-102, -80, 204, 55, ORANGE, 16) + rect(-102, -59, 204, 34, ORANGE)
    for i in range(8):
        out += rect(-80 + 43 * (i % 4), -6 + 43 * (i // 4), 31, 31, PURPLE if i == 6 else LILAC, 7)
    for x in (-57, 57):
        out += rect(x - 7, -108, 14, 53, INK, 7)
    return group(887, 270, 1, out, 8)


def pot(x=881, y=282, scale=0.72):
    return group(
        x,
        y,
        scale,
        f"""
    <g stroke="{INK}" stroke-linejoin="round" stroke-width="8">
      {rect(-166, -20, 332, 60, GOLD, 30)}
      <path d="M-128 -22H128L111 60Q106 98 0 98T-111 60Z" fill="{ORANGE}"/>
      <ellipse cx="0" cy="-23" rx="128" ry="43" fill="{GOLD}"/>
      {circle(-58, -27, 23, MILK)}{circle(64, -29, 22, MILK)}
      <path d="M-30 -11L-4 -47L34 -24L15 5Z" fill="{LIME}"/>
      <path d="M-14 57Q0 72 14 57" fill="none" stroke-linecap="round"/>
    </g>
    <path d="M-58 -86Q-38 -106 -56 -126M0 -83Q17 -102 1 -120M58 -86Q78 -106 60 -126"
          stroke="{INK}" fill="none" stroke-width="9" stroke-linecap="round"/>
    """
        + circle(-35, 48, 8, INK)
        + circle(35, 48, 8, INK),
        -5,
    )
