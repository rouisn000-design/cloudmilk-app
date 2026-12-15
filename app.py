import streamlit as st
import pandas as pd
from datetime import datetime, date, time
import plotly.express as px
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# --- 頁面與基礎設定 ---
st.set_page_config(page_title="產線與殺菌設備管理 APP", layout="wide")
st.title("雲乳食品科技股份有限公司")
st.markdown("### 產線與殺菌排程效能系統 (連線版)")

# --- Google 試算表串接設定 ---
@st.cache_resource
def init_connection():
    try:
        creds_dict = st.secrets["gcp_service_account"]
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        sheet = client.open("產線生產紀錄_DB").sheet1
        return sheet
    except Exception as e:
        return None

# 初始化連線
sheet = init_connection()
db_connected = True if sheet else False

if not db_connected:
    st.error("資料庫連線失敗，請檢查 GCP 金鑰或試算表名稱設定。")

# 讀取雲端資料函數 (附帶原始 Google Sheet 列號，供修改與刪除使用)
def fetch_data():
    if db_connected:
        try:
            records = sheet.get_all_records()
            if records:
                df = pd.DataFrame(records)
                # Google Sheet 第 1 列為標題，資料從第 2 列開始
                df['_sheet_row'] = range(2, len(df) + 2)
                return df
            else:
                return pd.DataFrame(columns=[
                    '日期', '設備類別', '設備名稱', '作業類型', '產品名稱', 
                    '開始時間', '結束時間', '實際花費時間(H)', '實際生產數量(瓶)', 
                    '單瓶容量(ml/g)', '調配(生產)噸數(T)',
                    '設備標準產能(瓶/H)', '設備稼動效率(%)', '產品產出率(%)', '殺菌後成品量(L)', '備註', '_sheet_row'
                ])
        except Exception as e:
            st.warning(f"讀取資料異常: {e}")
    return pd.DataFrame()

# 輔助函數：安全解析時間字串
def parse_time_safe(t_str):
    t_str = str(t_str).strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(t_str, fmt).time()
        except ValueError:
            continue
    return time(8, 0, 0)

# 輔助函數：安全解析數值
def parse_int_safe(val, default=0):
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default

def parse_float_safe(val, default=0.0):
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

# --- 清單常數定義 ---
STERILIZERS = [
    "GEA 12噸板式殺菌機",
    "APV 12噸板式殺菌機",
    "鉅鵬 4噸管式殺菌機"
]

STERILIZER_CAPACITY = {
    "GEA 12噸板式殺菌機": 12000,
    "APV 12噸板式殺菌機": 12000,
    "鉅鵬 4噸管式殺菌機": 4000
}

LINES = ["TR/G7", "TR/7", "PE", "PP"]

EQUIPMENT_ORDER = STERILIZERS + LINES

STERILIZER_TASKS = [
    "產品殺菌作業", "設備蒸汽殺菌", "設備CIP清洗", "機台維修", "待料停機", "中午用餐"
]

LINE_TASKS = [
    "產品生產", "設備蒸汽殺菌", "設備CIP清洗", "機台維修", "換線作業停機 1837-946", "待料停機", "中午用餐", "滅菌釜---產品殺菌"
]

PRODUCTS = [
    "台牧-生乳---殺菌", "雲乳-純濃鮮乳", "台牧-茶の魔手專用", "台牧-六甲田莊鮮乳", 
    "台牧-A2β生乳---殺菌", "台牧-六甲田莊極選A2β鮮乳",
    "元初-高蛋白濃豆乳---殺菌", "元初-高蛋白濃豆乳 900", "元初-高蛋白濃豆乳 400", 
    "有飲-開心果四季春奶茶 400", 
    "全家-抹茶牛奶 400", "全家-紅茶牛奶 400", 
    "全家-可可牛奶 400", "全家-印度拉茶 400","全家-3點1刻奶茶 400",
    "台牧-六甲雙韻茶牛乳 900", "台牧-六甲純培咖啡牛乳 900",
    "翔本-特濃厚牛乳", "茗登-提茉西特濃牛乳",
    "AGV-梅子番茄---殺菌","AGV-鮮採梅番茄 900", "AGV-梅子番茄 400",
    "匯紘-阿薩姆奶茶", "匯紘-阿薩姆青森蘋果奶茶", "匯紘-阿薩姆雙茶會烏龍奶茶",
    "英泉-全脂牛乳---殺菌", "英泉-全脂牛乳 1837", "英泉-全脂牛乳 946", 
    "牛奶本味 946", "抹茶本位 946", "奶茶本位 946", "芝麻本位 946", "果汁牛乳 946",
    "台牧-六甲田莊巧克力牛乳乳飲品 946", "台牧-六甲田莊咖啡牛乳乳飲品 946",
    "AGV-寒天檸檬400", "AGV-寒天百香400", "AGV-寒天仙草400", "AGV-番茄蜂蜜綜合蔬菜汁400",
    "英泉-巧克力200", "英泉-麥芽210", "英泉-蘋果210", "英泉-草莓210", "英泉-優酪乳乳酸飲料", "英泉-蔓越莓乳酸飲料",
    "台牧-六甲田莊鮮乳210", "台牧-極選牛乳210", "台牧-珍稀牛乳210",
    "7-11-抹茶燕麥400", "7-11-豆漿紅茶400",
    "久津-波蜜鮮採果園柳橙汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁---殺菌", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR400",
]

