# -*- coding: utf-8 -*-
"""Python 数据分析 · 在线自测系统（Streamlit 版）。

功能：五大题型在线作答 → 交卷自动评分（客观题）+ 参考答案对照（主观题自评）
→ 成绩报告（板块得分、知识点正确率、错题回顾、复习建议）。
"""
from collections import defaultdict

import altair as alt
import pandas as pd
import streamlit as st

import question_bank as qb

st.set_page_config(
    page_title="Python 数据分析 · 在线自测",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------ 样式
CSS = """
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1180px;}
.hero {
    background: linear-gradient(120deg, #0f2a5c 0%, #1d4ed8 55%, #0ea5e9 100%);
    border-radius: 18px; padding: 28px 32px; color: #fff; margin-bottom: 18px;
    box-shadow: 0 10px 30px rgba(15, 42, 92, .25);
}
.hero h1 {font-size: 1.9rem; margin: 0 0 6px 0; font-weight: 700; letter-spacing: .5px;}
.hero p {margin: 0; opacity: .88; font-size: .96rem;}
.chips {margin-top: 14px;}
.chip {
    display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.28);
    border-radius: 999px; padding: 4px 12px; margin-right: 8px; font-size: .82rem;
}
.qtags {display: inline-block; background: #eef4ff; color: #1d4ed8; border-radius: 6px;
    padding: 1px 8px; font-size: .76rem; margin-left: 6px; vertical-align: middle;}
.result-card {
    background: #f0f7ff; border: 1px solid #bfdbfe; border-left: 6px solid #2563eb;
    border-radius: 12px; padding: 14px 20px; margin-bottom: 14px;
}
.result-card b {font-size: 1.3rem; color: #1d4ed8;}
div[data-testid="stExpander"] details {border-radius: 10px;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

PG_TAG = {1: "pandas 运算", 2: "缺失值处理", 3: "词频统计"}
SHORT_LABELS = ["完全答出要点（5 分）", "答出一部分（3 分）", "没有思路（0 分）"]
SHORT_POINTS = [5, 3, 0]
SELF_LABELS = ["完全正确（4 分）", "部分正确（2 分）", "未答出（0 分）"]
SELF_POINTS = [4, 2, 0]


# ------------------------------------------------------------------ 状态
def reset_all():
    """清空答题记录。"""
    for k in list(st.session_state.keys()):
        if k.startswith(("sc_", "fb_", "pg", "ev_", "sh_")):
            del st.session_state[k]
    st.session_state["submitted"] = False


st.session_state.setdefault("submitted", False)

# ------------------------------------------------------------------ 计分
def score_all():
    """根据当前作答计算各板块得分、错题、知识点正确率与客观题得分。"""
    sec = {"single": 0, "fill": 0, "short": 0, "program": 0, "design": 0}
    wrong, tags = [], defaultdict(lambda: [0, 0])
    auto = 0  # 系统自动批改：单选 + 填空 + 编程输出 + 编程题 1 的理由选择

    # 单选题
    for q in qb.SINGLE_CHOICE:
        val = st.session_state.get(f"sc_{q['id']}")
        got = 1 if val and val[0] == q["answer"] else 0
        if val and not got:
            right_text = dict((l, t) for t, l in q["options"])[q["answer"]]
            wrong.append({"sec": "单项选择题", "tag": q["tag"], "q": q["stem"], "your": val,
                          "right": f"{q['answer']}. {right_text}", "exp": q["explain"]})
        sec["single"] += got
        auto += got
        tags[q["tag"]][0] += got
        tags[q["tag"]][1] += 1

    # 填空题
    for q in qb.FILL_BLANKS:
        val = st.session_state.get(f"fb_{q['id']}", "")
        got = 2 if val and q["accept"](val) else 0
        if val and not got:
            wrong.append({"sec": "填空题", "tag": q["tag"], "q": q["stem"], "your": val,
                          "right": q["answer"], "exp": q["explain"]})
        sec["fill"] += got
        auto += got
        tags[q["tag"]][0] += got // 2
        tags[q["tag"]][1] += 1

    # 编程题：输出空每空 2 分自动批改；理由部分 4 分（自动或自评）
    for p in qb.PROGRAMS:
        for b in p["blanks"]:
            val = st.session_state.get(b["key"], "")
            got = 2 if val and b["accept"](val) else 0
            if val and not got:
                wrong.append({"sec": f"编程题 {p['id']}", "tag": PG_TAG[p["id"]],
                              "q": p["title"] + " · " + b["label"], "your": val,
                              "right": b["answer"], "exp": p["explain"]})
            sec["program"] += got
            auto += got
            tags[PG_TAG[p["id"]]][0] += got // 2
            tags[PG_TAG[p["id"]]][1] += 1

        r = p["reasoning"]
        if r.get("self_eval"):
            val = st.session_state.get(f"pg{p['id']}_se")
            sec["program"] += SELF_POINTS[SELF_LABELS.index(val)] if val in SELF_LABELS else 0
        else:
            val = st.session_state.get(f"pg{p['id']}_rs")
            got = 4 if val == r["options"][r["answer_index"]] else 0
            sec["program"] += got
            auto += got

    # 简答题（自评）
    for q in qb.SHORT_ANSWERS:
        val = st.session_state.get(f"ev_sh_{q['id']}")
        sec["short"] += SHORT_POINTS[SHORT_LABELS.index(val)] if val in SHORT_LABELS else 0

    # 设计题（自评）
    design_map = dict(qb.DESIGN["eval_options"])
    val = st.session_state.get("ev_design")
    sec["design"] += design_map.get(val, 0)

    return sec, wrong, tags, auto


# ------------------------------------------------------------------ 侧边栏
with st.sidebar:
    st.markdown("### 👤 考生信息")
    st.text_input("姓名（选填）", key="stu_name", placeholder="如：张三")
    st.text_input("学号（选填）", key="stu_id", placeholder="如：20260001")

    st.markdown("### 📊 答题进度")
    done = sum(1 for q in qb.SINGLE_CHOICE if st.session_state.get(f"sc_{q['id']}"))
    done += sum(1 for q in qb.FILL_BLANKS if str(st.session_state.get(f"fb_{q['id']}", "")).strip())
    done += sum(1 for p in qb.PROGRAMS for b in p["blanks"] if str(st.session_state.get(b["key"], "")).strip())
    total_items = len(qb.SINGLE_CHOICE) + len(qb.FILL_BLANKS) + sum(len(p["blanks"]) for p in qb.PROGRAMS)
    st.progress(done / total_items, text=f"客观题已作答 {done} / {total_items}")

    st.markdown("### 📝 试卷结构")
    st.caption("**单项选择题** 10 题 × 1 分 = 10 分  \n**填空题** 10 题 × 2 分 = 20 分  \n**简答题** 4 题 × 5 分 = 20 分  \n**编程题** 3 题 × 10 分 = 30 分  \n**设计题** 1 题 × 20 分 = 20 分  \n合计 **100 分**")

    st.divider()
    if st.button("🚀 交卷并评分", type="primary", width="stretch"):
        st.session_state["submitted"] = True
        st.rerun()
    if st.button("↺ 重新作答", width="stretch"):
        reset_all()
        st.rerun()
    st.caption("客观题由系统自动批改；简答、编程理由与设计题对照参考答案自评。")

# ------------------------------------------------------------------ 头部
st.markdown(
    """
<div class="hero">
  <h1>Python 数据分析 · 在线自测</h1>
  <p>覆盖 pandas 数据处理、缺失值清洗、分组聚合、可视化、爬虫、正则与文本情感分析</p>
  <div class="chips">
    <span class="chip">满分 100 分</span>
    <span class="chip">5 大题型 · 28 题</span>
    <span class="chip">即时评分</span>
    <span class="chip">错题诊断</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

# 已交卷时顶部显示成绩摘要
if st.session_state["submitted"]:
    s, _, _, auto = score_all()
    total = sum(s.values())
    st.markdown(
        f'<div class="result-card">本次自测得分 <b>{total}</b> / 100 分'
        f'（客观题自动评分 {auto} 分 · 主观题自评 {total - auto} 分），详细分析见「📈 成绩报告」标签页。</div>',
        unsafe_allow_html=True,
    )

tabs = st.tabs(["一、单项选择题", "二、填空题", "三、简答题", "四、编程题", "五、设计题", "📈 成绩报告"])

# ------------------------------------------------------------------ 一、单选
with tabs[0]:
    st.caption("每题 1 分，共 10 分。选出唯一正确的一项。")
    for q in qb.SINGLE_CHOICE:
        with st.container(border=True):
            st.markdown(f"**{q['id']}.** {q['stem']} <span class='qtags'>{q['tag']}</span>", unsafe_allow_html=True)
            if q["code"]:
                st.code(q["code"], language="python")
            opts = [f"{letter}. {text}" for text, letter in q["options"]]
            st.radio("答案", opts, key=f"sc_{q['id']}", index=None, label_visibility="collapsed")
            if st.session_state["submitted"]:
                picked = st.session_state.get(f"sc_{q['id']}")
                if picked and picked[0] == q["answer"]:
                    st.success(f"回答正确！正确答案：{q['answer']}")
                else:
                    st.error(f"回答错误，正确答案：{q['answer']}")
                st.caption("解析：" + q["explain"])

# ------------------------------------------------------------------ 二、填空
with tabs[1]:
    st.caption("每空 2 分，共 20 分。答案不区分大小写与空格。")
    for q in qb.FILL_BLANKS:
        with st.container(border=True):
            st.markdown(f"**{q['id']}.** {q['stem'].replace(chr(10), '  \n')} <span class='qtags'>{q['tag']}</span>", unsafe_allow_html=True)
            st.text_input("填写答案", key=f"fb_{q['id']}", placeholder="在此输入答案…", label_visibility="collapsed")
            if st.session_state["submitted"]:
                val = st.session_state.get(f"fb_{q['id']}", "")
                if val and q["accept"](val):
                    st.success(f"回答正确！参考答案：{q['answer']}")
                else:
                    st.error(f"回答错误，参考答案：{q['answer']}　你的答案：{val or '（未作答）'}")
                st.caption("解析：" + q["explain"])

# ------------------------------------------------------------------ 三、简答
with tabs[2]:
    st.caption("每题 5 分，共 20 分。先自己作答，再展开参考答案对照要点自评。")
    for q in qb.SHORT_ANSWERS:
        with st.container(border=True):
            st.markdown(f"**{q['id']}.** {q['stem']}")
            st.text_area("我的作答（草稿，不计分）", key=f"sh_{q['id']}", height=110, placeholder="写下你的要点…")
            with st.expander("📖 查看参考答案与评分要点"):
                st.markdown(q["reference"])
            st.radio("对照参考答案自评", SHORT_LABELS, key=f"ev_sh_{q['id']}", index=None, horizontal=True)

# ------------------------------------------------------------------ 四、编程
with tabs[3]:
    st.caption("每题 10 分，共 30 分。阅读代码写出运行结果：每空 2 分自动批改，理由部分 4 分。")
    for p in qb.PROGRAMS:
        with st.container(border=True):
            st.markdown(f"**编程题 {p['id']}｜{p['title']}** <span class='qtags'>{PG_TAG[p['id']]}</span>", unsafe_allow_html=True)
            st.code(p["code"], language="python")
            cols = st.columns(len(p["blanks"]))
            for col, b in zip(cols, p["blanks"]):
                with col:
                    st.text_input(b["label"], key=b["key"], placeholder="输出结果…")
            if st.session_state["submitted"]:
                for b in p["blanks"]:
                    val = st.session_state.get(b["key"], "")
                    ok = bool(val) and b["accept"](val)
                    st.markdown(
                        ("✅ " if ok else "❌ ") + f"**{b['label']}**：参考答案 `{b['answer']}`"
                        + ("" if ok else f"　你的答案：`{val or '未作答'}`")
                    )
                st.caption("解析：" + p["explain"])

            r = p["reasoning"]
            st.markdown(f"**{r['question']}**")
            if r.get("self_eval"):
                with st.expander("📖 查看参考要点"):
                    st.markdown(r["reference"])
                st.radio("对照参考要点自评", SELF_LABELS, key=f"pg{p['id']}_se", index=None, horizontal=True)
            else:
                st.radio("选择你的判断", r["options"], key=f"pg{p['id']}_rs", index=None, horizontal=True)
                if st.session_state["submitted"]:
                    ok = st.session_state.get(f"pg{p['id']}_rs") == r["options"][r["answer_index"]]
                    if ok:
                        st.success("判断正确！")
                    else:
                        st.error("判断错误，正确答案：" + r["options"][r["answer_index"]])
                    st.caption("解析：" + r["reference"])

# ------------------------------------------------------------------ 五、设计
with tabs[4]:
    st.caption("共 20 分。只写分析方案与文字说明，不要求写代码；四小问对照参考思路自评。")
    st.markdown("### 设计题：高销量低满意度课程分析")
    st.markdown(qb.DESIGN["stem"])
    for i, part in enumerate(qb.DESIGN["parts"], 1):
        with st.container(border=True):
            st.markdown(f"**{part['title']}**　（{part['points']} 分）")
            st.text_area("我的作答要点（草稿）", key=f"sh_design_{i}", height=100, placeholder="列出你的分析框架…")
            with st.expander("📖 查看参考思路"):
                st.markdown(part["reference"])
    st.markdown("**自评等级**（对照四问参考思路，选择与你作答最接近的一档）")
    st.radio("自评等级", [x[0] for x in qb.DESIGN["eval_options"]], key="ev_design", index=None, horizontal=True)

# ------------------------------------------------------------------ 六、报告
with tabs[5]:
    if not st.session_state["submitted"]:
        st.info("💡 完成作答后，点击左侧「🚀 交卷并评分」，这里会生成你的成绩报告。")
    else:
        sec, wrong, tags, _auto = score_all()
        total = sum(sec.values())
        full = qb.SECTION_FULL
        names = {"single": "单项选择题", "fill": "填空题", "short": "简答题", "program": "编程题", "design": "设计题"}

        # 成绩概览
        grade = ("优秀 🏆" if total >= 90 else "良好 👍" if total >= 75 else "及格 ✅" if total >= 60 else "需要加强 💪")
        name = st.session_state.get("stu_name") or "同学"
        st.markdown(f"### {name}，你的自测成绩单")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("总分", f"{total} / 100")
        c2.metric("得分率", f"{total}%")
        c3.metric("评级", grade)
        c4.metric("客观题错题", f"{len(wrong)} 题")

        # 板块得分图
        df_sec = pd.DataFrame({
            "板块": [names[k] for k in sec],
            "得分": [sec[k] for k in sec],
            "满分": [full[k] for k in sec],
        })
        base = alt.Chart(df_sec).encode(x=alt.X("板块", sort=None, axis=alt.Axis(labelAngle=0)))
        bar = base.mark_bar(size=46, color="#2563eb", cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(y=alt.Y("得分", scale=alt.Scale(domain=[0, max(full.values()) + 4])))
        cap = base.mark_rule(color="#f59e0b", strokeWidth=2, strokeDash=[6, 4]).encode(y="满分")
        text = base.mark_text(dy=-8, color="#1e3a8a").encode(y="得分", text="得分")
        st.markdown("#### 各板块得分（橙色虚线为满分线）")
        st.altair_chart((bar + cap + text).properties(height=300), width="stretch")

        # 知识点正确率
        df_tag = pd.DataFrame([
            {"知识点": t, "正确率": round(v[0] / v[1] * 100) if v[1] else 0, "题量": v[1]}
            for t, v in tags.items()
        ]).sort_values("正确率")
        chart_tag = alt.Chart(df_tag).mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("正确率:Q", scale=alt.Scale(domain=[0, 100]), title="正确率 (%)"),
            y=alt.Y("知识点:N", sort="ascending", title=None),
            color=alt.Color("正确率:Q", scale=alt.Scale(scheme="blues"), legend=None),
            tooltip=["知识点", "正确率", "题量"],
        ).properties(height=max(260, 28 * len(df_tag)))
        st.markdown("#### 知识点正确率")
        st.altair_chart(chart_tag, width="stretch")

        # 错题回顾
        st.markdown("#### 错题回顾")
        if not wrong:
            st.success("客观题全部答对，太棒了！主观题可继续对照参考答案查漏补缺。", icon="🎉")
        else:
            for w in wrong:
                with st.expander(f"【{w['sec']} · {w['tag']}】{w['q'][:42]}…"):
                    st.markdown(f"- **你的答案**：{w['your']}\n- **正确答案**：`{w['right']}`\n- **解析**：{w['exp']}")

        # 复习建议
        st.markdown("#### 学习建议")
        advice = []
        weak_sec = [names[k] for k in sec if sec[k] / full[k] < 0.6]
        if weak_sec:
            advice.append(f"板块层面：**{'、'.join(weak_sec)}** 得分率不足 60%，建议回看对应课堂笔记后重新作答。")
        weak_tags = [t for t, v in sorted(tags.items(), key=lambda x: x[1][0] / x[1][1]) if v[1] and v[0] / v[1] < 0.6]
        if weak_tags:
            advice.append(f"知识点层面：**{'、'.join(weak_tags)}** 掌握偏弱，可重点复习相关代码写法（如 loc/iloc 区别、缺失值处理、分组聚合）。")
        if not advice:
            advice.append("整体掌握扎实，可以尝试在真实数据集上复现本卷的清洗、分组与词频统计流程，进一步巩固。")
        advice.append("主观题建议对照参考答案补全要点：清洗类问题按“问题—后果—处理”三步写，方案类问题按“指标—图表—建议—验证”四步写。")
        for a in advice:
            st.markdown("- " + a)

        # 导出成绩单
        lines = [f"Python 数据分析自测成绩单", f"姓名：{st.session_state.get('stu_name') or '—'}　学号：{st.session_state.get('stu_id') or '—'}",
                 f"总分：{total} / 100（{grade}）", "", "各板块得分："]
        lines += [f"- {names[k]}：{sec[k]} / {full[k]}" for k in sec]
        lines += ["", "错题："]
        lines += [f"- [{w['sec']}·{w['tag']}] {w['q'][:50]}｜你的答案：{w['your']}｜正确答案：{w['right']}" for w in wrong] or ["- 无"]
        st.download_button("⬇️ 导出成绩单 (.txt)", "\n".join(lines).encode("utf-8"), file_name="自测成绩单.txt", mime="text/plain")
