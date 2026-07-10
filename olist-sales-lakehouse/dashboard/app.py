"""
==============================================================
OLIST SALES DASHBOARD — Interactive Analytics
==============================================================
Streamlit + Plotly dashboard phân tích dữ liệu bán hàng
từ Brazilian E-Commerce (Olist) dataset.

7 Tabs:
  📊 Overview — KPIs + Monthly Revenue
  🛒 Categories — Product Category Performance
  🗺️ Regions — Geographic Analysis by State
  💳 Payments — Payment Methods Distribution
  🚚 Delivery — Delivery Performance
  ⏰ Patterns — Hourly & Weekly Order Trends
  ⭐ Reviews — Customer Satisfaction
==============================================================
"""

import os
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from sqlalchemy import create_engine

# ============================================================
# PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="Olist Sales Dashboard",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# CUSTOM CSS — Premium dark theme
# ============================================================
st.markdown("""
<style>
    /* Main background */
    .stApp {
        background: linear-gradient(135deg, #0f0c29 0%, #1a1a2e 50%, #16213e 100%);
    }
    
    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #0f0c29 100%);
        border-right: 1px solid rgba(255,255,255,0.05);
    }
    
    /* KPI Cards */
    .kpi-card {
        background: linear-gradient(135deg, rgba(26,26,46,0.8) 0%, rgba(22,33,62,0.8) 100%);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 16px;
        padding: 24px;
        text-align: center;
        backdrop-filter: blur(10px);
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    .kpi-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 12px 40px rgba(0,0,0,0.4);
    }
    .kpi-value {
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00d2ff, #7b2ff7);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 8px 0;
    }
    .kpi-label {
        font-size: 0.9rem;
        color: rgba(255,255,255,0.6);
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .kpi-delta {
        font-size: 0.85rem;
        color: #00e676;
        margin-top: 4px;
    }
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: rgba(255,255,255,0.03);
        border-radius: 12px;
        padding: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        color: rgba(255,255,255,0.7);
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white !important;
    }
    
    /* Headers */
    h1, h2, h3 {
        color: #e0e0e0 !important;
    }
    
    /* Section divider */
    .section-header {
        font-size: 1.3rem;
        font-weight: 600;
        color: #e0e0e0;
        margin: 24px 0 16px 0;
        padding-bottom: 8px;
        border-bottom: 2px solid rgba(102, 126, 234, 0.3);
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# DATABASE CONNECTION
# ============================================================
@st.cache_resource
def get_engine():
    db_url = (
        f"postgresql://{os.environ.get('DB_USER', 'olist_admin')}"
        f":{os.environ.get('DB_PASSWORD', 'olist_secret_2024')}"
        f"@{os.environ.get('DB_HOST', 'localhost')}"
        f":{os.environ.get('DB_PORT', '5432')}"
        f"/{os.environ.get('DB_NAME', 'olist_lakehouse')}"
    )
    return create_engine(db_url)


@st.cache_data(ttl=300)
def load_data(query):
    """Load data from Gold tables with caching."""
    engine = get_engine()
    return pd.read_sql(query, engine)


# ============================================================
# PLOTLY THEME
# ============================================================
COLORS = {
    "primary": "#667eea",
    "secondary": "#764ba2",
    "accent": "#00d2ff",
    "success": "#00e676",
    "warning": "#ffc107",
    "danger": "#ff5252",
    "bg": "rgba(0,0,0,0)",
    "paper": "rgba(26,26,46,0.6)",
    "text": "#e0e0e0",
    "grid": "rgba(255,255,255,0.06)",
}

COLOR_PALETTE = [
    "#667eea", "#764ba2", "#00d2ff", "#f093fb", "#4facfe",
    "#43e97b", "#ffc107", "#ff5252", "#ff9a9e", "#a18cd1",
    "#fbc2eb", "#84fab0", "#8fd3f4", "#a6c1ee", "#fccb90",
]


def apply_layout(fig, title="", height=400):
    """Apply consistent dark theme to plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=COLORS["text"])),
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["bg"],
        font=dict(color=COLORS["text"], family="Inter, sans-serif"),
        height=height,
        margin=dict(l=40, r=40, t=60, b=40),
        legend=dict(
            bgcolor="rgba(0,0,0,0.3)",
            bordercolor="rgba(255,255,255,0.1)",
            font=dict(color=COLORS["text"]),
        ),
        xaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
        yaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
    )
    return fig