# 共用計算與組裝列資料函數 (新增與修改共用，確保公式 100% 一致)
def build_record_row(rec_date, equip_type, selected_equip, task_type, selected_product,
                     start_time, end_time, bottle_count, bottle_weight, standard_rate, batch_tons, remarks):
    t1 = datetime.combine(rec_date, start_time)
    t2 = datetime.combine(rec_date, end_time)
    
    total_seconds = (t2 - t1).total_seconds()
    actual_hours = total_seconds / 3600.0
    
    sterilized_volume = 0.0
    performance_rate = 0.0
    yield_rate = 0.0
    
    if equip_type == "殺菌機" and task_type == "產品殺菌作業":
        if total_seconds > 0 and standard_rate > 0:
            capacity_per_second = standard_rate / 3600.0
            sterilized_volume = total_seconds * capacity_per_second

    is_line_prod = (equip_type == "生產線" and task_type in ["產品生產", "滅菌釜---產品殺菌"])
    if is_line_prod:
        if actual_hours > 0 and standard_rate > 0:
            theoretical_output = standard_rate * actual_hours
            performance_rate = (bottle_count / theoretical_output) * 100
            
        if batch_tons > 0:
            actual_tons_filled = (bottle_count * bottle_weight) / 1000000
            yield_rate = (actual_tons_filled / batch_tons) * 100
    
    time_format = "%H:%M:%S" if equip_type == "殺菌機" else "%H:%M"

    return [
        rec_date.strftime("%Y-%m-%d"), 
        equip_type,
        selected_equip, 
        task_type,
        selected_product,
        start_time.strftime(time_format), 
        end_time.strftime(time_format),
        round(actual_hours, 4), 
        bottle_count if is_line_prod else "-", 
        bottle_weight if is_line_prod else "-",
        round(batch_tons, 2) if is_line_prod else "-",
        standard_rate, 
        f"{round(performance_rate, 1)}%" if is_line_prod else "-",
        f"{round(yield_rate, 1)}%" if is_line_prod else "-",
        round(sterilized_volume, 2) if (equip_type == "殺菌機" and task_type == "產品殺菌作業") else "-", 
        remarks  
    ]

# 🌟 建立分頁介面 (Tabs)
tab_input, tab_dashboard, tab_edit = st.tabs(["📝 現場紀錄輸入區", "📊 產線戰情可視化", "✏️ 紀錄修改 / 刪除"])

