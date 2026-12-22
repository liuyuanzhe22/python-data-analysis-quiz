# -*- coding: utf-8 -*-
"""轻量 SVG 图表（服务端生成字符串，由 st.html 直接渲染，不依赖前端 Vega-Lite JS 懒加载）。"""
import math
from html import escape

FONT = "-apple-system,'Segoe UI','Microsoft YaHei','PingFang SC','Noto Sans SC',sans-serif"
BLUE = "#2563eb"
CAT = ["#2563eb", "#0891b2", "#7c3aed", "#db2777", "#ea580c", "#16a34a"]


def _t(x, y, s, size=11.5, fill="#475569", anchor="start", weight="400", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}"{extra}>{escape(str(s))}</text>')


def _svg(body, height, w=640):
    return (f'<svg viewBox="0 0 {w} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'style="width:100%;height:auto;display:block;font-family:{FONT}">{body}</svg>')


def _short(s, n):
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def _nice_step(raw):
    """把步长取整到 1/2/2.5/5×10^k。"""
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            return m * mag
    return 10 * mag


def _nice_max(v, ticks=4):
    """y 轴上限取整齐刻度（如 80000 / 800）。"""
    return _nice_step(max(v, 1e-9) / ticks) * ticks


def _nice_range(lo, hi, n=5):
    """返回对齐到整齐刻度的 (下限, 上限, 步长)。"""
    step = _nice_step(max(hi - lo, 1e-9) / n)
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def _axis_num(v):
    """坐标轴刻度：大数用“万”简化。"""
    if v >= 10000:
        return f"{v / 10000:.1f}".rstrip("0").rstrip(".") + "万"
    if v >= 1000:
        return f"{v:,.0f}"
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def hbar(items, height=260, value_fmt="{:,.0f}", label_w=150, max_label=11, pad_r=64, top=6, bottom=6, w=640):
    """横向条形图。items: [{'label','value','color'?}]，按自上而下顺序排列。"""
    n = max(len(items), 1)
    rh = (height - top - bottom) / n
    bh = min(rh * 0.64, 22)
    vmax = max([it["value"] for it in items] + [1e-9]) * 1.02
    plot_w = w - label_w - pad_r
    out = []
    for i, it in enumerate(items):
        cy = top + rh * i + rh / 2
        v = it["value"]
        bw = max(v / vmax * plot_w, 1.5) if v > 0 else 0
        c = it.get("color", BLUE)
        out.append(f'<g><title>{escape(str(it["label"]))}：{value_fmt.format(v)}</title>')
        out.append(_t(label_w - 8, cy + 4, _short(it["label"], max_label), 11.5, "#334155", "end"))
        if bw > 0:
            out.append(f'<rect x="{label_w}" y="{cy - bh / 2:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{c}" opacity="0.92"/>')
        out.append(_t(label_w + bw + 5, cy + 4, value_fmt.format(v), 11, "#475569", "start", "600"))
        out.append("</g>")
    return _svg("".join(out), height, w)


def grouped_hbar(labels, series, height=250, value_fmt="{:,.0f}", label_w=128, max_label=10, w=640):
    """分组横向条形。series: [(名称, [值...], 颜色), ...]"""
    n = max(len(labels), 1)
    k = len(series)
    top, bottom, pad_r = 30, 4, 46
    rh = (height - top - bottom) / n
    bh = min(rh / k * 0.70, 13)
    vmax = max([v for _, vs, _ in series for v in vs] + [1e-9]) * 1.02
    plot_w = w - label_w - pad_r
    out = []
    lx = label_w
    for name, _, color in series:
        out.append(f'<rect x="{lx}" y="6" width="10" height="10" rx="2" fill="{color}"/>')
        out.append(_t(lx + 14, 15, name, 11, "#475569"))
        lx += 70
    for i, lab in enumerate(labels):
        gy = top + rh * i
        cy = gy + rh / 2
        out.append(_t(label_w - 8, cy + 4, _short(lab, max_label), 11.5, "#334155", "end"))
        for j, (name, vs, color) in enumerate(series):
            v = vs[i]
            y = gy + (rh - k * bh) / 2 + j * bh
            bw = max(v / vmax * plot_w, 1.5) if v > 0 else 0
            out.append(f'<g><title>{escape(str(lab))} · {escape(name)}：{value_fmt.format(v)}</title>')
            if bw > 0:
                out.append(f'<rect x="{label_w}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{color}" opacity="0.92"/>')
            out.append(_t(label_w + bw + 5, y + bh - 1.5, value_fmt.format(v), 10.5,
                          color if v == 0 else "#475569", "start", "600"))  # 0 值用系列色突出“已清零”
            out.append("</g>")
    return _svg("".join(out), height, w)


def vbar(labels, values, colors=None, height=220, value_fmt="{:,.0f}", y_max=None, ticks=4, max_label=8, w=640):
    """竖向柱状图（单系列），柱顶标数值。"""
    l, r, t, b = 52, 14, 26, 26
    pv = w - l - r
    ph = height - t - b
    vmax = y_max or _nice_max(max(list(values) + [1e-9]) * 1.08, ticks)
    out = []
    for i in range(ticks + 1):
        v = vmax * i / ticks
        y = t + ph - ph * i / ticks
        out.append(f'<line x1="{l}" y1="{y:.1f}" x2="{l + pv}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        out.append(_t(l - 6, y + 4, _axis_num(v), 10.5, "#64748b", "end"))
    n = max(len(labels), 1)
    slot = pv / n
    bw = min(slot * 0.56, 56)
    for i, (lab, v) in enumerate(zip(labels, values)):
        cx = l + slot * i + slot / 2
        h = ph * v / vmax if vmax else 0
        c = colors[i] if colors else BLUE
        out.append(f'<g><title>{escape(str(lab))}：{value_fmt.format(v)}</title>')
        if h > 0:
            out.append(f'<rect x="{cx - bw / 2:.1f}" y="{t + ph - h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="4" fill="{c}" opacity="0.92"/>')
        out.append(_t(cx, t + ph - h - 6, value_fmt.format(v), 11, "#1e3a8a", "middle", "700"))
        out.append(_t(cx, t + ph + 16, _short(lab, max_label), 11, "#475569", "middle"))
        out.append("</g>")
    return _svg("".join(out), height, w)


def area_line(labels, values, height=240, value_fmt="{:,.0f}", color=BLUE, w=640):
    """面积 + 折线趋势图（数值标签显示在数据点上方）。"""
    if not values:
        return _svg(_t(20, height / 2, "暂无数据", 12, "#94a3b8"), height, w)
    l, r, t, b = 50, 34, 28, 26
    pv = w - l - r
    ph = height - t - b
    vmax = _nice_max(max(list(values) + [1e-9]) * 1.12, 4)
    n = len(values)
    xs = [l + pv * i / max(n - 1, 1) for i in range(n)]
    ys = [t + ph - ph * v / vmax for v in values]
    out = [
        '<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#93c5fd" stop-opacity=".85"/>'
        '<stop offset="1" stop-color="#eff6ff" stop-opacity=".6"/></linearGradient></defs>'
    ]
    for i in range(5):
        v = vmax * i / 4
        y = t + ph - ph * i / 4
        out.append(f'<line x1="{l}" y1="{y:.1f}" x2="{l + pv}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        out.append(_t(l - 6, y + 4, _axis_num(v), 10.5, "#64748b", "end"))
    area = (f"M{xs[0]:.1f},{t + ph:.1f} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
            + f" L{xs[-1]:.1f},{t + ph:.1f} Z")
    out.append(f'<path d="{area}" fill="url(#ag)"/>')
    out.append('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
               + f'" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (lab, v, x, y) in enumerate(zip(labels, values, xs, ys)):
        anchor = "start" if i == 0 else ("end" if i == n - 1 else "middle")
        out.append(f'<g><title>{escape(str(lab))}：{value_fmt.format(v)}</title>')
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" stroke="#fff" stroke-width="2"/>')
        out.append(_t(x, y - 12, value_fmt.format(v), 11, "#1e3a8a", anchor, "700"))
        out.append(_t(x, t + ph + 17, lab, 11, "#475569", "middle"))
        out.append("</g>")
    return _svg("".join(out), height, w)


def line_chart(labels, values, height=170, y_min=3.0, y_max=4.6, value_fmt="{:.2f}", color=BLUE, ticks=4, w=640):
    """折线图，y 轴范围固定（如评分 3.0~4.6）。"""
    l, r, t, b = 40, 34, 26, 24
    pv = w - l - r
    ph = height - t - b
    n = len(values)
    xs = [l + pv * i / max(n - 1, 1) for i in range(n)]
    ys = [t + ph - ph * (v - y_min) / (y_max - y_min) for v in values]
    out = []
    for i in range(ticks + 1):
        v = y_min + (y_max - y_min) * i / ticks
        y = t + ph - ph * i / ticks
        out.append(f'<line x1="{l}" y1="{y:.1f}" x2="{l + pv}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        out.append(_t(l - 6, y + 4, f"{v:.1f}", 10.5, "#64748b", "end"))
    out.append('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
               + f'" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (lab, v, x, y) in enumerate(zip(labels, values, xs, ys)):
        anchor = "start" if i == 0 else ("end" if i == n - 1 else "middle")
        out.append(f'<g><title>{escape(str(lab))}：{value_fmt.format(v)}</title>')
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" stroke="#fff" stroke-width="2"/>')
        out.append(_t(x, y - 11, value_fmt.format(v), 11, "#1e3a8a", anchor, "700"))
        out.append(_t(x, t + ph + 17, lab, 11, "#475569", "middle"))
        out.append("</g>")
    return _svg("".join(out), height, w)


def scatter(points, height=300, x_title="", y_title="", x_fmt="{:,.0f}", y_fmt="{:.1f}",
            x_domain=None, y_domain=None, r_range=(5, 20), legend=None,
            x_rule=None, y_rule=None, label_points=(), ticks=4, w=640):
    """气泡散点图。
    points: [{'x','y','size','color','tip'}]；label_points: [{'x','y','text','color'?}]；
    legend: [(名称, 颜色)]；x_rule / y_rule: 中位数参考线。
    """
    l, r, t, b = 56, 20, 36 if legend else 16, 44
    pv = w - l - r
    ph = height - t - b
    xs_ = [float(p["x"]) for p in points] or [0.0]
    ys_ = [float(p["y"]) for p in points] or [0.0]
    ss_ = [float(p["size"]) for p in points] or [1.0]
    x0, x1 = x_domain or (min(0.0, min(xs_) * 0.9), max(xs_) * 1.08)
    y0, y1 = y_domain or (min(0.0, min(ys_) * 0.9) if min(ys_) >= 0 else min(ys_) * 1.1, max(ys_) * 1.08)
    x0, x1, xs_step = _nice_range(x0, x1, ticks + 1)
    y0, y1, ys_step = _nice_range(y0, y1, ticks + 1)

    def px(v):
        return l + pv * (v - x0) / max(x1 - x0, 1e-9)

    def py(v):
        return t + ph - ph * (v - y0) / max(y1 - y0, 1e-9)

    out = []
    vy = y0
    while vy <= y1 + 1e-9:
        y = py(vy)
        out.append(f'<line x1="{l}" y1="{y:.1f}" x2="{l + pv}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        out.append(_t(l - 6, y + 4, y_fmt.format(vy), 10.5, "#64748b", "end"))
        vy += ys_step
    vx = x0
    while vx <= x1 + 1e-9:
        x = px(vx)
        out.append(f'<line x1="{x:.1f}" y1="{t}" x2="{x:.1f}" y2="{t + ph}" stroke="#f1f5f9"/>')
        out.append(_t(x, t + ph + 16, x_fmt.format(vx), 10.5, "#64748b", "middle"))
        vx += xs_step
    if x_rule is not None:
        xr = px(x_rule)
        out.append(f'<line x1="{xr:.1f}" y1="{t}" x2="{xr:.1f}" y2="{t + ph}" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="6 4"/>')
    if y_rule is not None:
        yr = py(y_rule)
        out.append(f'<line x1="{l}" y1="{yr:.1f}" x2="{l + pv}" y2="{yr:.1f}" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="6 4"/>')

    smin, smax = min(ss_), max(ss_)

    def radius(s):
        if smax - smin < 1e-9:
            return (r_range[0] + r_range[1]) / 2
        return r_range[0] + (r_range[1] - r_range[0]) * math.sqrt((s - smin) / (smax - smin))

    # 大气泡先画、小气泡后画（避免小点被遮挡）
    for p in sorted(points, key=lambda p: -float(p["size"])):
        out.append(f'<circle cx="{px(float(p["x"])):.1f}" cy="{py(float(p["y"])):.1f}" '
                   f'r="{radius(float(p["size"])):.1f}" fill="{p["color"]}" fill-opacity="0.82" '
                   f'stroke="#fff" stroke-width="1.2"><title>{escape(str(p.get("tip", "")))}</title></circle>')
    for lp in label_points:
        lx0, ly0 = px(float(lp["x"])), py(float(lp["y"]))
        txt = _short(lp["text"], 10)
        color = lp.get("color", "#334155")
        if lx0 + 8 + 12 * len(txt) > w - 4:  # 靠右边缘时改放左侧，避免出界
            out.append(_t(lx0 - 8, ly0 - 8, txt, 11, color, "end", "700"))
        elif ly0 < 20:  # 靠顶部时改放下方
            out.append(_t(lx0 + 8, ly0 + 16, txt, 11, color, "start", "700"))
        else:
            out.append(_t(lx0 + 8, ly0 - 8, txt, 11, color, "start", "700"))
    if legend:
        lx = l
        for name, color in legend:
            out.append(f'<circle cx="{lx + 5}" cy="13" r="5" fill="{color}"/>')
            out.append(_t(lx + 14, 17, name, 11, "#475569"))
            lx += 26 + 11.5 * len(str(name))
    if x_title:
        out.append(_t(l + pv / 2, height - 3, x_title, 11, "#64748b", "middle"))
    if y_title:
        out.append(f'<text x="13" y="{t + ph / 2:.1f}" font-size="11" fill="#64748b" text-anchor="middle" '
                   f'transform="rotate(-90 13 {t + ph / 2:.1f})">{escape(y_title)}</text>')
    return _svg("".join(out), height, w)