# ============================================================
# SIDEBAR
# ============================================================
with st.sidebar:
    st.markdown("## 🛒 Olist Sales")
    st.markdown("**Brazilian E-Commerce Analytics**")
    st.markdown("---")
    
    # Load basic stats
    try:
        stats = load_data("""
            SELECT 
                COUNT(*) as total_orders,
                SUM(total_order_value) as total_revenue,
                AVG(review_score) as avg_review
            FROM silver.fact_orders
            WHERE order_status = 'delivered'
        """)
        
        st.markdown(f"📦 **{stats['total_orders'].iloc[0]:,.0f}** Orders")
        st.markdown(f"💰 **R$ {stats['total_revenue'].iloc[0]:,.0f}** Revenue")
        st.markdown(f"⭐ **{stats['avg_review'].iloc[0]:.1f}** Avg Rating")
    except Exception:
        st.warning("⚠️ Database not ready. Run ETL pipeline first.")
    
    st.markdown("---")
    st.markdown("**Data Source**")
    st.markdown("[Olist @ Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)")
    st.markdown("---")
    st.markdown("*Built for COLE DE Course*")


# ============================================================
# MAIN CONTENT
# ============================================================
st.markdown("# 🛒 Olist Sales Analytics Dashboard")
st.markdown("*Brazilian E-Commerce — 100K Orders Analysis (2016–2018)*")