# ==========================================
# 分頁 1：現場紀錄輸入區
# ==========================================
with tab_input:
    st.header("現場生產紀錄輸入")
    today = st.date_input("紀錄日期", date.today())

    equip_type = st.radio("選擇作業對象類別", ["殺菌機", "生產線"])

    selected_equip = ""
    task_type = "-"
    selected_product = "-"
    bottle_count = 0
    bottle_weight = 0
    standard_rate = 0
    batch_tons = 0.0

    if equip_type == "殺菌機":
        selected_equip = st.selectbox("殺菌機選擇", STERILIZERS)
        task_type = st.radio("作業類型", STERILIZER_TASKS)
        
        if task_type == "產品殺菌作業":
            selected_product = st.selectbox("產品名稱", PRODUCTS)
        else:
            selected_product = "-- (非產品殺菌作業) --"
        
        st.markdown("---")
        st.subheader("時間與參數設定")
        col1, col2 = st.columns(2)
        with col1:
            start_time = st.time_input("開始時間 (作業開始)", step=1)
        with col2:
            end_time = st.time_input("結束時間 (作業結束)", step=1)
        
        st.markdown("---")
        st.subheader("🎯 設備能力參數")
        capacity = STERILIZER_CAPACITY.get(selected_equip, 0)
        st.text_input("設備能力 (L/H)", value=f"{capacity} L", disabled=True)
        standard_rate = capacity

    elif equip_type == "生產線":
        selected_equip = st.selectbox("生產線選擇", LINES)
        task_type = st.radio("作業類型", LINE_TASKS)
        is_production = (task_type in ["產品生產", "滅菌釜---產品殺菌"])

        if is_production:
            selected_product = st.selectbox("產品名稱", PRODUCTS)
        else:
            selected_product = "-- (非生產作業) --"

        st.markdown("---")
        st.subheader("時間與參數設定")
        col1, col2 = st.columns(2)
        with col1:
            start_time = st.time_input("開始時間 (首件/作業開始)")
        with col2:
            end_time = st.time_input("結束時間 (末件/作業結束)")

        if is_production:
            st.markdown("---")
            st.subheader("📦 實際產出設定")
            col3, col4 = st.columns(2)
            with col3:
                bottle_count = st.number_input("實際生產數量 (瓶)", min_value=0, value=5000, step=100)
            with col4:
                bottle_weight = st.number_input("單瓶容量/重量 (ml/g)", min_value=0, value=946, step=1)
            
            st.markdown("---")
            st.subheader("🎯 效能分析參數")
            col5, col6 = st.columns(2)
            with col5:
                standard_rate = st.number_input("設備標準產能 (瓶/H)", min_value=1, value=6000, step=100)
            with col6:
                batch_tons = st.number_input("調配(生產)噸數 (T)", min_value=0.0, value=5.0, step=0.1)

    st.markdown("---")
    remarks = st.text_area("備註 (異常原因說明)", placeholder="若有異常、維修或特殊狀況，請簡述說明...")

    if st.button("確認送出紀錄", type="primary"):
        if end_time <= start_time:
            st.error("錯誤：結束時間不得早於或等於開始時間！")
        elif not db_connected:
            st.error("資料庫未連線，無法寫入。")
        else:
            new_row = build_record_row(
                today, equip_type, selected_equip, task_type, selected_product,
                start_time, end_time, bottle_count, bottle_weight, standard_rate, batch_tons, remarks
            )
            try:
                sheet.append_row(new_row)
                st.success("成功寫入雲端資料庫！")
                st.rerun() 
            except Exception as e:
                st.error(f"寫入失敗: {e}")

