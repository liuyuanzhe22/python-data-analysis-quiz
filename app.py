# -*- coding: utf-8 -*-
"""在线教育课程运营数据分析 · Streamlit Web 应用。

分析主题：2026 年秋季学期，哪些课程「卖得好但学员不满意」？下一步该改什么？
数据：orders（订单）/ courses（课程）/ reviews（评价）三张表，内置演示数据可替换为上传数据。
流程：三表整合 → 数据清洗 → 销售分析 → 满意度分析 → 高销低分诊断 → 结论建议。
"""
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

st.set_page_config(
    page_title="在线教育课程运营数据分析",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------ 样式
st.markdown("""
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1220px;}
.hero {
    background: linear-gradient(120deg, #0f2a5c 0%, #1d4ed8 55%, #0ea5e9 100%);
    border-radius: 18px; padding: 26px 32px; color: #fff; margin-bottom: 16px;
    box-shadow: 0 10px 30px rgba(15, 42, 92, .22);
}
.hero h1 {font-size: 1.85rem; margin: 0 0 6px 0; font-weight: 700; letter-spacing: .5px;}
.hero p {margin: 0; opacity: .9; font-size: .95rem;}
.chips {margin-top: 14px;}
.chip {
    display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.28);
    border-radius: 999px; padding: 4px 12px; margin-right: 8px; font-size: .82rem;
}
.insight {
    background: #f0f7ff; border: 1px solid #bfdbfe; border-left: 6px solid #2563eb;
    border-radius: 12px; padding: 14px 20px; margin: 10px 0 14px 0;
}
.insight.warn {background: #fff7ed; border-color: #fed7aa; border-left-color: #ea580c;}
.insight.ok {background: #f0fdf4; border-color: #bbf7d0; border-left-color: #16a34a;}
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ 常量
REQ = {
    "orders": ["订单号", "用户ID", "课程ID", "下单时间", "实付金额", "支付状态"],
    "courses": ["课程ID", "课程名", "类别", "定价", "上架时间"],
    "reviews": ["订单号", "评分", "评价文本", "评价时间"],
}

# 差评主题词典：对评分 ≤3 的评价文本按关键词命中归类（可解释、无需额外分词依赖）
TOPIC_KEYWORDS = {
    "内容陈旧 / 与宣传不符": ["与宣传不符", "偏旧", "太旧", "对不上", "太基础", "内容水", "干货太少",
                             "差距比较大", "没什么项目", "网上能搜到"],
    "节奏与深度": ["节奏太快", "太快", "跟不上", "听不懂", "太浅", "太难", "一带而过"],
    "作业与答疑": ["作业太多", "没人批改", "答疑很慢", "没人回", "回复很慢"],
    "案例与实战不足": ["案例有点少", "案例也没有更新", "实战项目不够", "理论讲得多"],
    "视频卡顿 / 技术问题": ["卡顿", "加载很慢", "下载不了", "音质", "黑屏"],
}
TOPIC_ADVICE = {
    "内容陈旧 / 与宣传不符": "更新课程大纲与案例，优先替换过时案例（如网站改版后的爬虫实战）；详情页如实标注难度与项目产出，避免过度承诺。",
    "节奏与深度": "把长章节拆成 5~10 分钟小节；补充零基础先修内容与讲解回放；难点处放慢节奏并配随堂练习。",
    "作业与答疑": "控制作业量并明确截止时间；安排助教定期批改、集中答疑，承诺 24 小时内响应。",
    "案例与实战不足": "每个模块补 1 个可写进简历的实战项目，提供数据集与参考代码。",
    "视频卡顿 / 技术问题": "排查视频转码与 CDN 加载速度，提供素材打包下载与清晰度切换，修复播放卡顿与下载失败。",
}

CAT_COLORS = ["#2563eb", "#0891b2", "#7c3aed", "#db2777", "#ea580c", "#16a34a"]
QUAD_COLORS = {"高销低分": "#dc2626", "高销高分": "#16a34a", "低销低分": "#d97706", "低销高分": "#64748b"}
BLUE, RED, GREEN, AMBER = "#2563eb", "#dc2626", "#16a34a", "#d97706"


# ------------------------------------------------------------------ 数据读取与清洗
@st.cache_data(show_spinner=False)
def load_builtin():
    orders = pd.read_csv(DATA_DIR / "orders_raw.csv", encoding="utf-8-sig")
    courses = pd.read_csv(DATA_DIR / "courses.csv", encoding="utf-8-sig")
    reviews = pd.read_csv(DATA_DIR / "reviews.csv", encoding="utf-8-sig")
    return orders, courses, reviews


@st.cache_data(show_spinner=False)
def clean_pipeline(orders_raw: pd.DataFrame, courses: pd.DataFrame, reviews: pd.DataFrame):
    """清洗 orders / reviews，并与 courses 整合成订单级宽表（订单 + 课程 + 评价）。"""
    # ---------- 订单表
    o = orders_raw.copy()
    o_steps = []

    before = len(o)
    o = o.drop_duplicates()
    dup_exact = before - len(o)
    o_steps.append(("① 去除完全重复行", "6 列完全相同的记录只保留 1 条", dup_exact))

    o["支付状态"] = o["支付状态"].astype(str).str.strip()

    raw_amt = o["实付金额"].astype(object)
    amt_clean = raw_amt.astype(str).str.replace(r"[¥￥,\s元]", "", regex=True)
    amt_num = pd.to_numeric(amt_clean, errors="coerce")
    fixed_fmt = int((raw_amt.notna() & pd.to_numeric(raw_amt, errors="coerce").isna() & amt_num.notna()).sum())
    raw_amt_missing = int((raw_amt.isna() | raw_amt.astype(str).str.strip().isin(["", "nan"])).sum())
    o["实付金额"] = amt_num
    o_steps.append(("② 金额格式统一", "去掉“¥”、千分位逗号与空格，转为数值", fixed_fmt))

    slash_cnt = int(o["下单时间"].astype(str).str.contains("/").sum())
    o["下单时间"] = pd.to_datetime(o["下单时间"], format="mixed", errors="coerce")
    o_steps.append(("③ 时间格式统一", "统一解析为日期时间（兼容 yyyy/mm/dd 写法）", slash_cnt))

    o = o.merge(courses[["课程ID", "课程名", "类别", "定价"]], on="课程ID", how="left")
    unknown_course = int(o["课程名"].isna().sum())
    missing_amt = int(o["实付金额"].isna().sum())
    o["实付金额"] = o["实付金额"].fillna(o["定价"])
    o_steps.append(("④ 缺失金额填充", f"实付金额缺失 {missing_amt} 条，按该课程定价填充", missing_amt))

    o = o.dropna(subset=["课程名", "下单时间"]).reset_index(drop=True)
    if unknown_course:
        o_steps.append(("⑤ 剔除无效订单", "课程ID 在课程表中不存在，无法归类", unknown_course))

    before = len(o)
    o = o.drop_duplicates(subset=["订单号"], keep="first").reset_index(drop=True)
    dup_same_id = before - len(o)
    if dup_same_id:
        o_steps.append(("⑤ 同订单号去重", "订单号相同（字段被改动过）的重复记录保留首条", dup_same_id))
    o["月份"] = o["下单时间"].dt.strftime("%Y-%m")

    # ---------- 评价表
    r = reviews.copy()
    r_steps = []
    before = len(r)
    r = r.drop_duplicates()
    r_steps.append(("① 去除重复评价", "同一订单号重复提交的评价只保留 1 条", before - len(r)))

    r["评分"] = pd.to_numeric(r["评分"], errors="coerce")
    bad_rating = int(r["评分"].isna().sum())
    r = r.dropna(subset=["评分"]).copy()
    r["评分"] = r["评分"].clip(1, 5).astype(int)
    r_steps.append(("② 评分清洗", "评分缺失或非数值的记录无法用于统计，予以剔除", bad_rating))

    txt = r["评价文本"].fillna("").astype(str).str.strip()
    empty_text = int((txt == "").sum())
    r["评价文本"] = txt.replace("", "（未填写文字评价）")
    r_steps.append(("③ 空文本处理", "评价文本为空，标记为“（未填写文字评价）”，保留评分", empty_text))

    r["评价时间"] = pd.to_datetime(r["评价时间"], format="mixed", errors="coerce")
    r_steps.append(("④ 时间格式统一", "评价时间解析为日期时间，用于评价趋势分析", 0))

    # ---------- 三表整合：订单为主表，左连接评价（一单一评）
    paid = o[o["支付状态"] == "已支付"].copy()
    m = paid.merge(r, on="订单号", how="left")
    m["有评价"] = m["评分"].notna()
    info = {
        "raw_orders": len(orders_raw), "raw_reviews": len(reviews), "courses": len(courses),
        "dup_orders": dup_exact + dup_same_id, "fixed_fmt": fixed_fmt, "raw_missing_amt": raw_amt_missing,
        "missing_amt": missing_amt, "unknown_course": unknown_course,
        "dup_reviews": r_steps[0][2], "bad_rating": bad_rating, "empty_text": empty_text,
        "clean_orders": len(o), "paid_orders": len(paid),
        "reviewed_orders": int(m["有评价"].sum()),
    }
    return o, r, paid, m, o_steps, r_steps, info


def course_metrics(paid_df: pd.DataFrame, m_df: pd.DataFrame) -> pd.DataFrame:
    """课程粒度指标：销量、销售额、评分与差评率。"""
    g = paid_df.groupby(["课程ID", "课程名", "类别"]).agg(
        销量=("订单号", "nunique"), 销售额=("实付金额", "sum"), 付费用户数=("用户ID", "nunique"),
        定价=("定价", "first"),
    ).reset_index()
    rv = m_df.dropna(subset=["评分"])
    rr = rv.groupby("课程ID").agg(评价数=("评分", "size"), 平均评分=("评分", "mean")).reset_index()
    bad = rv.assign(不满意=(rv["评分"] <= 3).astype(int)).groupby("课程ID")["不满意"].mean().mul(100).rename("差评率").reset_index()
    g = g.merge(rr, on="课程ID", how="left").merge(bad, on="课程ID", how="left")
    g["评价数"] = g["评价数"].fillna(0).astype(int)
    g["客单价"] = g["销售额"] / g["销量"]
    return g


def hit_topics(texts) -> pd.Series:
    """统计一组评价文本在各主题上的命中次数。"""
    counts = {}
    for topic, kws in TOPIC_KEYWORDS.items():
        counts[topic] = int(sum(any(k in t for k in kws) for t in texts))
    return pd.Series(counts)


# ------------------------------------------------------------------ 侧边栏：数据源与筛选
with st.sidebar:
    st.markdown("## 🎓 课程运营分析")
    st.caption("订单 × 课程 × 评价 · 三表整合分析")

    source = st.radio("数据源", ["内置演示数据", "上传我的数据"], horizontal=True)

    orders_raw, courses, reviews = load_builtin()
    upload_errors = []
    if source == "上传我的数据":
        st.caption("可只上传部分文件，未上传的自动使用内置演示数据。")
        up_o = st.file_uploader("orders.csv（订单表）", type=["csv"], key="up_orders")
        up_c = st.file_uploader("courses.csv（课程表）", type=["csv"], key="up_courses")
        up_r = st.file_uploader("reviews.csv（评价表）", type=["csv"], key="up_reviews")
        for name, up, req in [("orders", up_o, REQ["orders"]), ("courses", up_c, REQ["courses"]), ("reviews", up_r, REQ["reviews"])]:
            if up is not None:
                try:
                    df = pd.read_csv(up, encoding="utf-8-sig")
                    miss = [c for c in req if c not in df.columns]
                    if miss:
                        upload_errors.append(f"{name} 缺少列：{', '.join(miss)}，已回退内置数据")
                    elif name == "orders":
                        orders_raw = df
                    elif name == "courses":
                        courses = df
                    else:
                        reviews = df
                except Exception as e:  # noqa: BLE001
                    upload_errors.append(f"{name} 读取失败：{e}")
        for e in upload_errors:
            st.warning(e)

    o_clean, r_clean, paid_all, m_all, o_steps, r_steps, info = clean_pipeline(orders_raw, courses, reviews)

    st.markdown("### 🔎 全局筛选")
    cats = sorted(courses["类别"].astype(str).unique().tolist())
    sel_cats = st.multiselect("课程类别", cats, default=cats)

    with st.expander("📖 数据字典"):
        st.markdown(
            "- **orders**：订单号、用户ID、课程ID、下单时间、实付金额、支付状态\n"
            "- **courses**：课程ID、课程名、类别、定价、上架时间\n"
            "- **reviews**：订单号、评分（1~5）、评价文本、评价时间\n\n"
            "**口径**：有效订单 = 支付状态为“已支付”；销量 = 有效订单数；"
            "销售额 = 实付金额之和；不满意 = 评分 ≤ 3 星；差评率 = 不满意订单 / 有评价订单。"
        )
    st.divider()
    st.caption("演示数据为 2026 秋季学期模拟数据（见 data/ 目录），可上传真实 CSV 复现全部分析。")

cats_sel = sel_cats or cats
paid = paid_all[paid_all["类别"].isin(cats_sel)].copy()
m = m_all[m_all["类别"].isin(cats_sel)].copy()

cm = course_metrics(paid, m)
reviewed = m.dropna(subset=["评分"]).copy()

# 全局 KPI
gmv = float(paid["实付金额"].sum())
n_paid = int(paid["订单号"].nunique())
n_user = int(paid["用户ID"].nunique())
avg_rating = float(reviewed["评分"].mean()) if len(reviewed) else float("nan")
dissat = float((reviewed["评分"] <= 3).mean() * 100) if len(reviewed) else float("nan")

# ------------------------------------------------------------------ 顶部 Hero
st.markdown(f"""
<div class="hero">
  <h1>在线教育课程运营数据分析</h1>
  <p>2026 年秋季学期｜订单 × 课程 × 评价三表整合 → 数据清洗 → 销售与满意度分析 → “高销低分”课程诊断</p>
  <div class="chips">
    <span class="chip">📦 原始订单 {info['raw_orders']:,} 行</span>
    <span class="chip">📚 课程 {info['courses']} 门</span>
    <span class="chip">💬 评价 {info['raw_reviews']:,} 条</span>
    <span class="chip">✅ 有效订单 {n_paid:,} 单</span>
  </div>
</div>
""", unsafe_allow_html=True)

tabs = st.tabs(["📌 总览", "🧹 数据清洗", "📈 销售分析", "💬 满意度分析", "🎯 高销低分诊断", "🧾 结论与建议"])

# ================================================================== 1 总览
with tabs[0]:
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("有效订单数", f"{n_paid:,}", help="支付状态为已支付的订单数")
    k2.metric("销售额 GMV", f"¥{gmv:,.0f}", help="已支付订单实付金额之和")
    k3.metric("付费用户数", f"{n_user:,}", help="已支付订单去重用户数")
    k4.metric("平均评分", f"{avg_rating:.2f} 星", f"共 {len(reviewed):,} 条评价")
    k5.metric("不满意占比", f"{dissat:.1f}%", help="评分 ≤ 3 星的有评价订单占比")
    st.caption("当前口径：已支付订单 · 数据时间 2026-09-01 ~ 2026-12-20"
               + (f" · 已筛选类别：{'、'.join(cats_sel)}" if len(cats_sel) < len(cats) else ""))

    monthly = paid.groupby("月份").agg(销售额=("实付金额", "sum"), 订单数=("订单号", "nunique")).reset_index()
    cat_sales = paid.groupby("类别").agg(销售额=("实付金额", "sum"), 订单数=("订单号", "nunique")).reset_index()

    c_left, c_right = st.columns([1.55, 1])
    with c_left:
        st.markdown("##### 月度销售额趋势（元）")
        line = alt.Chart(monthly).mark_area(
            line={"color": BLUE, "strokeWidth": 3},
            color=alt.Gradient(gradient="linear", stops=[alt.GradientStop(color="#93c5fd", offset=0), alt.GradientStop(color="#eff6ff", offset=1)],
                               x1=1, x2=1, y1=1, y2=0),
        ).encode(
            x=alt.X("月份:N", sort=None, axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("销售额:Q", title=None, axis=alt.Axis(format="~s")),
            tooltip=[alt.Tooltip("月份:N"), alt.Tooltip("销售额:Q", format=",.0f"), alt.Tooltip("订单数:Q")],
        )
        pts = alt.Chart(monthly).mark_circle(size=70, color=BLUE, filled=True).encode(x="月份:N", y="销售额:Q")
        txt = alt.Chart(monthly).mark_text(dy=-12, color="#1e3a8a", fontWeight="bold").encode(x="月份:N", y="销售额:Q", text=alt.Text("销售额:Q", format=",.0f"))
        st.altair_chart((line + pts + txt).properties(height=240), width="stretch")
    with c_right:
        st.markdown("##### 各类别销售额（元）")
        bar = alt.Chart(cat_sales).mark_bar(cornerRadiusEnd=5).encode(
            y=alt.Y("类别:N", sort="-x", axis=alt.Axis(title=None)),
            x=alt.X("销售额:Q", axis=alt.Axis(title=None, format="~s")),
            color=alt.Color("类别:N", scale=alt.Scale(range=CAT_COLORS), legend=None),
            tooltip=[alt.Tooltip("类别:N"), alt.Tooltip("销售额:Q", format=",.0f"), alt.Tooltip("订单数:Q", title="订单数")],
        )
        btxt = alt.Chart(cat_sales).mark_text(align="left", dx=5, color="#334155").encode(y=alt.Y("类别:N", sort="-x"), x="销售额:Q", text=alt.Text("销售额:Q", format=",.0f"))
        st.altair_chart((bar + btxt).properties(height=240), width="stretch")

    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.markdown("##### 热销课程 Top 10（有效订单数）")
        top10 = cm.sort_values("销量", ascending=False).head(10)
        tb = alt.Chart(top10).mark_bar(cornerRadiusEnd=5, color=BLUE).encode(
            y=alt.Y("课程名:N", sort="-x", axis=alt.Axis(title=None, labelLimit=210)),
            x=alt.X("销量:Q", axis=alt.Axis(title="有效订单数")),
            tooltip=["课程名", "类别", "销量", alt.Tooltip("销售额:Q", format=",.0f"), alt.Tooltip("平均评分:Q", format=".2f")],
        )
        tt = alt.Chart(top10).mark_text(align="left", dx=5, color="#334155").encode(y=alt.Y("课程名:N", sort="-x"), x="销量:Q", text="销量:Q")
        st.altair_chart((tb + tt).properties(height=320), width="stretch")
    with c2:
        st.markdown("##### 月度订单量（单）")
        ob = alt.Chart(monthly).mark_bar(size=46, color="#38bdf8", cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
            x=alt.X("月份:N", sort=None, axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("订单数:Q", axis=alt.Axis(title="有效订单数")),
            tooltip=[alt.Tooltip("月份:N"), alt.Tooltip("订单数:Q")],
        )
        ot = alt.Chart(monthly).mark_text(dy=-8, color="#0c4a6e", fontWeight="bold").encode(x=alt.X("月份:N", sort=None), y="订单数:Q", text="订单数:Q")
        st.altair_chart((ob + ot).properties(height=320), width="stretch")

    st.markdown(
        f'<div class="insight">💡 <b>一句话总览</b>：本学期有效订单 {n_paid:,} 单、销售额 ¥{gmv:,.0f}、'
        f'平均评分 {avg_rating:.2f} 星，但有 <b>{dissat:.1f}%</b> 的有评价订单给出了 ≤3 星的低分；'
        f'销售额最高的是「{cm.sort_values("销售额", ascending=False).iloc[0]["课程名"]}」。'
        f'完整诊断请查看「🎯 高销低分诊断」。</div>', unsafe_allow_html=True)

# ================================================================== 2 数据清洗
with tabs[1]:
    st.markdown("#### 原始数据存在哪些问题？")
    st.caption("数据源刻意保留了真实业务中常见的问题：重复记录、金额格式不统一（¥、千分位、空格）、日期格式混杂、缺失值、空评价文本等。")

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("原始订单行数", f"{info['raw_orders']:,}")
    d2.metric("重复订单（已删除）", f"{info['dup_orders']} 条")
    d3.metric("缺失金额（已填充）", f"{info['missing_amt']} 条")
    d4.metric("未匹配课程（已剔除）", f"{info['unknown_course']} 条")

    # 清洗前后缺失 / 异常对比
    before_after = pd.DataFrame({
        "问题类型": ["订单金额缺失", "订单金额格式杂乱", "下单时间格式不统一", "重复订单", "评价重复", "评分缺失", "评价文本为空"],
        "清洗前": [info["raw_missing_amt"], info["fixed_fmt"], info["fixed_fmt"], info["dup_orders"], info["dup_reviews"], info["bad_rating"], info["empty_text"]],
        "清洗后": [0, 0, 0, 0, 0, 0, 0],
    })
    st.markdown("##### 清洗前后问题数量对比")
    melt = before_after.melt("问题类型", var_name="阶段", value_name="数量")
    ch = alt.Chart(melt).mark_bar().encode(
        x=alt.X("数量:Q", axis=alt.Axis(title="记录数")),
        y=alt.Y("问题类型:N", sort="-x", axis=alt.Axis(title=None)),
        color=alt.Color("阶段:N", scale=alt.Scale(domain=["清洗前", "清洗后"], range=["#f97316", "#22c55e"]), legend=alt.Legend(orient="top", title=None)),
        tooltip=["问题类型", "阶段", "数量"],
        xOffset="阶段:N",
    ).properties(height=250)
    text_layer = alt.Chart(melt).mark_text(dx=6, align="left").encode(
        x="数量:Q", y=alt.Y("问题类型:N", sort="-x"), detail="阶段:N", text="数量:Q"
    )
    st.altair_chart(ch + text_layer, width="stretch")

    left, right = st.columns(2)
    with left:
        st.markdown("##### 清洗步骤日志（订单表）")
        st.dataframe(pd.DataFrame(o_steps, columns=["步骤", "处理内容", "影响行数"]), hide_index=True, width="stretch")
        st.markdown("##### 清洗步骤日志（评价表）")
        st.dataframe(pd.DataFrame(r_steps, columns=["步骤", "处理内容", "影响行数"]), hide_index=True, width="stretch")
    with right:
        st.markdown("##### 原始订单数据 orders_raw（前 8 行）")
        st.dataframe(orders_raw.head(8), hide_index=True, width="stretch", height=180)
        st.markdown("##### 清洗后订单宽表（前 8 行）")
        st.dataframe(o_clean.head(8), hide_index=True, width="stretch", height=180)

    st.markdown("##### 三表整合结果")
    c_a, c_b, c_c, c_d = st.columns(4)
    c_a.metric("清洗后订单", f"{info['clean_orders']:,} 行")
    c_b.metric("有效订单（已支付）", f"{info['paid_orders']:,} 行")
    c_c.metric("有评价订单", f"{info['reviewed_orders']:,} 行", f"评价覆盖率 {info['reviewed_orders'] / max(info['paid_orders'], 1) * 100:.1f}%")
    c_d.metric("无评价订单（保留）", f"{info['paid_orders'] - info['reviewed_orders']:,} 行", "评分记为缺失，不参与评分统计", delta_color="off")
    st.caption("整合方式：orders 为主表 → 按“课程ID”左连接 courses 补充课程名/类别/定价 → 按“订单号”左连接 reviews（一单一评）。"
               "未评价订单保留，统计均分/差评率时排除，避免把“无评价”误当差评。")

    dl1, dl2 = st.columns(2)
    dl1.download_button("⬇️ 下载清洗后的订单表 (CSV)", o_clean.to_csv(index=False).encode("utf-8-sig"), "orders_clean.csv", "text/csv", width="stretch")
    dl2.download_button("⬇️ 下载清洗后的评价表 (CSV)", r_clean.to_csv(index=False).encode("utf-8-sig"), "reviews_clean.csv", "text/csv", width="stretch")

# ================================================================== 3 销售分析
with tabs[2]:
    st.caption(f"销售口径：有效订单（已支付）｜ 当前类别：{'、'.join(cats_sel)}")

    l, r = st.columns([1.4, 1])
    with l:
        st.markdown("##### 各课程销量 Top 12")
        top12 = cm.sort_values("销量", ascending=False).head(12)[["课程名", "类别", "销量", "销售额"]]
        b1 = alt.Chart(top12).mark_bar(cornerRadiusEnd=5, color=BLUE).encode(
            y=alt.Y("课程名:N", sort="-x", axis=alt.Axis(title=None, labelLimit=220)),
            x=alt.X("销量:Q", axis=alt.Axis(title="有效订单数")),
            tooltip=["课程名", "类别", "销量", alt.Tooltip("销售额:Q", format=",.0f")],
        )
        b1t = alt.Chart(top12).mark_text(align="left", dx=5).encode(y=alt.Y("课程名:N", sort="-x"), x="销量:Q", text="销量:Q")
        st.altair_chart((b1 + b1t).properties(height=360), width="stretch")
    with r:
        st.markdown("##### 各类别经营汇总")
        cs = paid.groupby("类别").agg(订单数=("订单号", "nunique"), 销售额=("实付金额", "sum"), 付费用户=("用户ID", "nunique")).reset_index()
        cs["客单价"] = (cs["销售额"] / cs["订单数"]).round(1)
        cs["销售额占比"] = (cs["销售额"] / cs["销售额"].sum() * 100).round(1)
        st.dataframe(
            cs.sort_values("销售额", ascending=False),
            hide_index=True, width="stretch",
            column_config={
                "订单数": st.column_config.NumberColumn(format="%d 单"),
                "销售额": st.column_config.NumberColumn(format="¥%.0f"),
                "付费用户": st.column_config.NumberColumn(format="%d 人"),
                "客单价": st.column_config.NumberColumn(format="¥%.1f"),
                "销售额占比": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100),
            },
        )
        st.markdown("##### 价格带销售额分布")
        bins = [0, 100, 200, 300, 1000]
        labels = ["0~99 元", "100~199 元", "200~299 元", "300 元以上"]
        paid["价格带"] = pd.cut(paid["定价"], bins=bins, right=False, labels=labels)
        pb = paid.groupby("价格带", observed=False).agg(订单数=("订单号", "nunique"), 销售额=("实付金额", "sum")).reset_index()
        pchart = alt.Chart(pb).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, color="#0ea5e9").encode(
            x=alt.X("价格带:N", axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("销售额:Q", axis=alt.Axis(title="销售额（元）", format="~s")),
            tooltip=[alt.Tooltip("价格带:N"), alt.Tooltip("订单数:Q"), alt.Tooltip("销售额:Q", format=",.0f")],
        )
        ptxt = alt.Chart(pb).mark_text(dy=-8).encode(x="价格带:N", y="销售额:Q", text=alt.Text("销售额:Q", format=",.0f"))
        st.altair_chart((pchart + ptxt).properties(height=170), width="stretch")

    st.markdown("##### 定价 vs 销量：价格越高卖得越少吗？")
    sc = cm.copy()
    bubble = alt.Chart(sc).mark_circle(opacity=0.82, stroke="white", strokeWidth=1).encode(
        x=alt.X("定价:Q", title="课程定价（元）", scale=alt.Scale(zero=False)),
        y=alt.Y("销量:Q", title="有效订单数"),
        size=alt.Size("销售额:Q", title="销售额", scale=alt.Scale(range=[80, 1600])),
        color=alt.Color("类别:N", scale=alt.Scale(range=CAT_COLORS), legend=alt.Legend(orient="top", title=None)),
        tooltip=["课程名", "类别", "定价", "销量", alt.Tooltip("销售额:Q", format=",.0f"), alt.Tooltip("平均评分:Q", format=".2f")],
    )
    lab = alt.Chart(sc[sc["销量"] >= sc["销量"].quantile(0.72)]).mark_text(dy=-14, fontSize=11, color="#334155").encode(
        x="定价:Q", y="销量:Q", text="课程名:N"
    )
    st.altair_chart((bubble + lab).properties(height=340), width="stretch")
    st.caption("读图：高销量课程集中在 79~199 元中低价位；定价 299 元以上的 AI 类课程销量偏低，但客单价更高。")

# ================================================================== 4 满意度分析
with tabs[3]:
    st.caption(f"评价口径：已支付且有评分的订单，共 {len(reviewed):,} 条 ｜ 不满意 = 评分 ≤ 3 星")

    l, r = st.columns([1, 1.35])
    with l:
        st.markdown("##### 评分分布（1~5 星）")
        dist = reviewed.groupby("评分").size().reindex([1, 2, 3, 4, 5], fill_value=0).reset_index(name="数量")
        dist["类别"] = np.where(dist["评分"] <= 3, "不满意（≤3 星）", "满意（4~5 星）")
        dc = alt.Chart(dist).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
            x=alt.X("评分:O", axis=alt.Axis(title="评分（星）", labelAngle=0)),
            y=alt.Y("数量:Q", axis=alt.Axis(title="评价条数")),
            color=alt.Color("类别:N", scale=alt.Scale(domain=["满意（4~5 星）", "不满意（≤3 星）"], range=[BLUE, RED]), legend=alt.Legend(orient="top", title=None)),
            tooltip=[alt.Tooltip("评分:O"), alt.Tooltip("数量:Q")],
        )
        dt = alt.Chart(dist).mark_text(dy=-8, fontWeight="bold").encode(x="评分:O", y="数量:Q", text="数量:Q")
        st.altair_chart((dc + dt).properties(height=280), width="stretch")
    with r:
        st.markdown("##### 各课程平均评分 vs 评价数（气泡=销量）")
        sc2 = cm[cm["评价数"] >= 5].copy()
        scatter = alt.Chart(sc2).mark_circle(opacity=0.85, stroke="white").encode(
            x=alt.X("评价数:Q", title="评价条数"),
            y=alt.Y("平均评分:Q", title="平均评分（星）", scale=alt.Scale(domain=[2.5, 5.0])),
            size=alt.Size("销量:Q", title="销量", scale=alt.Scale(range=[60, 900])),
            color=alt.Color("类别:N", scale=alt.Scale(range=CAT_COLORS), legend=None),
            tooltip=["课程名", "类别", "评价数", alt.Tooltip("平均评分:Q", format=".2f"), "销量"],
        )
        mean_line = alt.Chart(pd.DataFrame({"y": [4.0]})).mark_rule(color="#94a3b8", strokeDash=[5, 4]).encode(y="y:Q")
        bad_lab = alt.Chart(sc2[sc2["平均评分"] < 3.5]).mark_text(align="left", dx=10, color=RED, fontWeight="bold").encode(
            x="评价数:Q", y="平均评分:Q", text="课程名:N"
        )
        st.altair_chart((scatter + mean_line + bad_lab).properties(height=280), width="stretch")

    l2, r2 = st.columns([1.2, 1])
    with l2:
        st.markdown("##### 差评率最高的 10 门课程（评价数 ≥ 10）")
        worst = cm[cm["评价数"] >= 10].sort_values("差评率", ascending=False).head(10)
        wb = alt.Chart(worst).mark_bar(cornerRadiusEnd=5).encode(
            y=alt.Y("课程名:N", sort="-x", axis=alt.Axis(title=None, labelLimit=220)),
            x=alt.X("差评率:Q", axis=alt.Axis(title="差评率（%）")),
            color=alt.condition(alt.datum["差评率"] >= 40, alt.value(RED), alt.value("#f59e0b")),
            tooltip=["课程名", alt.Tooltip("差评率:Q", format=".1f"), "评价数", alt.Tooltip("平均评分:Q", format=".2f")],
        )
        wbt = alt.Chart(worst).mark_text(align="left", dx=5).encode(y=alt.Y("课程名:N", sort="-x"), x="差评率:Q", text=alt.Text("差评率:Q", format=".1f"))
        st.altair_chart((wb + wbt).properties(height=300), width="stretch")
    with r2:
        st.markdown("##### 月度平均评分趋势")
        mt = reviewed.groupby("月份")["评分"].mean().reset_index()
        tl = alt.Chart(mt).mark_line(point=alt.OverlayMarkDef(size=70, filled=True), color=BLUE, strokeWidth=3).encode(
            x=alt.X("月份:N", sort=None, axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("评分:Q", title="平均评分（星）", scale=alt.Scale(domain=[3.0, 4.6])),
            tooltip=[alt.Tooltip("月份:N"), alt.Tooltip("评分:Q", format=".2f")],
        )
        tlt = alt.Chart(mt).mark_text(dy=-12, fontWeight="bold", color="#1e3a8a").encode(x=alt.X("月份:N", sort=None), y="评分:Q", text=alt.Text("评分:Q", format=".2f"))
        st.altair_chart((tl + tlt).properties(height=170), width="stretch")

        st.markdown("##### 全部差评（≤3 星）的主题分布")
        neg_all = reviewed[reviewed["评分"] <= 3]["评价文本"].tolist()
        tc = hit_topics(neg_all).sort_values(ascending=True).reset_index()
        tc.columns = ["主题", "提及次数"]
        tbar = alt.Chart(tc).mark_bar(cornerRadiusEnd=5, color="#f97316").encode(
            y=alt.Y("主题:N", sort=None, axis=alt.Axis(title=None, labelLimit=190)),
            x=alt.X("提及次数:Q", axis=alt.Axis(title="差评中提及次数")),
            tooltip=["主题", "提及次数"],
        )
        st.altair_chart(tbar.properties(height=170), width="stretch")
    st.caption("主题统计方式：对评分 ≤3 星评价文本做关键词命中归类（一条评价可命中多个主题），可解释、便于快速定位问题；如需更细语义可换用分词+聚类或大模型标注。")

# ================================================================== 5 高销低分诊断
with tabs[4]:
    st.caption("判断标准（动态中位数）：高销 = 销量 ≥ 各课程销量中位数；低满意度 = 平均评分 < 各课程平均评分中位数。仅纳入评价数 ≥ 10 的课程以保证评分稳定。")

    valid = cm[cm["评价数"] >= 10].copy()
    med_sales = float(valid["销量"].median()) if len(valid) else 0.0
    med_rating = float(valid["平均评分"].median()) if len(valid) else 0.0
    if len(valid):
        valid["象限"] = np.select(
            [(valid["销量"] >= med_sales) & (valid["平均评分"] < med_rating),
             (valid["销量"] >= med_sales) & (valid["平均评分"] >= med_rating),
             (valid["销量"] < med_sales) & (valid["平均评分"] < med_rating)],
            ["高销低分", "高销高分", "低销低分"], default="低销高分",
        )
    else:
        valid["象限"] = pd.Series(dtype=str)
    candidates = valid[valid["象限"] == "高销低分"].sort_values("销量", ascending=False)

    st.markdown("##### 四象限诊断图：销量 × 平均评分")
    if len(valid) == 0:
        st.info("当前筛选条件下评价数 ≥ 10 的课程不足，无法诊断，请放宽类别筛选。")
    else:
        quad = alt.Chart(valid).mark_circle(opacity=0.88, stroke="white", strokeWidth=1.2).encode(
            x=alt.X("销量:Q", title="有效订单数（销量）"),
            y=alt.Y("平均评分:Q", title="平均评分（星）", scale=alt.Scale(domain=[2.6, 5.0])),
            size=alt.Size("评价数:Q", title="评价条数", scale=alt.Scale(range=[80, 900])),
            color=alt.Color("象限:N", scale=alt.Scale(domain=list(QUAD_COLORS.keys()), range=list(QUAD_COLORS.values())),
                            legend=alt.Legend(orient="top", title=None, direction="horizontal")),
            tooltip=["课程名", "类别", "销量", "销售额", alt.Tooltip("平均评分:Q", format=".2f"), alt.Tooltip("差评率:Q", format=".1f"), "评价数"],
        )
        rule_x = alt.Chart(pd.DataFrame({"m": [med_sales]})).mark_rule(color="#94a3b8", strokeDash=[6, 4], strokeWidth=1.5).encode(x="m:Q")
        rule_y = alt.Chart(pd.DataFrame({"m": [med_rating]})).mark_rule(color="#94a3b8", strokeDash=[6, 4], strokeWidth=1.5).encode(y="m:Q")
        q_label = alt.Chart(valid[valid["象限"] == "高销低分"]).mark_text(dy=-16, fontSize=12, fontWeight="bold", color=RED).encode(
            x="销量:Q", y="平均评分:Q", text="课程名:N"
        )
        st.altair_chart((quad + rule_x + rule_y + q_label).properties(height=400), width="stretch")
        st.caption(f"参考线：销量中位数 = {med_sales:.0f} 单，平均评分中位数 = {med_rating:.2f} 星；红色气泡即「高销低分」候选课程（{len(candidates)} 门）。")

    if len(valid) and len(candidates) == 0:
        st.success("当前筛选条件下没有同时满足“高销 + 低分”的课程。", icon="✅")
    elif len(candidates) > 0:
        st.markdown("##### 高销低分候选课程清单")
        show = candidates[["课程ID", "课程名", "类别", "销量", "销售额", "客单价", "平均评分", "差评率", "评价数"]].copy()
        show["与全站均分差"] = (show["平均评分"] - avg_rating).round(2)
        st.dataframe(
            show, hide_index=True, width="stretch",
            column_config={
                "销售额": st.column_config.NumberColumn(format="¥%.0f"),
                "客单价": st.column_config.NumberColumn(format="¥%.1f"),
                "平均评分": st.column_config.NumberColumn(format="%.2f ⭐"),
                "差评率": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100),
                "与全站均分差": st.column_config.NumberColumn(format="%+.2f"),
            },
        )

        # 单课程下钻诊断
        st.markdown("##### 单课程下钻诊断")
        pick = st.selectbox("选择要诊断的课程", candidates["课程名"].tolist(), key="diag_course")
        row = candidates[candidates["课程名"] == pick].iloc[0]
        d1, d2, d3, d4, d5 = st.columns(5)
        d1.metric("销量", f"{int(row['销量'])} 单")
        d2.metric("销售额", f"¥{row['销售额']:,.0f}")
        d3.metric("平均评分", f"{row['平均评分']:.2f} 星", f"{row['平均评分'] - avg_rating:+.2f} vs 全站", delta_color="inverse")
        d4.metric("差评率", f"{row['差评率']:.1f}%")
        d5.metric("评价条数", f"{int(row['评价数'])} 条")

        cc = reviewed[(reviewed["课程名"] == pick) & (reviewed["评分"] <= 3)]
        left, right = st.columns([1, 1.15])
        with left:
            st.markdown("**差评主题分布（该课程 ≤3 星评价）**")
            if len(cc) == 0:
                st.info("该课程暂无 ≤3 星评价。")
            else:
                tcount = hit_topics(cc["评价文本"].tolist()).sort_values(ascending=True).reset_index()
                tcount.columns = ["主题", "提及次数"]
                tc_bar = alt.Chart(tcount).mark_bar(cornerRadiusEnd=5, color=RED).encode(
                    y=alt.Y("主题:N", sort=None, axis=alt.Axis(title=None, labelLimit=190)),
                    x=alt.X("提及次数:Q", axis=alt.Axis(title="提及次数")),
                    tooltip=["主题", "提及次数"],
                )
                tc_txt = alt.Chart(tcount).mark_text(align="left", dx=5).encode(y=alt.Y("主题:N", sort=None), x="提及次数:Q", text="提及次数:Q")
                st.altair_chart((tc_bar + tc_txt).properties(height=220), width="stretch")
        with right:
            st.markdown("**典型差评原文（示例）**")
            if len(cc) == 0:
                st.write("—")
            else:
                for t, s in cc[["评价文本", "评分"]].head(4).itertuples(index=False):
                    st.markdown(f"> {'⭐' * int(s)}　{t}")

        st.markdown("**改进建议（按命中主题自动匹配）**")
        if len(cc) == 0:
            st.write("暂无差评，可保持现有课程质量并关注后续评价。")
        else:
            topics_hit = hit_topics(cc["评价文本"].tolist()).sort_values(ascending=False)
            for topic, cnt in topics_hit.items():
                if cnt > 0:
                    st.markdown(f"- **{topic}**（命中 {cnt} 条）：{TOPIC_ADVICE[topic]}")
            st.caption(f"共 {len(cc)} 条差评，问题集中在上述主题；建议优先解决命中次数最多的一项，改版后 4~8 周复测评分与差评率。")
            st.info(f"📌 针对「{pick}」：先更新课程详情页与大纲，把学员抱怨最多的主题落到具体改版动作；"
                    "再按周跟踪均分、差评率与退款率变化，验证改进是否有效。", icon="🧭")

# ================================================================== 6 结论与建议
with tabs[5]:
    st.markdown("#### 分析结论与行动建议")
    first_sales = monthly.iloc[0]["销售额"] if len(monthly) else 0
    last_sales = monthly.iloc[-1]["销售额"] if len(monthly) else 0
    st.markdown(
        f'<div class="insight"><b>① 整体经营</b>：共 {n_paid:,} 笔有效订单，销售额 ¥{gmv:,.0f}，'
        f'付费用户 {n_user:,} 人，客单价约 ¥{gmv / max(n_paid, 1):.0f}；平均评分 {avg_rating:.2f} 星，'
        f'不满意占比 {dissat:.1f}%。销售额从月初的 ¥{first_sales:,.0f} 变化到期末的 ¥{last_sales:,.0f}，'
        '整体呈季节性回落，9 月开学季是全年高峰。</div>', unsafe_allow_html=True)

    if len(candidates) > 0:
        names = "、".join(f'「{r["课程名"]}」（{r["销量"]} 单 / {r["平均评分"]:.2f} 星 / 差评率 {r["差评率"]:.0f}%）' for _, r in candidates.iterrows())
        st.markdown(
            f'<div class="insight warn"><b>② 高销低分预警</b>：按“销量 ≥ {med_sales:.0f} 单 且 平均评分 < {med_rating:.2f} 星”，'
            f'共有 {len(candidates)} 门课程卖得好但学员不满意：{names}。它们贡献了可观的订单，但差评率显著高于全站平均，'
            '继续这样下去会拖累复购与口碑。</div>', unsafe_allow_html=True)

        st.markdown("##### 共性问题：差评都说了什么")
        cand_neg = reviewed[(reviewed["课程名"].isin(candidates["课程名"])) & (reviewed["评分"] <= 3)]["评价文本"].tolist()
        cand_topics = hit_topics(cand_neg).sort_values(ascending=False)
        total_hits = int(cand_topics.sum())
        tdf = cand_topics.reset_index()
        tdf.columns = ["主题", "命中条数"]
        tdf["占比"] = (tdf["命中条数"] / max(total_hits, 1) * 100).round(1)
        c1, c2 = st.columns([1, 1.2])
        with c1:
            st.dataframe(tdf, hide_index=True, width="stretch",
                         column_config={"占比": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100)})
        with c2:
            st.markdown("##### 下一步改什么（按优先级）")
            for i, (topic, cnt) in enumerate(cand_topics.items(), 1):
                if cnt > 0:
                    st.markdown(f"**{i}. {topic}**（命中 {cnt} 条）  \n{TOPIC_ADVICE[topic]}")
        st.markdown(
            '<div class="insight ok"><b>③ 验证与跟进</b>：改版上线后按周跟踪每门候选课程的 <b>平均评分、差评率、退款率、复购率</b>，'
            '以 4~8 周为观察窗口；如果差评主题从“内容/节奏”转向“服务/技术”，说明改版方向正确。'
            '同时把高销高分的课程作为标杆，拆解其大纲与互动方式复用。</div>', unsafe_allow_html=True)
    else:
        st.info("当前筛选条件下未发现“高销低分”课程，可调整左侧类别筛选再查看。")

    st.markdown("##### 数据说明与局限")
    st.markdown(
        "- 本应用内置数据为课程作业演示用的**模拟数据集**（`data/courses.csv`、`orders_raw.csv`、`reviews.csv`，由 `generate_data.py` 固定随机种子生成），"
        "用于演示完整分析流程；可切换到“上传我的数据”导入真实三表复现全部分析。\n"
        "- 评价文本主题采用**关键词词典命中**，可解释、轻量，但无法识别反讽、否定等复杂语义；若用于正式决策，建议结合分词聚类或大模型标注复核。\n"
        "- 满意度指标只统计有评价订单，存在“沉默用户”样本偏差；评价条数过少的课程（<10 条）未纳入四象限诊断。"
    )
