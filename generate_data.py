# -*- coding: utf-8 -*-
"""生成「在线教育课程销售与学员满意度」演示数据（2026 秋季学期）。

输出到 data/ 目录：
- courses.csv      课程表（课程ID、课程名、类别、定价、上架时间）
- orders_raw.csv   订单原始表（含重复、缺失、格式不统一等脏数据）
- reviews.csv      评价表（订单号、评分、评价文本、评价时间）

数据为课程作业演示用模拟数据，固定随机种子，可复现。
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(20261222)
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- 课程表
courses = [
    ("C001", "数据分析入门：Excel 到 Python", "数据分析", 99, "2025-03-10", 0.09, 4.5, None),
    ("C002", "pandas 数据处理实战", "数据分析", 199, "2025-06-15", 0.08, 4.4, None),
    ("C003", "Python 爬虫实战", "编程开发", 159, "2026-08-20", 0.14, 3.1, "crawler"),
    ("C004", "SQL 数据分析进阶", "数据分析", 169, "2025-09-01", 0.06, 4.3, None),
    ("C005", "数据可视化与图表表达", "数据分析", 129, "2026-07-01", 0.05, 4.4, None),
    ("C006", "机器学习入门", "人工智能", 299, "2025-11-11", 0.06, 4.0, None),
    ("C007", "深度学习实战", "人工智能", 399, "2026-03-05", 0.04, 4.2, None),
    ("C008", "短视频剪辑速成", "设计创作", 89, "2026-08-25", 0.11, 3.1, "video"),
    ("C009", "UI 设计基础", "设计创作", 149, "2025-05-20", 0.04, 4.1, None),
    ("C010", "PPT 商务演示进阶", "职场技能", 79, "2024-12-01", 0.05, 4.2, None),
    ("C011", "职场 Excel 高效办公", "职场技能", 69, "2025-02-18", 0.08, 4.1, None),
    ("C012", "考研英语词汇精讲", "语言学习", 199, "2025-08-01", 0.05, 4.3, None),
    ("C013", "日语零基础入门", "语言学习", 159, "2026-02-14", 0.04, 3.9, None),
    ("C014", "产品经理方法论", "职场技能", 179, "2026-04-10", 0.04, 4.0, None),
    ("C015", "新媒体运营实战", "职场技能", 99, "2026-08-28", 0.09, 3.0, "media"),
    ("C016", "摄影后期修图", "设计创作", 119, "2025-10-08", 0.03, 4.2, None),
    ("C017", "Java 后端开发", "编程开发", 329, "2025-07-07", 0.03, 4.1, None),
    ("C018", "前端开发实战", "编程开发", 249, "2026-05-12", 0.03, 3.8, None),
    ("C019", "商业数据分析案例", "数据分析", 259, "2026-09-01", 0.04, 4.6, None),
    ("C020", "时间管理与效率提升", "职场技能", 49, "2025-04-22", 0.03, 4.0, None),
]
courses_df = pd.DataFrame(
    [c[:5] for c in courses], columns=["课程ID", "课程名", "类别", "定价", "上架时间"]
)

# ---------------------------------------------------------------- 订单表
price_map = {c[0]: c[3] for c in courses}
weight_map = {c[0]: c[5] for c in courses}
bias_map = {c[0]: c[6] for c in courses}
theme_map = {c[0]: c[7] for c in courses}

N_ORDERS = 1800
# 日期：9 月开学季最旺，往后逐月回落
days = pd.date_range("2026-09-01", "2026-12-20", freq="D")
month_weight = {9: 1.15, 10: 1.0, 11: 0.92, 12: 0.78}
day_w = np.array([month_weight[d.month] for d in days])
day_w = day_w / day_w.sum()
chosen_days = rng.choice(len(days), size=N_ORDERS, p=day_w)
times = [
    days[i] + pd.Timedelta(hours=int(rng.integers(8, 24)), minutes=int(rng.integers(0, 60)))
    for i in chosen_days
]
course_ids = list(weight_map.keys())
w = np.array(list(weight_map.values()))
w = w / w.sum()
chosen_courses = rng.choice(course_ids, size=N_ORDERS, p=w)
users = [f"U{rng.integers(1, 1300):05d}" for _ in range(N_ORDERS)]
order_nos = [f"O{100001 + i}" for i in range(N_ORDERS)]

status = rng.choice(["已支付", "已取消", "已退款"], size=N_ORDERS, p=[0.86, 0.08, 0.06])
disc = rng.choice([0.7, 0.8, 0.85, 0.9, 1.0], size=N_ORDERS, p=[0.05, 0.15, 0.2, 0.25, 0.35])
amounts = [int(round(price_map[c] * d)) for c, d in zip(chosen_courses, disc)]

orders = pd.DataFrame({
    "订单号": order_nos,
    "用户ID": users,
    "课程ID": chosen_courses,
    "下单时间": [t.strftime("%Y-%m-%d %H:%M") for t in times],
    "实付金额": amounts,
    "支付状态": status,
})
orders = orders.sort_values("下单时间").reset_index(drop=True)
orders["订单号"] = [f"O{100001 + i}" for i in range(len(orders))]

# ---- 评价表：仅已支付订单可能产生评价
review_prob = {c: (0.82 if bias_map[c] < 3.5 else 0.60) for c in course_ids}
tpl_low = {
    "crawler": [
        "爬虫案例太旧了，很多网站结构都变了，跟着敲跑不通。",
        "说是实战其实大部分在念 PPT，与宣传不符。",
        "反爬部分讲得太浅，遇到验证码就没辙了，干货太少。",
        "课程内容和标题差距比较大，案例也没有更新。",
    ],
    "video": [
        "视频经常卡顿，加载很慢，看得很着急。",
        "和宣传不符，剪辑内容太基础，干货太少。",
        "素材下载不了，找客服回复很慢。",
        "节奏太快，基础操作一带而过，跟不上。",
    ],
    "media": [
        "内容比较水，干货太少，很多是网上能搜到的。",
        "作业太多而且没人批改，答疑很慢，群里问问题没人回。",
        "节奏太快跟不上，案例也没有更新。",
        "与宣传不符，说是实战其实没什么项目。",
    ],
}
tpl_pos = [
    "老师讲得很清楚，例子也很实用，学完就能上手。",
    "课程内容充实，节奏适中，适合零基础学习。",
    "案例贴近实际工作，收获很大，推荐！",
    "答疑很耐心，作业批改及时，体验不错。",
    "物超所值，已经推荐给同事了。",
    "知识点讲解细致，配套资料也很齐全。",
    "更新及时，内容跟得上现在的行业需求。",
]
tpl_mid = [
    "内容还行，但有些地方讲得比较快，需要自己反复看。",
    "整体中规中矩，案例有点少，希望能多些实战项目。",
    "部分章节和预期有差距，其他还可以。",
    "价格不算便宜，内容质量一般，看个人需求。",
]
tpl_neg = [
    "节奏有点快，有几个地方没听懂，希望能补充讲解。",
    "案例有点少，理论讲得多，实战项目不够。",
    "音质一般，部分章节听不太清楚。",
    "内容还可以，但没有预期那么好，性价比一般。",
    "作业没人批改，学完不知道自己对不对。",
]

reviews = []
paid_orders = orders[orders["支付状态"] == "已支付"]
for _, row in paid_orders.iterrows():
    c = row["课程ID"]
    if rng.random() > review_prob[c]:
        continue
    bias = bias_map[c]
    rating = int(np.clip(round(rng.normal(bias, 0.85)), 1, 5))
    theme = theme_map[c]
    if rating >= 4:
        text = tpl_pos[int(rng.integers(0, len(tpl_pos)))]
    elif rating == 3:
        text = tpl_mid[int(rng.integers(0, len(tpl_mid)))] if theme is None or rng.random() < 0.6 \
            else tpl_low[theme][int(rng.integers(0, len(tpl_low[theme])))]
    else:
        text = tpl_low[theme][int(rng.integers(0, len(tpl_low[theme])))] if theme \
            else tpl_neg[int(rng.integers(0, len(tpl_neg)))]
    rtime = pd.to_datetime(row["下单时间"]) + pd.Timedelta(days=int(rng.integers(1, 12)),
                                                          hours=int(rng.integers(0, 24)))
    reviews.append({
        "订单号": row["订单号"],
        "评分": rating,
        "评价文本": text,
        "评价时间": rtime.strftime("%Y-%m-%d %H:%M"),
    })
reviews_df = pd.DataFrame(reviews)

# ---- 脏数据注入（供数据清洗环节演示）
dirty = orders.copy()
dirty["实付金额"] = dirty["实付金额"].astype(object)  # 允许混入文本，模拟格式不统一
# 1) 重复订单 15 条
dup = dirty.sample(15, random_state=7)
dirty = pd.concat([dirty, dup], ignore_index=True)
# 2) 实付金额缺失 12 条、字符串格式 10 条（含 ¥ 与千分位）、首尾空格 6 条
paid_idx = dirty.index[dirty["支付状态"] == "已支付"].to_list()
pick = rng.choice(paid_idx, size=28, replace=False)
for i in pick[:12]:
    dirty.loc[i, "实付金额"] = np.nan
for i in pick[12:22]:
    v = dirty.loc[i, "实付金额"]
    dirty.loc[i, "实付金额"] = f"¥{int(v):,}"
for i in pick[22:28]:
    dirty.loc[i, "实付金额"] = f" {int(dirty.loc[i, '实付金额'])} "
# 3) 下单时间格式不统一 10 条（斜杠格式）
dirty["下单时间"] = dirty["下单时间"].astype(object)
t_idx = rng.choice(dirty.index.to_list(), size=10, replace=False)
for i in t_idx:
    t = pd.to_datetime(dirty.loc[i, "下单时间"])
    dirty.loc[i, "下单时间"] = t.strftime("%Y/%m/%d %H:%M")
# 4) 支付状态带空格 5 条
s_idx = rng.choice(dirty.index.to_list(), size=5, replace=False)
for i in s_idx:
    if dirty.loc[i, "支付状态"] == "已支付":
        dirty.loc[i, "支付状态"] = " 已支付 "
dirty = dirty.sample(frac=1, random_state=99).reset_index(drop=True)

# 评价表脏数据：4 条重复、5 条空文本、3 条评分缺失
r_dirty = reviews_df.copy()
r_dirty = pd.concat([r_dirty, r_dirty.sample(4, random_state=5)], ignore_index=True)
r_dirty["评价文本"] = r_dirty["评价文本"].astype(object)
for i in rng.choice(r_dirty.index.to_list(), size=5, replace=False):
    r_dirty.loc[i, "评价文本"] = "   "
r_dirty["评分"] = r_dirty["评分"].astype(object)
for i in rng.choice(r_dirty.index.to_list(), size=3, replace=False):
    r_dirty.loc[i, "评分"] = None
r_dirty = r_dirty.sample(frac=1, random_state=11).reset_index(drop=True)

courses_df.to_csv(OUT / "courses.csv", index=False, encoding="utf-8-sig")
dirty.to_csv(OUT / "orders_raw.csv", index=False, encoding="utf-8-sig")
r_dirty.to_csv(OUT / "reviews.csv", index=False, encoding="utf-8-sig")

print("courses:", courses_df.shape, "| orders_raw:", dirty.shape, "| reviews:", r_dirty.shape)
print("paid rows:", int((dirty["支付状态"].astype(str).str.strip() == "已支付").sum()))