# ==========================================
# 分頁 2：戰情看板與分析
# ==========================================
with tab_dashboard:
    df = fetch_data()

    selected_date_str = today.strftime("%Y-%m-%d")

    if not df.empty and '日期' in df.columns:
        df_display = df[df['日期'] == selected_date_str].copy()
        
        expected_cols = [
            '調配(生產)噸數(T)', '實際生產數量(瓶)', '單瓶容量(ml/g)', 
            '殺菌後成品量(L)', '實際花費時間(H)', '設備標準產能(瓶/H)'
        ]
        for col in expected_cols:
            if col not in df_display.columns:
                df_display[col] = 0

        def fix_time_format(t):
            t = str(t).strip()
            if t.count(':') == 1:
                return t + ":00"
            return t
            
        df_display['開始時間'] = df_display['開始時間'].apply(fix_time_format)
        df_display['結束時間'] = df_display['結束時間'].apply(fix_time_format)
    else:
        df_display = pd.DataFrame()

    st.subheader(f"一、 產線與殺菌即時排程可視化 ({selected_date_str})")

    if not df_display.empty and len(df_display) > 0:
        try:
            df_chart = df_display.copy()
            
            if '設備名稱' not in df_chart.columns and '產線' in df_chart.columns:
                df_chart['設備名稱'] = df_chart['產線']
                
            df_chart['Start'] = pd.to_datetime(df_chart['日期'].astype(str) + ' ' + df_chart['開始時間'].astype(str))
            df_chart['Finish'] = pd.to_datetime(df_chart['日期'].astype(str) + ' ' + df_chart['結束時間'].astype(str))
            
            df_chart['顯示標籤'] = df_chart.apply(
                lambda x: x['產品名稱'] if x['作業類型'] in ['產品生產', '產品殺菌作業', '滅菌釜---產品殺菌'] else x['作業類型'], axis=1
            )
            
            df_chart['狀態分組'] = df_chart['作業類型'].apply(
                lambda x: '正常生產 / 殺菌' if x in ['產品生產', '產品殺菌作業', '滅菌釜---產品殺菌'] else x
            )
            
            def format_duration(h):
                try:
                    h_float = float(h)
                    hours = int(h_float)
                    minutes = int((h_float - hours) * 60)
                    seconds = int(round((((h_float - hours) * 60) - minutes) * 60))
                    parts = []
                    if hours > 0: parts.append(f"{hours} 小時")
                    if minutes > 0: parts.append(f"{minutes} 分")
                    if seconds > 0: parts.append(f"{seconds} 秒")
                    return " ".join(parts) if parts else "0 秒"
                except:
                    return str(h)

            df_chart['花費時間'] = df_chart['實際花費時間(H)'].apply(format_duration)
            
            def get_production_info(row):
                if row['作業類型'] in ['產品生產', '滅菌釜---產品殺菌']:
                    return f"{row['實際生產數量(瓶)']} 瓶"
                elif row['作業類型'] == '產品殺菌作業':
                    volume = row.get('殺菌後成品量(L)', "-")
                    return f"{volume} L" if volume != "-" else "無紀錄"
                return "無"
                
            df_chart['產出量'] = df_chart.apply(get_production_info, axis=1)
            df_chart['備註說明'] = df_chart['備註'].apply(lambda x: x if pd.notnull(x) and str(x).strip() != '' else '無')
            df_chart['設備稼動率'] = df_chart['設備稼動效率(%)'].astype(str)
            df_chart['產品產出率'] = df_chart['產品產出率(%)'].astype(str)
            
            def split_overlapping_blocks(df):
                if df.empty: return df
                interrupt_types = ['機台維修', '換線作業停機 1837-946', '待料停機', '中午用餐', '設備蒸汽殺菌', '設備CIP清洗']
                base_blocks = df[~df['作業類型'].isin(interrupt_types)].to_dict('records')
                interrupt_blocks = df[df['作業類型'].isin(interrupt_types)].to_dict('records')
                new_records = []
                
                for base in base_blocks:
                    line = base['設備名稱']
                    start = base['Start']
                    end = base['Finish']
                    
                    overlaps = [i for i in interrupt_blocks if i['設備名稱'] == line and i['Start'] < end and i['Finish'] > start]
                    overlaps.sort(key=lambda x: x['Start'])
                    
                    current_start = start
                    for overlap in overlaps:
                        overlap_start = max(current_start, overlap['Start'])
                        overlap_end = min(end, overlap['Finish'])
                        
                        if current_start < overlap_start:
                            segment = base.copy()
                            segment['Start'] = current_start
                            segment['Finish'] = overlap_start
                            new_records.append(segment)
                        current_start = max(current_start, overlap_end)
                    
                    if current_start < end:
                        segment = base.copy()
                        segment['Start'] = current_start
                        segment['Finish'] = end
                        new_records.append(segment)
                        
                return pd.DataFrame(new_records + interrupt_blocks)

            df_chart_split = split_overlapping_blocks(df_chart)

            status_colors = {
                '正常生產 / 殺菌': '#F8E71C', 
                '設備蒸汽殺菌': '#F5A623',   
                '設備CIP清洗': '#7ED321',   
                '機台維修': '#D0021B',     
                '換線作業停機 1837-946': '#BD10E0', 
                '待料停機': '#9B9B9B',     
                '中午用餐': '#4A90E2'      
            }

            fig = px.timeline(
                df_chart_split, 
                x_start="Start", 
                x_end="Finish", 
                y="設備名稱", 
                color="狀態分組",           
                color_discrete_map=status_colors, 
                text="顯示標籤", 
                hover_name="顯示標籤",
                hover_data={
                    "狀態分組": False,      
                    "顯示標籤": False, 
                    "Start": True,
                    "Finish": True,
                    "花費時間": True,
                    "產出量": True,      
                    "設備稼動率": True,  
                    "產品產出率": True,  
                    "備註說明": True, 
                    "設備名稱": False
                },
                title=f"{selected_date_str} 當日殺菌設備與生產線作業排程", 
                height=480 
            )
            
            fig.update_yaxes(
                categoryorder="array",
                categoryarray=list(reversed(EQUIPMENT_ORDER)),
                title_text="",
                fixedrange=True,   
                automargin=True    
            ) 
            
            fig.update_xaxes(
                title_text="",
                tickformat="%H:%M:%S",  
                dtick=3600000,       
                tickangle=45,
                fixedrange=True    
            )
            
            fig.update_traces(
                textposition='inside', 
                insidetextanchor='middle',
                marker_line_color='black',
                marker_line_width=1.5
            )
            
            fig.update_layout(
                showlegend=True,
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.2, 
                    xanchor="center",
                    x=0.5,
                    title="" 
                ),
                margin=dict(t=50, b=80, l=10, r=50), 
                width=2200,      
                dragmode=False   
            )
            
            st.plotly_chart(fig, use_container_width=False, config={'displayModeBar': False})
            
            # --- 系統自動化分析報告與各線稼動率看板 ---
            st.markdown(f"### 📊 {selected_date_str} 各產線整體效能與分析報告")
            
            df_display['實際生產數量(瓶)'] = pd.to_numeric(df_display['實際生產數量(瓶)'], errors='coerce').fillna(0)
            df_display['實際花費時間(H)'] = pd.to_numeric(df_display['實際花費時間(H)'], errors='coerce').fillna(0)
            df_display['設備標準產能(瓶/H)'] = pd.to_numeric(df_display['設備標準產能(瓶/H)'], errors='coerce').fillna(0)
            
            df_display['Start'] = pd.to_datetime(df_display['日期'].astype(str) + ' ' + df_display['開始時間'].astype(str))
            df_display['Finish'] = pd.to_datetime(df_display['日期'].astype(str) + ' ' + df_display['結束時間'].astype(str))
            
            cols = st.columns(len(LINES))
            perf_dict = {}
            
            for idx, line in enumerate(LINES):
                with cols[idx]:
                    line_data = df_display[df_display['設備名稱'] == line]
                    prod_data = line_data[line_data['作業類型'].isin(['產品生產', '滅菌釜---產品殺菌'])]
                    
                    if not prod_data.empty and prod_data['實際花費時間(H)'].sum() > 0:
                        first_start = prod_data['Start'].min()
                        last_finish = prod_data['Finish'].max()
                        total_span_hours = (last_finish - first_start).total_seconds() / 3600.0
                        
                        total_prod_hours = prod_data['實際花費時間(H)'].sum()
                        theoretical_total = (prod_data['設備標準產能(瓶/H)'] * prod_data['實際花費時間(H)']).sum()
                        weighted_avg_capacity = theoretical_total / total_prod_hours
                        total_actual_bottles = prod_data['實際生產數量(瓶)'].sum()
                        
                        if total_span_hours > 0 and weighted_avg_capacity > 0:
                            line_perf = (total_actual_bottles / (total_span_hours * weighted_avg_capacity)) * 100
                            perf_dict[line] = line_perf
                            st.metric(label=f"🟢 {line} 產線總稼動率", value=f"{line_perf:.1f}%")
                        else:
                            st.metric(label=f"⚪ {line} 產線總稼動率", value="無法計算")
                    else:
                        st.metric(label=f"⚪ {line} 產線總稼動率", value="無生產紀錄")
            
            st.markdown("**💡 系統自動分析摘要：**")
            if perf_dict:
                best_line = max(perf_dict, key=perf_dict.get)
                st.write(f"- 🏆 **本日表現最佳產線**：**{best_line}**，綜合稼動率達 **{perf_dict[best_line]:.1f}%**。")
                
                low_perf_lines = [line for line, perf in perf_dict.items() if perf < 80]
                if low_perf_lines:
                    st.warning(f"- ⚠️ **效能偏低提醒**：產線 **{', '.join(low_perf_lines)}** 今日總稼動率低於 80%，建議檢視表格內的【異常備註】。")
                else:
                    st.success("- ✨ **整體產能狀況良好**：今日有生產的產線，總稼動率均維持在 80% 以上。")
                    
            abnormal_df = df_display[df_display['作業類型'].isin(['機台維修', '待料停機', '換線作業停機 1837-946'])]
            if not abnormal_df.empty:
                abnormal_df['實際花費時間(H)'] = pd.to_numeric(abnormal_df['實際花費時間(H)'], errors='coerce').fillna(0)
                total_abnormal_hours = abnormal_df['實際花費時間(H)'].sum()
                st.error(f"- 🛠️ **停機與異常統計**：今日記錄到換線/維修/待料停機，共計佔用產線約 **{total_abnormal_hours:.1f} 小時**。")
            else:
                st.write("- ✅ **停機與異常統計**：今日無記錄換線、機台維修或待料停機狀況。")
                
            # --- 物料追蹤與差異分析 (調配 ➔ 殺菌 ➔ 充填) ---
            st.markdown("---")
            st.markdown("#### 💧 產品製程物料追蹤與損耗差異分析 (調配 ➔ 殺菌 ➔ 充填)")
            
            RAW_TO_FINAL_MAP = dict()
            RAW_TO_FINAL_MAP["台牧-生乳---殺菌"] = ["雲乳-純濃鮮乳", "台牧-茶の魔手專用", "台牧-六甲田莊鮮乳"]
            RAW_TO_FINAL_MAP["台牧-A2β生乳---殺菌"] = ["台牧-六甲田莊極選A2β鮮乳"]
            RAW_TO_FINAL_MAP["英泉-全脂牛乳---殺菌"] = ["英泉-全脂牛乳 1837", "英泉-全脂牛乳 946"]
            RAW_TO_FINAL_MAP["AGV-梅子番茄---殺菌"] = ["AGV-鮮採梅番茄900", "AGV-梅子番茄400"]
            RAW_TO_FINAL_MAP["元初-高蛋白濃豆乳---殺菌"] = ["元初-高蛋白濃豆乳 900", "元初-高蛋白濃豆乳 400"]
            RAW_TO_FINAL_MAP["久津-波蜜鮮採果園紅心芭樂綜合果汁---殺菌"] = ["久津-波蜜鮮採果園紅心芭樂綜合果汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR400"]
            
            FINAL_TO_RAW_MAP = {}
            for raw, finals in RAW_TO_FINAL_MAP.items():
                for f in finals:
                    FINAL_TO_RAW_MAP[f] = raw
                    
            prod_records = df_display[df_display['作業類型'].isin(['產品生產', '產品殺菌作業', '滅菌釜---產品殺菌'])]
            
            unique_raw_groups = set()
            for p in prod_records['產品名稱'].unique():
                if str(p).strip() != "" and "非" not in str(p):
                    group_name = FINAL_TO_RAW_MAP.get(p, p)
                    unique_raw_groups.add(group_name)
            
            if unique_raw_groups:
                for group_name in unique_raw_groups:
                    if group_name in RAW_TO_FINAL_MAP:
                        target_ster_names = [group_name]
                        target_prod_names = RAW_TO_FINAL_MAP[group_name]
                        display_title = f"{group_name} ➔ (包含終端品項: {', '.join(target_prod_names)})"
                    else:
                        target_ster_names = [group_name]
                        target_prod_names = [group_name]
                        display_title = group_name
                    
                    line_data = df_display[(df_display['設備類別'] == '生產線') & 
                                           (df_display['作業類型'].isin(['產品生產', '滅菌釜---產品殺菌'])) & 
                                           (df_display['產品名稱'].isin(target_prod_names))].copy()
                    
                    line_data['調配(生產)噸數(T)'] = pd.to_numeric(line_data['調配(生產)噸數(T)'], errors='coerce').fillna(0)
                    line_data['實際生產數量(瓶)'] = pd.to_numeric(line_data['實際生產數量(瓶)'], errors='coerce').fillna(0)
                    line_data['單瓶容量(ml/g)'] = pd.to_numeric(line_data['單瓶容量(ml/g)'], errors='coerce').fillna(0)
                    
                    total_batch_L = line_data['調配(生產)噸數(T)'].sum() * 1000
                    total_output_L = (line_data['實際生產數量(瓶)'] * line_data['單瓶容量(ml/g)']).sum() / 1000.0
                    
                    ster_data = df_display[(df_display['設備類別'] == '殺菌機') & 
                                           (df_display['作業類型'] == '產品殺菌作業') & 
                                           (df_display['產品名稱'].isin(target_ster_names))].copy()
                                           
                    ster_data['殺菌後成品量(L)'] = pd.to_numeric(ster_data['殺菌後成品量(L)'], errors='coerce').fillna(0)
                    total_sterilized_L = ster_data['殺菌後成品量(L)'].sum()
                    
                    if total_batch_L > 0 or total_sterilized_L > 0 or total_output_L > 0:
                        st.markdown(f"**📦 製程物料：{display_title}**")
                        col1, col2, col3 = st.columns(3)
                        
                        diff_batch_ster = total_sterilized_L - total_batch_L
                        diff_ster_out = total_output_L - total_sterilized_L
                        
                        with col1:
                            st.metric(label="1. 原料調配總量", value=f"{total_batch_L:,.1f} L")
                        with col2:
                            st.metric(
                                label="2. 殺菌機總產出量", 
                                value=f"{total_sterilized_L:,.1f} L", 
                                delta=f"{diff_batch_ster:,.1f} L (與調配差異)",
                                delta_color="normal"
                            )
                        with col3:
                            st.metric(
                                label="3. 產線實際充填量", 
                                value=f"{total_output_L:,.1f} L", 
                                delta=f"{diff_ster_out:,.1f} L (與殺菌差異)",
                                delta_color="normal"
                            )
                        st.write("") 
            else:
                st.info("今日尚無完整的產品生產與殺菌紀錄可供追蹤比對。")

        except Exception as e:
            st.warning(f"圖表繪製異常，請稍候再試。({e})")
    else:
        st.info(f"雲端資料庫中目前尚無 {selected_date_str} 的紀錄。")

    st.markdown("---")
    st.subheader(f"二、 {selected_date_str} 產線與殺菌設備運作紀錄表")
    if not df_display.empty and len(df_display) > 0:
        # 隱藏內部用的 _sheet_row 欄位
        display_cols = [c for c in df_display.columns if c not in ['_sheet_row', 'Start', 'Finish']]
        st.dataframe(df_display[display_cols], use_container_width=True)

