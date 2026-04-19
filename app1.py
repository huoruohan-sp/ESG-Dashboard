import streamlit as st
import pandas as pd
import plotly.express as px
import os
import jieba
import re
from wordcloud import WordCloud
import matplotlib.pyplot as plt

# --- 1. 核心视觉架构 ---
st.set_page_config(page_title="ESG 全景数据看板", layout="wide", page_icon="🌲")

# 深度定制 CSS：移除多余边框，优化字体层级
st.markdown("""
    <style>
    .main { background-color: #f8fafc; font-family: 'Inter', sans-serif; }
    .stMetric { border-radius: 8px; background: #ffffff; box-shadow: 0 1px 3px rgba(0,0,0,0.1); border-left: 5px solid #10b981; }
    div[data-testid="stMetricValue"] { font-size: 24px; font-weight: 700; color: #1e293b; }
    .stTabs [data-baseweb="tab-list"] { background-color: transparent; }
    .stTabs [data-baseweb="tab"] { font-weight: 600; color: #64748b; }
    .stTabs [aria-selected="true"] { color: #10b981 !important; border-bottom-color: #10b981 !important; }
    </style>
    """, unsafe_allow_html=True)

# --- 2. 逻辑层：数据与路径 ---
HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "ESG报告.xlsx")
FONT_PATH = os.path.join(HERE, "simhei.ttf")


@st.cache_data
def load_data():
    if not os.path.exists(DATA_PATH): return None
    df = pd.read_excel(DATA_PATH)
    df['发布日期'] = pd.to_datetime(df['发布日期'], errors='coerce')
    # 动态年份提取
    df['年份'] = df['报告名称'].str.extract(r'(20\d{2})').fillna(df['发布日期'].dt.year).fillna(2010).astype(int)

    def get_type(t):
        t = str(t).upper()
        if 'ESG' in t: return 'ESG报告'
        if '环境' in t: return '环境表现报告'
        return '社会责任(CSR)'

    df['分类'] = df['报告名称'].apply(get_type)
    return df


def clean_tags(texts):
    stops = {'年度', '报告', '公司', '企业', '发布', '披露', '进行', '履行', '社会', '责任'}
    combined = "".join(re.findall(r'[\u4e00-\u9fa5]+', "".join(texts.astype(str))))
    return " ".join([w for w in jieba.cut(combined) if len(w) > 1 and w not in stops])


# --- 3. 页面渲染 ---
def main():
    df = load_data()
    if df is None:
        st.error("数据源缺失，请核查 'ESG报告.xlsx'。")
        return

    # 侧边栏：极简交互
    st.sidebar.title("🎛️ 筛选矩阵")
    y_range = st.sidebar.slider("分析周期", 2010, 2025, (2010, 2025))

    # 历史节点（仅显示在对应周期内）
    st.sidebar.markdown("---")
    events = {2016: "绿色金融体系指引", 2020: "双碳愿景确立", 2024: "披露指引全面落地"}
    for yr, ev in events.items():
        if y_range[0] <= yr <= y_range[1]:
            st.sidebar.caption(f"📅 **{yr}** | {ev}")

    f_df = df[(df['年份'] >= y_range[0]) & (df['年份'] <= y_range[1])]

    # 标题区：去表情包化，更简洁
    st.title("中国上市公司 ESG 披露基准看板")
    st.text(f"分析样本：{len(f_df['公司名称'].unique())} 家公司 | 数据量：{len(f_df)} 份记录")

    # 核心指标卡
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("监测主体数量", len(f_df['公司名称'].unique()))
    m2.metric("累计收录档案", len(f_df))
    m3.metric("ESG 体系覆盖率", f"{len(f_df[f_df['分类'] == 'ESG报告']) / len(f_df) * 100:.1f}%")
    m4.metric("披露年复合增长", f"{(len(f_df) / (y_range[1] - y_range[0] + 1)):.1f} 份/年")

    st.markdown("---")

    # 功能分区
    t1, t2, t3 = st.tabs(["📉 时序动态分析", "☁️ 关键议题权重", "📋 检索矩阵"])

    with t1:
        l, r = st.columns(2)
        with l:
            st.markdown("#### 发布频次增长曲线")
            trend = f_df.groupby('年份').size().reset_index(name='Volume')
            st.plotly_chart(
                px.area(trend, x='年份', y='Volume', color_discrete_sequence=['#10b981'], template="simple_white"),
                use_container_width=True)
        with r:
            st.markdown("#### 披露范式迁移")
            type_trend = f_df.groupby(['年份', '分类']).size().reset_index(name='Counts')
            st.plotly_chart(px.bar(type_trend, x='年份', y='Counts', color='分类',
                                   color_discrete_map={'ESG报告': '#064e3b', '环境表现报告': '#34d399',
                                                       '社会责任(CSR)': '#d1fae5'}), use_container_width=True)

    with t2:
        st.markdown("#### 核心议题分布热度")
        tags = clean_tags(f_df['报告名称'])
        if tags and os.path.exists(FONT_PATH):
            wc = WordCloud(font_path=FONT_PATH, background_color="#f8fafc", width=1200, height=500,
                           colormap="Greens").generate(tags)
            fig, ax = plt.subplots(figsize=(10, 4))
            ax.imshow(wc, interpolation="bilinear")
            ax.axis('off')
            st.pyplot(fig)
        else:
            st.warning("暂无词频数据或字体缺失。")

    with t3:
        st.markdown("#### 披露先锋企业排行 (Top 10)")
        rank = f_df.groupby('公司名称').size().reset_index(name='Total').sort_values('Total', ascending=False).head(10)
        st.plotly_chart(
            px.bar(rank, x='Total', y='公司名称', orientation='h', color='Total', color_continuous_scale='Greens'),
            use_container_width=True)

        st.markdown("---")
        st.markdown("#### 全量档案索引")
        st.dataframe(f_df[['年份', '公司名称', '报告名称', '分类', 'PDF链接']],
                     column_config={"PDF链接": st.column_config.LinkColumn("下载链接")}, use_container_width=True,
                     hide_index=True)


if __name__ == "__main__":
    main()