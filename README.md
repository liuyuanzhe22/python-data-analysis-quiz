# Python 数据分析 · 在线自测系统

基于 **Streamlit** 构建的课程自测 Web 应用，题库与参考答案来自《Python 数据分析》课程自测卷，覆盖 pandas 数据处理、缺失值清洗、分组聚合、数据可视化、网络爬虫、正则表达式、jieba 分词与 SnowNLP 情感分析。

## 功能

- **5 大题型 · 28 题**：单项选择（10）、填空（10）、简答（4）、编程（3）、设计（1）
- **即时自动评分**：单选、填空、编程题运行结果自动批改（支持全半角、大小写、空格归一化）
- **参考答案对照**：简答、编程理由、设计题提供完整参考思路，对照要点自评
- **成绩报告**：总分与评级、各板块得分柱状图、知识点正确率条形图、错题回顾与解析、学习建议
- **成绩单导出**：一键下载 `.txt` 成绩单（含姓名、学号、各板块得分与错题）

## 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

浏览器打开 <http://localhost:8501>。

## 项目结构

```
.
├── app.py              # Streamlit 页面与交互逻辑
├── question_bank.py    # 题库、答案判定规则与参考解析
├── requirements.txt    # 依赖清单
└── README.md
```

## 部署到 Streamlit Community Cloud

1. 将本仓库推送到 GitHub（Public）。
2. 打开 <https://share.streamlit.io>，用 GitHub 账号登录并授权。
3. 点击 **Create app** → 选择 **Deploy a public app from GitHub**：
   - Repository：`<你的用户名>/<仓库名>`
   - Branch：`main`
   - Main file path：`app.py`
4. 点击 **Deploy!**，等待 1~2 分钟构建完成，得到 `https://<app-name>.streamlit.app` 域名。
5. 在 **App settings → General → Custom subdomain** 可自定义二级域名。