# ==========================================
# 分頁 3：紀錄修改 / 刪除
# ==========================================
with tab_edit:
    st.header("✏️ 歷史紀錄修改與刪除")
    st.caption("選擇日期與單筆紀錄後，可直接修改參數（系統將自動重算時間、稼動率與產出率）或刪除誤植資料。")

    edit_query_date = st.date_input("1. 選擇要查詢 / 修改的日期", date.today(), key="edit_query_date")
    edit_date_str = edit_query_date.strftime("%Y-%m-%d")

    df_all = fetch_data()

    if df_all.empty or '日期' not in df_all.columns:
        st.info("目前雲端資料庫中尚無任何紀錄。")
    else:
        df_day = df_all[df_all['日期'] == edit_date_str].copy()

        if df_day.empty:
            st.info(f"雲端資料庫中查無 {edit_date_str} 的紀錄，請切換其他日期。")
        else:
            # 建立下拉選單的選項標籤
            record_options = {}
            for _, row in df_day.iterrows():
                r_num = int(row['_sheet_row'])
                label = f"[第 {r_num} 列] {row['開始時間']}~{row['結束時間']} | {row['設備名稱']} | {row['作業類型']} | {row['產品名稱']}"
                record_options[label] = row

            selected_label = st.selectbox(
                f"2. 請選擇要修改或刪除的紀錄 (共 {len(df_day)} 筆)",
                list(record_options.keys()),
                key=f"select_record_{edit_date_str}"
            )

            target_row = record_options[selected_label]
            sheet_row_num = int(target_row['_sheet_row'])
            k = f"edit_{sheet_row_num}"  # 唯一 key 前綴，確保切換紀錄時表單數值同步更新

            st.markdown("---")
            st.subheader(f"正在編輯：試算表第 {sheet_row_num} 列")

            # 載入既有值
            orig_date = pd.to_datetime(target_row['日期']).date()
            edit_rec_date = st.date_input("紀錄日期", value=orig_date, key=f"{k}_date")

            orig_equip_type = target_row['設備類別'] if target_row['設備類別'] in ["殺菌機", "生產線"] else "殺菌機"
            edit_equip_type = st.radio(
                "作業對象類別", ["殺菌機", "生產線"],
                index=["殺菌機", "生產線"].index(orig_equip_type),
                key=f"{k}_equip_type"
            )

            edit_selected_equip = ""
            edit_task_type = "-"
            edit_selected_product = "-"
            edit_bottle_count = 0
            edit_bottle_weight = 0
            edit_standard_rate = 0
            edit_batch_tons = 0.0

            orig_start = parse_time_safe(target_row['開始時間'])
            orig_end = parse_time_safe(target_row['結束時間'])

            if edit_equip_type == "殺菌機":
                equip_list = STERILIZERS.copy()
                if target_row['設備名稱'] not in equip_list and orig_equip_type == "殺菌機":
                    equip_list.append(str(target_row['設備名稱']))
                equip_idx = equip_list.index(target_row['設備名稱']) if target_row['設備名稱'] in equip_list else 0
                edit_selected_equip = st.selectbox("殺菌機選擇", equip_list, index=equip_idx, key=f"{k}_ster_equip")

                task_list = STERILIZER_TASKS.copy()
                if target_row['作業類型'] not in task_list and orig_equip_type == "殺菌機":
                    task_list.append(str(target_row['作業類型']))
                task_idx = task_list.index(target_row['作業類型']) if target_row['作業類型'] in task_list else 0
                edit_task_type = st.radio("作業類型", task_list, index=task_idx, key=f"{k}_ster_task")

                if edit_task_type == "產品殺菌作業":
                    prod_list = PRODUCTS.copy()
                    if target_row['產品名稱'] not in prod_list and "非" not in str(target_row['產品名稱']):
                        prod_list.append(str(target_row['產品名稱']))
                    prod_idx = prod_list.index(target_row['產品名稱']) if target_row['產品名稱'] in prod_list else 0
                    edit_selected_product = st.selectbox("產品名稱", prod_list, index=prod_idx, key=f"{k}_ster_prod")
                else:
                    edit_selected_product = "-- (非產品殺菌作業) --"

                col1, col2 = st.columns(2)
                with col1:
                    edit_start_time = st.time_input("開始時間 (作業開始)", value=orig_start, step=1, key=f"{k}_ster_start")
                with col2:
                    edit_end_time = st.time_input("結束時間 (作業結束)", value=orig_end, step=1, key=f"{k}_ster_end")

                capacity = STERILIZER_CAPACITY.get(edit_selected_equip, parse_int_safe(target_row['設備標準產能(瓶/H)'], 0))
                st.text_input("設備能力 (L/H)", value=f"{capacity} L", disabled=True, key=f"{k}_ster_cap")
                edit_standard_rate = capacity

            elif edit_equip_type == "生產線":
                equip_list = LINES.copy()
                if target_row['設備名稱'] not in equip_list and orig_equip_type == "生產線":
                    equip_list.append(str(target_row['設備名稱']))
                equip_idx = equip_list.index(target_row['設備名稱']) if target_row['設備名稱'] in equip_list else 0
                edit_selected_equip = st.selectbox("生產線選擇", equip_list, index=equip_idx, key=f"{k}_line_equip")

                task_list = LINE_TASKS.copy()
                if target_row['作業類型'] not in task_list and orig_equip_type == "生產線":
                    task_list.append(str(target_row['作業類型']))
                task_idx = task_list.index(target_row['作業類型']) if target_row['作業類型'] in task_list else 0
                edit_task_type = st.radio("作業類型", task_list, index=task_idx, key=f"{k}_line_task")

                is_edit_prod = (edit_task_type in ["產品生產", "滅菌釜---產品殺菌"])

                if is_edit_prod:
                    prod_list = PRODUCTS.copy()
                    if target_row['產品名稱'] not in prod_list and "非" not in str(target_row['產品名稱']):
                        prod_list.append(str(target_row['產品名稱']))
                    prod_idx = prod_list.index(target_row['產品名稱']) if target_row['產品名稱'] in prod_list else 0
                    edit_selected_product = st.selectbox("產品名稱", prod_list, index=prod_idx, key=f"{k}_line_prod")
                else:
                    edit_selected_product = "-- (非生產作業) --"

                col1, col2 = st.columns(2)
                with col1:
                    edit_start_time = st.time_input("開始時間 (首件/作業開始)", value=orig_start, key=f"{k}_line_start")
                with col2:
                    edit_end_time = st.time_input("結束時間 (末件/作業結束)", value=orig_end, key=f"{k}_line_end")

                if is_edit_prod:
                    col3, col4 = st.columns(2)
                    with col3:
                        edit_bottle_count = st.number_input(
                            "實際生產數量 (瓶)", min_value=0,
                            value=parse_int_safe(target_row['實際生產數量(瓶)'], 5000), step=100, key=f"{k}_bottles"
                        )
                    with col4:
                        edit_bottle_weight = st.number_input(
                            "單瓶容量/重量 (ml/g)", min_value=0,
                            value=parse_int_safe(target_row['單瓶容量(ml/g)'], 946), step=1, key=f"{k}_weight"
                        )

                    col5, col6 = st.columns(2)
                    with col5:
                        edit_standard_rate = st.number_input(
                            "設備標準產能 (瓶/H)", min_value=1,
                            value=max(1, parse_int_safe(target_row['設備標準產能(瓶/H)'], 6000)), step=100, key=f"{k}_rate"
                        )
                    with col6:
                        edit_batch_tons = st.number_input(
                            "調配(生產)噸數 (T)", min_value=0.0,
                            value=parse_float_safe(target_row['調配(生產)噸數(T)'], 5.0), step=0.1, key=f"{k}_tons"
                        )

            edit_remarks = st.text_area(
                "備註 (異常原因說明)",
                value=str(target_row['備註']) if pd.notnull(target_row['備註']) else "",
                key=f"{k}_remarks"
            )

            st.markdown("---")
            btn_col1, btn_col2 = st.columns([2, 1])

            with btn_col1:
                if st.button("💾 儲存修改 (自動重算並更新)", type="primary", key=f"{k}_save_btn"):
                    if edit_end_time <= edit_start_time:
                        st.error("錯誤：結束時間不得早於或等於開始時間！")
                    elif not db_connected:
                        st.error("資料庫未連線，無法更新。")
                    else:
                        updated_row = build_record_row(
                            edit_rec_date, edit_equip_type, edit_selected_equip, edit_task_type, edit_selected_product,
                            edit_start_time, edit_end_time, edit_bottle_count, edit_bottle_weight,
                            edit_standard_rate, edit_batch_tons, edit_remarks
                        )
                        try:
                            cell_list = sheet.range(sheet_row_num, 1, sheet_row_num, len(updated_row))
                            for cell, val in zip(cell_list, updated_row):
                                cell.value = val
                            sheet.update_cells(cell_list, value_input_option='USER_ENTERED')
                            st.success(f"已成功更新第 {sheet_row_num} 列紀錄，並重新計算效能數據！")
                            st.rerun()
                        except Exception as e:
                            st.error(f"更新失敗: {e}")

            with btn_col2:
                confirm_delete = st.checkbox("確認要永久刪除此筆紀錄", key=f"{k}_confirm_del")
                if st.button("🗑️ 刪除此筆紀錄", disabled=not confirm_delete, key=f"{k}_del_btn"):
                    if not db_connected:
                        st.error("資料庫未連線，無法刪除。")
                    else:
                        try:
                            sheet.delete_rows(sheet_row_num)
                            st.success(f"已永久刪除第 {sheet_row_num} 列紀錄！")
                            st.rerun()
                        except Exception as e:
                            st.error(f"刪除失敗: {e}")