try:
    # ============================================================
    # TABS
    # ============================================================
    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📊 Overview", "🛒 Categories", "🗺️ Regions",
        "💳 Payments", "🚚 Delivery", "⏰ Patterns", "⭐ Reviews"
    ])
    
    # ============================================================
    # TAB 1: OVERVIEW
    # ============================================================
    with tab1:
        st.markdown('<div class="section-header">Key Performance Indicators</div>', 
                    unsafe_allow_html=True)
        
        monthly = load_data("SELECT * FROM gold.monthly_revenue ORDER BY year_month")
        daily = load_data("SELECT * FROM gold.daily_sales_summary ORDER BY sale_date")
        
        # KPI Cards
        total_revenue = monthly["total_revenue"].sum()
        total_orders = monthly["orders_count"].sum()
        avg_order = total_revenue / total_orders if total_orders > 0 else 0
        unique_cust = monthly["unique_customers"].sum()
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Total Revenue</div>
                <div class="kpi-value">R$ {total_revenue:,.0f}</div>
                <div class="kpi-delta">All time</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Total Orders</div>
                <div class="kpi-value">{total_orders:,.0f}</div>
                <div class="kpi-delta">Delivered</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Avg Order Value</div>
                <div class="kpi-value">R$ {avg_order:,.0f}</div>
                <div class="kpi-delta">Per order</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            avg_review = load_data(
                "SELECT AVG(avg_review_score) as avg FROM gold.daily_sales_summary"
            )["avg"].iloc[0]
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Avg Review Score</div>
                <div class="kpi-value">⭐ {avg_review:.1f}</div>
                <div class="kpi-delta">Out of 5.0</div>
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("")
        
        # Monthly Revenue Chart
        col_left, col_right = st.columns([3, 2])
        
        with col_left:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=monthly["year_month"],
                y=monthly["total_revenue"],
                name="Revenue",
                marker=dict(
                    color=monthly["total_revenue"],
                    colorscale=[[0, "#667eea"], [1, "#764ba2"]],
                ),
                opacity=0.85,
            ))
            fig.add_trace(go.Scatter(
                x=monthly["year_month"],
                y=monthly["total_revenue"],
                mode="lines+markers",
                name="Trend",
                line=dict(color="#00d2ff", width=2),
                marker=dict(size=6),
            ))
            apply_layout(fig, "📈 Monthly Revenue (BRL)", height=420)
            fig.update_layout(showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            # Skip tháng đầu (growth = 0, không có tháng trước để so sánh)
            growth_data = monthly.iloc[1:].copy()
            
            # Màu xanh nếu tăng, đỏ nếu giảm
            colors = ["#00e676" if v >= 0 else "#ff5252" for v in growth_data["revenue_growth_pct"]]
            
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=growth_data["year_month"],
                y=growth_data["revenue_growth_pct"],
                marker=dict(color=colors),
                text=[f"{v:+.0f}%" for v in growth_data["revenue_growth_pct"]],
                textposition="outside",
                textfont=dict(size=9),
            ))
            apply_layout(fig, "📊 Revenue Growth Rate (% MoM)", height=420)
            fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
            fig.update_yaxes(title_text="Growth %")
            st.plotly_chart(fig, use_container_width=True)
        
        # Daily orders
        fig = go.Figure()
        daily["sale_date"] = pd.to_datetime(daily["sale_date"])
        fig.add_trace(go.Scatter(
            x=daily["sale_date"],
            y=daily["orders_count"],
            mode="lines",
            line=dict(color="#667eea", width=1),
            fill="tozeroy",
            fillcolor="rgba(102,126,234,0.15)",
        ))
        apply_layout(fig, "📅 Daily Orders Volume", height=300)
        st.plotly_chart(fig, use_container_width=True)
    
    # ============================================================
    # TAB 2: CATEGORIES
    # ============================================================
    with tab2:
        st.markdown('<div class="section-header">Product Category Performance</div>',
                    unsafe_allow_html=True)
        
        categories = load_data(
            "SELECT * FROM gold.category_performance ORDER BY total_revenue DESC"
        )
        
        col_left, col_right = st.columns([3, 2])
        
        with col_left:
            top15 = categories.head(15)
            fig = go.Figure(go.Bar(
                x=top15["total_revenue"],
                y=top15["category_name_en"],
                orientation="h",
                marker=dict(
                    color=top15["total_revenue"],
                    colorscale=[[0, "#667eea"], [0.5, "#764ba2"], [1, "#f093fb"]],
                ),
                text=[f"R$ {v:,.0f}" for v in top15["total_revenue"]],
                textposition="outside",
                textfont=dict(size=10),
            ))
            apply_layout(fig, "🏆 Top 15 Categories by Revenue", height=520)
            fig.update_layout(yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            top10 = categories.head(10)
            others = pd.DataFrame({
                "category_name_en": ["Others"],
                "revenue_share_pct": [categories.iloc[10:]["revenue_share_pct"].sum()]
            })
            pie_data = pd.concat([top10[["category_name_en", "revenue_share_pct"]], others])
            
            fig = go.Figure(go.Pie(
                labels=pie_data["category_name_en"],
                values=pie_data["revenue_share_pct"],
                hole=0.45,
                marker=dict(colors=COLOR_PALETTE),
                textinfo="label+percent",
                textfont=dict(size=10),
            ))
            apply_layout(fig, "🥧 Revenue Share (%)", height=520)
            st.plotly_chart(fig, use_container_width=True)
        
        # Category metrics table
        st.markdown('<div class="section-header">Category Details</div>',
                    unsafe_allow_html=True)
        st.dataframe(
            categories[["category_name_en", "orders_count", "total_items_sold",
                        "total_revenue", "avg_price", "avg_review_score", "revenue_share_pct"]]
            .rename(columns={
                "category_name_en": "Category",
                "orders_count": "Orders",
                "total_items_sold": "Items Sold",
                "total_revenue": "Revenue (BRL)",
                "avg_price": "Avg Price",
                "avg_review_score": "Avg Rating",
                "revenue_share_pct": "Share %"
            }),
            use_container_width=True,
            height=400,
        )
    
    # ============================================================
    # TAB 3: REGIONS
    # ============================================================
    with tab3:
        st.markdown('<div class="section-header">Regional Analysis by State</div>',
                    unsafe_allow_html=True)
        
        regions = load_data(
            "SELECT * FROM gold.region_analysis ORDER BY total_revenue DESC"
        )
        
        # Brazilian state codes to full names for display
        state_names = {
            "SP": "São Paulo", "RJ": "Rio de Janeiro", "MG": "Minas Gerais",
            "RS": "Rio Grande do Sul", "PR": "Paraná", "SC": "Santa Catarina",
            "BA": "Bahia", "DF": "Distrito Federal", "GO": "Goiás",
            "ES": "Espírito Santo", "PE": "Pernambuco", "CE": "Ceará",
            "PA": "Pará", "MT": "Mato Grosso", "MA": "Maranhão",
            "MS": "Mato Grosso do Sul", "PB": "Paraíba", "RN": "Rio Grande do Norte",
            "PI": "Piauí", "AL": "Alagoas", "SE": "Sergipe", "TO": "Tocantins",
            "RO": "Rondônia", "AM": "Amazonas", "AC": "Acre",
            "AP": "Amapá", "RR": "Roraima",
        }
        regions["state_name"] = regions["customer_state"].map(state_names).fillna(regions["customer_state"])
        
        col_left, col_right = st.columns(2)
        
        with col_left:
            fig = go.Figure(go.Bar(
                x=regions["customer_state"],
                y=regions["total_revenue"],
                marker=dict(
                    color=regions["total_revenue"],
                    colorscale=[[0, "#667eea"], [1, "#f093fb"]],
                ),
                text=[f"R$ {v:,.0f}" for v in regions["total_revenue"]],
                textposition="outside",
                textfont=dict(size=8),
            ))
            apply_layout(fig, "💰 Revenue by State", height=420)
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            fig = go.Figure(go.Bar(
                x=regions["customer_state"],
                y=regions["orders_count"],
                marker=dict(
                    color=regions["orders_count"],
                    colorscale=[[0, "#00d2ff"], [1, "#667eea"]],
                ),
            ))
            apply_layout(fig, "📦 Orders by State", height=420)
            st.plotly_chart(fig, use_container_width=True)
        
        # Delivery days vs Review score scatter
        fig = px.scatter(
            regions, x="avg_delivery_days", y="avg_review_score",
            size="orders_count", color="total_revenue",
            hover_name="state_name",
            text="customer_state",
            color_continuous_scale=["#667eea", "#764ba2", "#f093fb"],
            size_max=50,
        )
        apply_layout(fig, "🔍 Delivery Days vs Review Score (bubble = order volume)", height=450)
        fig.update_traces(textposition="middle center", textfont=dict(size=9, color="white"))
        st.plotly_chart(fig, use_container_width=True)
    
    # ============================================================
    # TAB 4: PAYMENTS
    # ============================================================
    with tab4:
        st.markdown('<div class="section-header">Payment Methods Analysis</div>',
                    unsafe_allow_html=True)
        
        payments = load_data("SELECT * FROM gold.payment_analysis ORDER BY total_value DESC")
        
        col_left, col_right = st.columns(2)
        
        with col_left:
            fig = go.Figure(go.Pie(
                labels=payments["payment_type"],
                values=payments["share_pct"],
                hole=0.5,
                marker=dict(colors=["#667eea", "#764ba2", "#00d2ff", "#f093fb", "#ffc107"]),
                textinfo="label+percent",
            ))
            apply_layout(fig, "💳 Payment Type Distribution", height=420)
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            fig = go.Figure(go.Bar(
                x=payments["payment_type"],
                y=payments["total_value"],
                marker=dict(color=COLOR_PALETTE[:len(payments)]),
                text=[f"R$ {v:,.0f}" for v in payments["total_value"]],
                textposition="outside",
            ))
            apply_layout(fig, "💰 Total Value by Payment Type", height=420)
            st.plotly_chart(fig, use_container_width=True)
        
        # Payment details
        col1, col2 = st.columns(2)
        with col1:
            fig = go.Figure(go.Bar(
                x=payments["payment_type"],
                y=payments["avg_installments"],
                marker=dict(color="#00d2ff"),
                text=[f"{v:.1f}" for v in payments["avg_installments"]],
                textposition="outside",
            ))
            apply_layout(fig, "📊 Average Installments", height=350)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = go.Figure(go.Bar(
                x=payments["payment_type"],
                y=payments["avg_value"],
                marker=dict(color="#764ba2"),
                text=[f"R$ {v:.0f}" for v in payments["avg_value"]],
                textposition="outside",
            ))
            apply_layout(fig, "💵 Average Transaction Value", height=350)
            st.plotly_chart(fig, use_container_width=True)
    
    # ============================================================
    # TAB 5: DELIVERY
    # ============================================================
    with tab5:
        st.markdown('<div class="section-header">Delivery Performance</div>',
                    unsafe_allow_html=True)
        
        delivery = load_data(
            "SELECT * FROM gold.delivery_performance ORDER BY orders_count DESC"
        )
        
        # KPI row
        col1, col2, col3 = st.columns(3)
        overall_avg = delivery["avg_delivery_days"].mean()
        overall_late = (
            delivery["late_delivery_count"].sum() / delivery["orders_count"].sum() * 100
        )
        overall_review = delivery["avg_review_score"].mean()
        
        with col1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Avg Delivery Time</div>
                <div class="kpi-value">{overall_avg:.1f} days</div>
            </div>""", unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Late Delivery Rate</div>
                <div class="kpi-value" style="background: linear-gradient(135deg, #ff5252, #ffc107); -webkit-background-clip: text;">{overall_late:.1f}%</div>
            </div>""", unsafe_allow_html=True)
        with col3:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Avg Review (Delivered)</div>
                <div class="kpi-value">⭐ {overall_review:.1f}</div>
            </div>""", unsafe_allow_html=True)
        
        st.markdown("")
        
        col_left, col_right = st.columns(2)
        
        with col_left:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=delivery["customer_state"],
                y=delivery["avg_delivery_days"],
                name="Avg Days",
                marker=dict(color="#667eea"),
            ))
            fig.add_trace(go.Bar(
                x=delivery["customer_state"],
                y=delivery["median_delivery_days"],
                name="Median Days",
                marker=dict(color="#00d2ff"),
            ))
            apply_layout(fig, "📦 Delivery Days by State", height=420)
            fig.update_layout(barmode="group")
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            fig = go.Figure(go.Bar(
                x=delivery["customer_state"],
                y=delivery["late_delivery_pct"],
                marker=dict(
                    color=delivery["late_delivery_pct"],
                    colorscale=[[0, "#00e676"], [0.5, "#ffc107"], [1, "#ff5252"]],
                ),
                text=[f"{v:.1f}%" for v in delivery["late_delivery_pct"]],
                textposition="outside",
                textfont=dict(size=8),
            ))
            apply_layout(fig, "⚠️ Late Delivery Rate by State (%)", height=420)
            st.plotly_chart(fig, use_container_width=True)
    
    # ============================================================
    # TAB 6: PATTERNS
    # ============================================================
    with tab6:
        st.markdown('<div class="section-header">Order Patterns (Time-based)</div>',
                    unsafe_allow_html=True)
        
        hourly = load_data("SELECT * FROM gold.hourly_patterns")
        
        # Heatmap: hour x day_of_week
        dow_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        
        pivot = hourly.pivot_table(
            values="orders_count", index="order_hour", columns="day_of_week", fill_value=0
        )
        pivot.columns = [dow_names[int(c)] for c in pivot.columns]
        
        fig = go.Figure(go.Heatmap(
            z=pivot.values,
            x=pivot.columns,
            y=[f"{h:02d}:00" for h in pivot.index],
            colorscale=[[0, "#0f0c29"], [0.3, "#1a1a2e"], [0.6, "#667eea"], [1, "#f093fb"]],
            text=pivot.values,
            texttemplate="%{text}",
            textfont=dict(size=9),
        ))
        apply_layout(fig, "🔥 Order Heatmap: Hour × Day of Week", height=550)
        st.plotly_chart(fig, use_container_width=True)
        
        # Hourly distribution
        hourly_total = hourly.groupby("order_hour")["orders_count"].sum().reset_index()
        
        fig = go.Figure(go.Bar(
            x=hourly_total["order_hour"],
            y=hourly_total["orders_count"],
            marker=dict(
                color=hourly_total["orders_count"],
                colorscale=[[0, "#667eea"], [1, "#f093fb"]],
            ),
        ))
        apply_layout(fig, "⏰ Orders by Hour of Day", height=350)
        fig.update_xaxes(dtick=1, title="Hour")
        st.plotly_chart(fig, use_container_width=True)
    
    # ============================================================
    # TAB 7: REVIEWS
    # ============================================================
    with tab7:
        st.markdown('<div class="section-header">Customer Satisfaction Analysis</div>',
                    unsafe_allow_html=True)
        
        # Review score distribution from fact_orders
        reviews = load_data("""
            SELECT review_score, COUNT(*) as count
            FROM silver.fact_orders
            WHERE review_score IS NOT NULL
            GROUP BY review_score
            ORDER BY review_score
        """)
        
        col_left, col_right = st.columns(2)
        
        with col_left:
            score_colors = ["#ff5252", "#ff9a9e", "#ffc107", "#84fab0", "#00e676"]
            fig = go.Figure(go.Bar(
                x=reviews["review_score"],
                y=reviews["count"],
                marker=dict(color=score_colors),
                text=[f"{v:,}" for v in reviews["count"]],
                textposition="outside",
            ))
            apply_layout(fig, "⭐ Review Score Distribution", height=420)
            fig.update_xaxes(dtick=1, title="Review Score")
            fig.update_yaxes(title="Number of Reviews")
            st.plotly_chart(fig, use_container_width=True)
        
        with col_right:
            fig = go.Figure(go.Pie(
                labels=[f"{'⭐' * s} ({s})" for s in reviews["review_score"]],
                values=reviews["count"],
                hole=0.5,
                marker=dict(colors=score_colors),
                textinfo="percent",
            ))
            apply_layout(fig, "📊 Review Score Share", height=420)
            st.plotly_chart(fig, use_container_width=True)
        
        # Review by category (top & bottom)
        cat_reviews = load_data("""
            SELECT category_name_en, avg_review_score, orders_count
            FROM gold.category_performance
            WHERE orders_count >= 50
            ORDER BY avg_review_score DESC
        """)
        
        col1, col2 = st.columns(2)
        
        with col1:
            top10 = cat_reviews.head(10)
            fig = go.Figure(go.Bar(
                y=top10["category_name_en"],
                x=top10["avg_review_score"],
                orientation="h",
                marker=dict(color="#00e676"),
                text=[f"{v:.2f}" for v in top10["avg_review_score"]],
                textposition="outside",
            ))
            apply_layout(fig, "😊 Top 10 Highest Rated Categories", height=400)
            fig.update_layout(yaxis=dict(autorange="reversed"))
            fig.update_xaxes(range=[3.5, 5])
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            bottom10 = cat_reviews.tail(10).sort_values("avg_review_score")
            fig = go.Figure(go.Bar(
                y=bottom10["category_name_en"],
                x=bottom10["avg_review_score"],
                orientation="h",
                marker=dict(color="#ff5252"),
                text=[f"{v:.2f}" for v in bottom10["avg_review_score"]],
                textposition="outside",
            ))
            apply_layout(fig, "😞 Top 10 Lowest Rated Categories", height=400)
            fig.update_layout(yaxis=dict(autorange="reversed"))
            fig.update_xaxes(range=[2.5, 5])
            st.plotly_chart(fig, use_container_width=True)

except Exception as e:
    st.error(f"""
    ### ⚠️ Database Connection Error
    
    The dashboard cannot connect to the database. Please ensure:
    1. The ETL pipeline has been run successfully
    2. PostgreSQL is running and accessible
    
    **Error**: {str(e)}
    
    **Quick fix**: Run `docker compose up etl` to execute the ETL pipeline first.
    """)
