import re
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
    except Exception:
        return None

# 初始化連線
sheet = init_connection()
db_connected = True if sheet else False

if not db_connected:
    st.error("資料庫連線失敗，請檢查 GCP 金鑰或試算表名稱設定。")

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

LINE_COLORS = {
    "TR/G7": "#3498DB",
    "TR/7": "#9B59B6",
    "PE": "#26A69A",
    "PP": "#F39C12"
}

# 各產線固定標準產能 (瓶/H) — 僅套用於「產品生產」
FIXED_LINE_RATES = {
    "TR/G7": 6000,
    "TR/7": 6000,
    "PP": 6000
}

# PE 線雙規格標準產能 (ml/g -> 瓶/H)
PE_SPEC_RATES = {
    1837: 3000,
    946: 4200
}

EQUIPMENT_ORDER = STERILIZERS + LINES

STERILIZER_TASKS = [
    "產品殺菌作業", "設備蒸汽殺菌", "設備CIP清洗", "機台維修", "待料停機", "中午用餐"
]

LINE_TASKS = [
    "產品生產", "設備蒸汽殺菌", "設備CIP清洗", "機台維修", "換線作業停機 1837-946", "待料停機", "中午用餐", "滅菌釜---產品殺菌"
]

ABNORMAL_DOWNTIME_TYPES = ["機台維修", "待料停機", "換線作業停機 1837-946"]
PLANNED_DOWNTIME_TYPES = ["設備蒸汽殺菌", "設備CIP清洗", "中午用餐"]
ALL_INTERRUPT_TYPES = ABNORMAL_DOWNTIME_TYPES + PLANNED_DOWNTIME_TYPES

PRODUCTS = [
    "台牧-生乳---殺菌", "雲乳-純濃鮮乳", "台牧-茶の魔手專用", "台牧-六甲田莊鮮乳",
    "台牧-A2β生乳---殺菌", "台牧-六甲田莊極選A2β鮮乳",
    "元初-高蛋白濃豆乳---殺菌", "元初-高蛋白濃豆乳 900", "元初-高蛋白濃豆乳 400", "元初-3+1多穀芝麻豆乳 400",
    "全家-抹茶牛奶 400", "全家-紅茶牛奶 400",
    "全家-可可牛奶 400", "全家-印度拉茶 400", "全家-3點1刻奶茶 400",
    "7-11-抹茶燕麥 400", "7-11-豆漿紅茶 400",
    "台牧-六甲雙韻茶牛乳 900", "台牧-六甲純培咖啡牛乳 900",
    "翔本-特濃厚牛乳", "茗登-提茉西特濃牛乳",
    "AGV-梅子番茄---殺菌", "AGV-鮮採梅番茄 900", "AGV-梅子番茄 400",
    "匯紘-阿薩姆奶茶", "匯紘-阿薩姆青森蘋果奶茶", "匯紘-阿薩姆雙茶會烏龍奶茶",
    "英泉-全脂牛乳---殺菌", "英泉-全脂牛乳 1837", "英泉-全脂牛乳 946",
    "牛奶本味 946", "抹茶本位 946", "奶茶本位 946", "芝麻本位 946", "果汁牛乳 946",
    "台牧-六甲田莊巧克力牛乳乳飲品 946", "台牧-六甲田莊咖啡牛乳乳飲品 946",
    "AGV-寒天檸檬400", "AGV-寒天百香400", "AGV-寒天仙草400", "AGV-番茄蜂蜜綜合蔬菜汁400",
    "英泉-巧克力200", "英泉-麥芽210", "英泉-蘋果210", "英泉-草莓210", "英泉-優酪乳乳酸飲料", "英泉-蔓越莓乳酸飲料",
    "台牧-六甲田莊鮮乳210", "台牧-極選牛乳210", "台牧-珍稀牛乳210",
    "有飲-開心果四季春奶茶 400",
    "久津-波蜜鮮採果園柳橙汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁---殺菌", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR400",
]

# --- 資料讀取與輔助函數 ---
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

def parse_time_safe(t_str):
    t_str = str(t_str).strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(t_str, fmt).time()
        except ValueError:
            continue
    return time(8, 0, 0)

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

def fmt_num(val, decimals=2):
    return f"{val:.{decimals}f}".rstrip('0').rstrip('.')

# 白名單偵測品名中的常見容量（避免誤抓 7-11、3點1刻、A2 等非容量數字）
def detect_capacity_from_product(product_name):
    m = re.search(r'(?<!\d)(1837|946|900|400|210|200)(?!\d)', str(product_name))
    return int(m.group(1)) if m else None

# 輸入區 / 修改區用：依產線與單瓶容量取得鎖定標準產能（PE 非 1837/946 回傳 None 表示解鎖）
def get_fixed_line_rate(equip, capacity):
    if equip in FIXED_LINE_RATES:
        return FIXED_LINE_RATES[equip]
    if equip == "PE":
        try:
            cap_int = int(round(float(capacity)))
        except (ValueError, TypeError):
            cap_int = None
        if cap_int in PE_SPEC_RATES:
            return PE_SPEC_RATES[cap_int]
    return None

# 月報用：判斷 PE 規格（優先看單瓶容量，其次比對品名）
def get_pe_spec(capacity, product_name):
    try:
        cap_int = int(round(float(capacity)))
    except (ValueError, TypeError):
        cap_int = None
    if cap_int in PE_SPEC_RATES:
        return str(cap_int)
    m = re.search(r'(?<!\d)(1837|946)(?!\d)', str(product_name))
    if m:
        return m.group(1)
    return "其他"

# 月報用：解析各批套用的標準產能 (瓶/H)
def resolve_monthly_std_rate(equip, capacity, product_name, orig_rate):
    if equip in FIXED_LINE_RATES:
        return float(FIXED_LINE_RATES[equip])
    if equip == "PE":
        spec = get_pe_spec(capacity, product_name)
        if spec in ("1837", "946"):
            return float(PE_SPEC_RATES[int(spec)])
    return parse_float_safe(orig_rate, 0.0)

# 切換產品名稱時自動帶入對應容量的 callback
def make_product_capacity_callback(prod_key, weight_key):
    def _cb():
        cap = detect_capacity_from_product(st.session_state.get(prod_key, ""))
        if cap is not None:
            st.session_state[weight_key] = cap
    return _cb

# 計算扣除重疊停機時段後的淨時數(H)
def calc_net_hours(start_dt, end_dt, intervals):
    if pd.isna(start_dt) or pd.isna(end_dt) or end_dt <= start_dt:
        return 0.0
    total_sec = (end_dt - start_dt).total_seconds()
    clipped = []
    for i_s, i_e in intervals:
        if pd.isna(i_s) or pd.isna(i_e):
            continue
        cs = max(start_dt, i_s)
        ce = min(end_dt, i_e)
        if cs < ce:
            clipped.append((cs, ce))
    if not clipped:
        return total_sec / 3600.0
    clipped.sort(key=lambda x: x[0])
    merged = [clipped[0]]
    for cs, ce in clipped[1:]:
        prev_s, prev_e = merged[-1]
        if cs <= prev_e:
            merged[-1] = (prev_s, max(prev_e, ce))
        else:
            merged.append((cs, ce))
    deduct_sec = sum((ce - cs).total_seconds() for cs, ce in merged)
    return max(0.0, (total_sec - deduct_sec) / 3600.0)

# 轉成支援 Excel 中文的 CSV bytes
def df_to_csv_bytes(df):
    return df.to_csv(index=False).encode('utf-8-sig')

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

# 建立分頁介面 (Tabs)
tab_input, tab_dashboard, tab_edit, tab_monthly = st.tabs([
    "📝 現場紀錄輸入區", "📊 產線戰情可視化", "✏️ 紀錄修改 / 刪除", "📅 月報統計分析"
])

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
            if "input_bottle_weight" not in st.session_state:
                init_cap = detect_capacity_from_product(PRODUCTS[0])
                st.session_state["input_bottle_weight"] = init_cap if init_cap is not None else 946

            selected_product = st.selectbox(
                "產品名稱",
                PRODUCTS,
                key="input_line_prod",
                on_change=make_product_capacity_callback("input_line_prod", "input_bottle_weight")
            )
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
                bottle_weight = st.number_input(
                    "單瓶容量/重量 (ml/g)",
                    min_value=0,
                    step=1,
                    key="input_bottle_weight",
                    help="切換產品名稱時會自動偵測常見容量 (1837/946/900/400/210/200)，亦可手動微調。"
                )

            st.markdown("---")
            st.subheader("🎯 效能分析參數")
            col5, col6 = st.columns(2)
            with col5:
                if task_type == "產品生產":
                    fixed_rate = get_fixed_line_rate(selected_equip, bottle_weight)
                    if fixed_rate is not None:
                        st.number_input(
                            "設備標準產能 (瓶/H) 🔒",
                            value=int(fixed_rate),
                            disabled=True,
                            key=f"input_std_locked_{selected_equip}_{fixed_rate}"
                        )
                        standard_rate = int(fixed_rate)
                    else:
                        standard_rate = st.number_input(
                            "設備標準產能 (瓶/H)（PE 非 1837/946，已解鎖）",
                            min_value=1,
                            value=4200,
                            step=100,
                            key="input_std_pe_manual"
                        )
                else:
                    # 滅菌釜---產品殺菌維持手動輸入
                    standard_rate = st.number_input(
                        "設備標準產能 (瓶/H)",
                        min_value=1,
                        value=6000,
                        step=100,
                        key="input_std_retort"
                    )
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

# 統一讀取一次雲端資料，供分頁 2、3、4 共用（減少 API 呼叫次數）
df_cloud = fetch_data()

# ==========================================
# 分頁 2：戰情看板與分析（維持原狀，讀取試算表原填標準產能）
# ==========================================
with tab_dashboard:
    df = df_cloud.copy()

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
                    if hours > 0:
                        parts.append(f"{hours} 小時")
                    if minutes > 0:
                        parts.append(f"{minutes} 分")
                    if seconds > 0:
                        parts.append(f"{seconds} 秒")
                    return " ".join(parts) if parts else "0 秒"
                except Exception:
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

            def split_overlapping_blocks(df_in):
                if df_in.empty:
                    return df_in
                base_blocks = df_in[~df_in['作業類型'].isin(ALL_INTERRUPT_TYPES)].to_dict('records')
                interrupt_blocks = df_in[df_in['作業類型'].isin(ALL_INTERRUPT_TYPES)].to_dict('records')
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

            abnormal_df = df_display[df_display['作業類型'].isin(ABNORMAL_DOWNTIME_TYPES)].copy()
            if not abnormal_df.empty:
                abnormal_df['實際花費時間(H)'] = pd.to_numeric(abnormal_df['實際花費時間(H)'], errors='coerce').fillna(0)
                total_abnormal_hours = abnormal_df['實際花費時間(H)'].sum()
                st.error(f"- 🛠️ **停機與異常統計**：今日記錄到換線/維修/待料停機，共計佔用產線約 **{total_abnormal_hours:.1f} 小時**。")
            else:
                st.write("- ✅ **停機與異常統計**：今日無記錄換線、機台維修或待料停機狀況。")

            # --- 物料追蹤與差異分析 (調配 ➔ 殺菌 ➔ 充填) ---
            st.markdown("---")
            st.markdown("#### 💧 產品製程物料追蹤與損耗差異分析 (調配 ➔ 殺菌 ➔ 充填)")

            RAW_TO_FINAL_MAP = {
                "台牧-生乳---殺菌": ["雲乳-純濃鮮乳", "台牧-茶の魔手專用", "台牧-六甲田莊鮮乳"],
                "台牧-A2β生乳---殺菌": ["台牧-六甲田莊極選A2β鮮乳"],
                "英泉-全脂牛乳---殺菌": ["英泉-全脂牛乳 1837", "英泉-全脂牛乳 946"],
                "AGV-梅子番茄---殺菌": ["AGV-鮮採梅番茄900", "AGV-梅子番茄400"],
                "元初-高蛋白濃豆乳---殺菌": ["元初-高蛋白濃豆乳 900", "元初-高蛋白濃豆乳 400"],
                "久津-波蜜鮮採果園紅心芭樂綜合果汁---殺菌": ["久津-波蜜鮮採果園紅心芭樂綜合果汁 TR900", "久津-波蜜鮮採果園紅心芭樂綜合果汁 TR400"],
            }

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

    df_all = df_cloud.copy()

    if df_all.empty or '日期' not in df_all.columns:
        st.info("目前雲端資料庫中尚無任何紀錄。")
    else:
        df_day = df_all[df_all['日期'] == edit_date_str].copy()

        if df_day.empty:
            st.info(f"雲端資料庫中查無 {edit_date_str} 的紀錄，請切換其他日期。")
        else:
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
            k = f"edit_{sheet_row_num}"
            row_sig = (
                f"{sheet_row_num}|{target_row['日期']}|{target_row['開始時間']}|{target_row['結束時間']}|"
                f"{target_row['設備名稱']}|{target_row['產品名稱']}|{target_row['單瓶容量(ml/g)']}"
            )

            st.markdown("---")
            st.subheader(f"正在編輯：試算表第 {sheet_row_num} 列")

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

                w_key = f"{k}_weight"
                p_key = f"{k}_line_prod"
                sig_key = f"{k}_sig"

                if is_edit_prod:
                    # 載入既有紀錄時保留原容量；僅在使用者改選其他產品時才自動帶入新容量
                    if st.session_state.get(sig_key) != row_sig or w_key not in st.session_state:
                        st.session_state[sig_key] = row_sig
                        orig_w = parse_int_safe(target_row['單瓶容量(ml/g)'], -1)
                        st.session_state[w_key] = orig_w if orig_w >= 0 else 946

                    prod_list = PRODUCTS.copy()
                    if target_row['產品名稱'] not in prod_list and "非" not in str(target_row['產品名稱']):
                        prod_list.append(str(target_row['產品名稱']))
                    prod_idx = prod_list.index(target_row['產品名稱']) if target_row['產品名稱'] in prod_list else 0
                    edit_selected_product = st.selectbox(
                        "產品名稱",
                        prod_list,
                        index=prod_idx,
                        key=p_key,
                        on_change=make_product_capacity_callback(p_key, w_key)
                    )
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
                            "單瓶容量/重量 (ml/g)",
                            min_value=0,
                            step=1,
                            key=w_key,
                            help="載入時保留原存容量；改選其他產品會自動偵測常見容量，亦可手動微調。"
                        )

                    col5, col6 = st.columns(2)
                    with col5:
                        orig_rate_val = parse_int_safe(target_row['設備標準產能(瓶/H)'], 0)
                        if edit_task_type == "產品生產":
                            fixed_rate = get_fixed_line_rate(edit_selected_equip, edit_bottle_weight)
                            if fixed_rate is not None:
                                st.number_input(
                                    "設備標準產能 (瓶/H) 🔒",
                                    value=int(fixed_rate),
                                    disabled=True,
                                    key=f"{k}_rate_locked_{edit_selected_equip}_{fixed_rate}"
                                )
                                edit_standard_rate = int(fixed_rate)
                            else:
                                default_pe_rate = max(1, orig_rate_val if orig_rate_val > 0 else 4200)
                                edit_standard_rate = st.number_input(
                                    "設備標準產能 (瓶/H)（PE 非 1837/946，已解鎖）",
                                    min_value=1,
                                    value=default_pe_rate,
                                    step=100,
                                    key=f"{k}_rate_pe_manual"
                                )
                        else:
                            edit_standard_rate = st.number_input(
                                "設備標準產能 (瓶/H)",
                                min_value=1,
                                value=max(1, orig_rate_val if orig_rate_val > 0 else 6000),
                                step=100,
                                key=f"{k}_rate_retort"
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

# ==========================================
# 分頁 4：月報統計分析
# ==========================================
with tab_monthly:
    st.header("📅 月報統計分析")

    now_date = date.today()
    df_src = df_cloud.copy()

    # 收集可選年份清單
    available_years = {now_date.year}
    if not df_src.empty and '日期' in df_src.columns:
        parsed_dates = pd.to_datetime(df_src['日期'], errors='coerce')
        valid_years = parsed_dates.dropna().dt.year.astype(int).unique().tolist()
        available_years.update(valid_years)
    year_list = sorted(available_years, reverse=True)

    ym_col1, ym_col2, _ = st.columns([1, 1, 3])
    with ym_col1:
        sel_year = st.selectbox(
            "選擇年份", year_list,
            index=year_list.index(now_date.year),
            key="monthly_sel_year"
        )
    with ym_col2:
        sel_month = st.selectbox(
            "選擇月份", list(range(1, 13)),
            index=now_date.month - 1,
            format_func=lambda m: f"{m:02d} 月",
            key="monthly_sel_month"
        )

    # 4 條產線共用之月有效工時參數（支援小數）
    p_col1, p_col2, p_col3, p_col4 = st.columns([1, 1, 1, 2])
    with p_col1:
        work_days = st.number_input(
            "可生產天數 (天)", min_value=0.5, value=26.0, step=0.5, format="%.1f", key="monthly_work_days"
        )
    with p_col2:
        hours_per_day = st.number_input(
            "每日時數 (H)", min_value=0.5, value=8.0, step=0.5, format="%.1f", key="monthly_hours_per_day"
        )
    with p_col3:
        util_factor_pct = st.number_input(
            "設備利用率 (%)", min_value=1.0, max_value=100.0, value=85.0, step=0.5, format="%.1f", key="monthly_util_factor"
        )

    effective_month_hours = work_days * hours_per_day * (util_factor_pct / 100.0)
    eff_h_str = fmt_num(effective_month_hours, 2)

    with p_col4:
        st.markdown(
            f"<div style='padding-top: 28px; font-size: 15px;'>"
            f"👉 <b>月有效工時：{eff_h_str} H</b>"
            f"（{fmt_num(work_days, 1)} 天 × {fmt_num(hours_per_day, 1)} H × {fmt_num(util_factor_pct, 1)}%）"
            f"</div>",
            unsafe_allow_html=True
        )

    ym_str = f"{sel_year}-{sel_month:02d}"
    st.caption(
        "計算口徑：固定標準產能 TR/G7・TR/7・PP 為 6,000 瓶/H；PE 為 1837=3,000 瓶/H、946=4,200 瓶/H（其他容量沿用原填產能）。"
        "產線僅計入「產品生產」（排除滅菌釜），自動扣除同設備同日重疊之停機／清洗／換線／用餐時段。"
        "「各產線月度稼動率」採標準工時換算（總標準工時 ÷ 月有效工時 × 100%，不上限截斷）；"
        "「各品項設備稼動率」為 總瓶數 ÷ (淨生產時數 × 新標準產能)；產出率排除調配噸數為 0 或空白之批次。"
        "（本頁強制套用新標準產能試算，不會覆寫 Google 試算表既有舊資料。）"
    )

    if df_src.empty or '日期' not in df_src.columns:
        st.info("目前雲端資料庫中尚無任何紀錄。")
    else:
        df_src['_dt'] = pd.to_datetime(df_src['日期'], errors='coerce')
        df_m = df_src[(df_src['_dt'].dt.year == sel_year) & (df_src['_dt'].dt.month == sel_month)].copy()

        if df_m.empty:
            st.info(f"雲端資料庫中查無 **{ym_str}** 的紀錄，請切換其他月份。")
        else:
            # 確保必要欄位存在並清理格式
            for col in ['設備類別', '設備名稱', '作業類型', '產品名稱', '開始時間', '結束時間']:
                if col not in df_m.columns:
                    df_m[col] = ""
                df_m[col] = df_m[col].astype(str).str.strip()

            for col in ['實際生產數量(瓶)', '單瓶容量(ml/g)', '調配(生產)噸數(T)', '設備標準產能(瓶/H)', '實際花費時間(H)']:
                if col not in df_m.columns:
                    df_m[col] = 0

            df_m['_date_str'] = df_m['_dt'].dt.strftime("%Y-%m-%d")

            def _combine_dt(row, time_col):
                t_val = parse_time_safe(row[time_col])
                return datetime.combine(row['_dt'].date(), t_val)

            df_m['_start_dt'] = df_m.apply(lambda r: _combine_dt(r, '開始時間'), axis=1)
            df_m['_end_dt'] = df_m.apply(lambda r: _combine_dt(r, '結束時間'), axis=1)
            df_m['_bottles'] = df_m['實際生產數量(瓶)'].apply(parse_float_safe)
            df_m['_weight'] = df_m['單瓶容量(ml/g)'].apply(parse_float_safe)
            df_m['_rate'] = df_m['設備標準產能(瓶/H)'].apply(parse_float_safe)
            df_m['_tons'] = df_m['調配(生產)噸數(T)'].apply(parse_float_safe)
            df_m['_hours'] = df_m.apply(
                lambda r: parse_float_safe(r['實際花費時間(H)'])
                if parse_float_safe(r['實際花費時間(H)']) > 0
                else max(0.0, (r['_end_dt'] - r['_start_dt']).total_seconds() / 3600.0),
                axis=1
            )

            # 建立同設備同日的非生產中斷時段對照表
            interrupt_map = {}
            df_interrupts = df_m[df_m['作業類型'].isin(ALL_INTERRUPT_TYPES)]
            for _, r in df_interrupts.iterrows():
                if r['_end_dt'] > r['_start_dt']:
                    interrupt_map.setdefault((r['設備名稱'], r['_date_str']), []).append((r['_start_dt'], r['_end_dt']))

            # --------------------------------------------------
            # 一、各產線當月總稼動率（標準工時換算）
            # --------------------------------------------------
            st.markdown("---")
            st.subheader(f"一、 {ym_str} 各產線當月總稼動率（標準工時換算）")

            prod_df = df_m[(df_m['設備類別'] == '生產線') & (df_m['作業類型'] == '產品生產')].copy()
            if not prod_df.empty:
                prod_df['_net_hours'] = prod_df.apply(
                    lambda r: calc_net_hours(r['_start_dt'], r['_end_dt'], interrupt_map.get((r['設備名稱'], r['_date_str']), [])),
                    axis=1
                )
                prod_df['_std_rate'] = prod_df.apply(
                    lambda r: resolve_monthly_std_rate(r['設備名稱'], r['_weight'], r['產品名稱'], r['_rate']),
                    axis=1
                )
                prod_df['_std_hours'] = prod_df.apply(
                    lambda r: (r['_bottles'] / r['_std_rate']) if r['_std_rate'] > 0 else 0.0,
                    axis=1
                )
                prod_df['_theo_bottles'] = prod_df['_net_hours'] * prod_df['_std_rate']
                prod_df['_filled_tons'] = (prod_df['_bottles'] * prod_df['_weight']) / 1_000_000.0

            line_summary_rows = []
            line_cols = st.columns(len(LINES))
            for idx, line in enumerate(LINES):
                g = prod_df[prod_df['設備名稱'] == line] if not prod_df.empty else pd.DataFrame()
                batches = len(g)
                net_h = g['_net_hours'].sum() if not g.empty else 0.0
                bottles = int(round(g['_bottles'].sum())) if not g.empty else 0
                std_h = g['_std_hours'].sum() if not g.empty else 0.0

                if line in FIXED_LINE_RATES:
                    theo_month_str = f"{int(round(FIXED_LINE_RATES[line] * effective_month_hours)):,}"
                else:
                    theo_month_str = "雙規格(依工時)"

                util = round((std_h / effective_month_hours) * 100, 1) if (effective_month_hours > 0 and batches > 0) else None

                line_summary_rows.append({
                    '產線': line,
                    '生產批數': batches,
                    '實際生產時數(H)': round(net_h, 2),
                    '總生產瓶數': bottles,
                    '總理論產出瓶數': theo_month_str,
                    '總標準工時(H)': round(std_h, 2),
                    '月有效工時(H)': round(effective_month_hours, 2),
                    '月度稼動率(%)': util
                })

                with line_cols[idx]:
                    if util is not None:
                        st.metric(
                            label=f"🏭 {line} 產線",
                            value=f"{util:.1f}%",
                            delta=f"標準工時 {std_h:.2f} H / {eff_h_str} H",
                            delta_color="off"
                        )
                    else:
                        st.metric(label=f"⚪ {line} 產線", value="無生產紀錄")

            df_line_summary = pd.DataFrame(line_summary_rows)
            df_line_chart = df_line_summary.dropna(subset=['月度稼動率(%)']).copy()
            if not df_line_chart.empty:
                fig_line = px.bar(
                    df_line_chart,
                    x='產線',
                    y='月度稼動率(%)',
                    color='產線',
                    color_discrete_map=LINE_COLORS,
                    text='月度稼動率(%)',
                    title=f"{ym_str} 各產線月度稼動率對比 (%)",
                    height=340
                )
                fig_line.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                fig_line.update_yaxes(range=[0, max(105, df_line_chart['月度稼動率(%)'].max() * 1.18 + 5)])
                fig_line.update_layout(showlegend=False, margin=dict(t=50, b=30))
                st.plotly_chart(fig_line, use_container_width=True)

            st.dataframe(df_line_summary, use_container_width=True, hide_index=True)

            # PE 線雙規格拆解提示（僅顯示於畫面，不寫入 CSV）
            if not prod_df.empty:
                pe_g = prod_df[prod_df['設備名稱'] == 'PE'].copy()
                if not pe_g.empty:
                    pe_g['_pe_spec'] = pe_g.apply(lambda r: get_pe_spec(r['_weight'], r['產品名稱']), axis=1)
                    b_1837 = int(round(pe_g[pe_g['_pe_spec'] == '1837']['_bottles'].sum()))
                    h_1837 = pe_g[pe_g['_pe_spec'] == '1837']['_std_hours'].sum()
                    b_946 = int(round(pe_g[pe_g['_pe_spec'] == '946']['_bottles'].sum()))
                    h_946 = pe_g[pe_g['_pe_spec'] == '946']['_std_hours'].sum()
                    b_oth = int(round(pe_g[pe_g['_pe_spec'] == '其他']['_bottles'].sum()))
                    h_oth = pe_g[pe_g['_pe_spec'] == '其他']['_std_hours'].sum()
                    pe_tot_h = h_1837 + h_946 + h_oth
                    pe_util = (pe_tot_h / effective_month_hours * 100) if effective_month_hours > 0 else 0.0

                    parts = [
                        f"1837 產 {b_1837:,} 瓶 ÷ 3,000 = {h_1837:.2f} H",
                        f"946 產 {b_946:,} 瓶 ÷ 4,200 = {h_946:.2f} H"
                    ]
                    if b_oth > 0 or h_oth > 0:
                        parts.append(f"其他容量 產 {b_oth:,} 瓶 = {h_oth:.2f} H")
                    st.info(
                        f"**PE 拆解：** {' ＋ '.join(parts)} ＝ 合計 **{pe_tot_h:.2f} H**"
                        f"（÷ {eff_h_str} H ＝ **{pe_util:.1f}%**）"
                    )

            st.download_button(
                label="⬇️ 下載：各產線月度稼動率 (CSV)",
                data=df_to_csv_bytes(df_line_summary),
                file_name=f"{ym_str}_各產線稼動率.csv",
                mime="text/csv",
                key=f"dl_line_{ym_str}"
            )

            # --------------------------------------------------
            # 二、各別品項設備稼動率與產品產出率（依產線＋品項）
            # --------------------------------------------------
            st.markdown("---")
            st.subheader(f"二、 {ym_str} 各別品項設備稼動率與產品產出率（依產線＋品項）")

            if prod_df.empty:
                st.info(f"{ym_str} 尚無「產品生產」紀錄。")
            else:
                item_rows = []
                for (line, prod_name), g in prod_df.groupby(['設備名稱', '產品名稱'], dropna=False):
                    if not prod_name or "非" in prod_name:
                        continue
                    batches = len(g)
                    net_h = g['_net_hours'].sum()
                    bottles = g['_bottles'].sum()
                    theo = g['_theo_bottles'].sum()
                    tons = g['_tons'].sum()
                    filled_tons = g['_filled_tons'].sum()

                    util = round((bottles / theo) * 100, 1) if theo > 0 else None
                    valid_y = g[g['_tons'] > 0]
                    yld = round((valid_y['_filled_tons'].sum() / valid_y['_tons'].sum()) * 100, 1) if valid_y['_tons'].sum() > 0 else None

                    item_rows.append({
                        '_line_order': LINES.index(line) if line in LINES else 999,
                        '產線': line,
                        '產品名稱': prod_name,
                        '生產批數': int(batches),
                        '總實際生產時數(H)': round(net_h, 2),
                        '總生產瓶數': int(round(bottles)),
                        '總調配噸數(T)': round(tons, 3),
                        '總充填噸數(T)': round(filled_tons, 3),
                        '設備稼動率(%)': util,
                        '產品產出率(%)': yld
                    })

                if not item_rows:
                    st.info(f"{ym_str} 尚無有效的品項生產紀錄。")
                else:
                    df_items = pd.DataFrame(item_rows).sort_values(
                        by=['_line_order', '總生產瓶數'], ascending=[True, False]
                    ).drop(columns=['_line_order']).reset_index(drop=True)

                    existing_lines = [l for l in LINES if l in df_items['產線'].unique()] + [
                        l for l in df_items['產線'].unique() if l not in LINES
                    ]
                    sel_lines_filter = st.multiselect(
                        "篩選產線（預設全部顯示）",
                        options=existing_lines,
                        default=existing_lines,
                        key=f"monthly_item_line_filter_{ym_str}"
                    )
                    df_items_view = df_items[df_items['產線'].isin(sel_lines_filter)].copy()

                    st.dataframe(df_items_view, use_container_width=True, hide_index=True)
                    st.download_button(
                        label="⬇️ 下載：各品項效能明細 (CSV)",
                        data=df_to_csv_bytes(df_items_view),
                        file_name=f"{ym_str}_各品項效能與產出率.csv",
                        mime="text/csv",
                        key=f"dl_items_{ym_str}"
                    )

                    if not df_items_view.empty:
                        df_items_view['標籤'] = df_items_view['產線'] + " ｜ " + df_items_view['產品名稱']

                        # 稼動率橫向長條圖（單一藍色，無基準線）
                        df_u = df_items_view.dropna(subset=['設備稼動率(%)']).copy()
                        if not df_u.empty:
                            fig_iu = px.bar(
                                df_u,
                                x='設備稼動率(%)',
                                y='標籤',
                                orientation='h',
                                text='設備稼動率(%)',
                                title=f"{ym_str} 各品項設備稼動率 (%)",
                                height=max(320, len(df_u) * 32 + 90)
                            )
                            fig_iu.update_traces(texttemplate='%{text:.1f}%', textposition='outside', marker_color='#3498DB')
                            fig_iu.update_yaxes(autorange="reversed", title_text="")
                            fig_iu.update_xaxes(range=[0, max(105, df_u['設備稼動率(%)'].max() * 1.18 + 5)])
                            fig_iu.update_layout(margin=dict(t=50, b=30, l=10, r=40))
                            st.plotly_chart(fig_iu, use_container_width=True)

                        # 產出率橫向長條圖（單一青綠色，無基準線）
                        df_y = df_items_view.dropna(subset=['產品產出率(%)']).copy()
                        if not df_y.empty:
                            fig_iy = px.bar(
                                df_y,
                                x='產品產出率(%)',
                                y='標籤',
                                orientation='h',
                                text='產品產出率(%)',
                                title=f"{ym_str} 各品項產品產出率 (%)",
                                height=max(320, len(df_y) * 32 + 90)
                            )
                            fig_iy.update_traces(texttemplate='%{text:.1f}%', textposition='outside', marker_color='#26A69A')
                            fig_iy.update_yaxes(autorange="reversed", title_text="")
                            fig_iy.update_xaxes(range=[0, max(105, df_y['產品產出率(%)'].max() * 1.18 + 5)])
                            fig_iy.update_layout(margin=dict(t=50, b=30, l=10, r=40))
                            st.plotly_chart(fig_iy, use_container_width=True)

            # --------------------------------------------------
            # 三、當月停機與非生產時數統計（分組、分設備類別）
            # --------------------------------------------------
            st.markdown("---")
            st.subheader(f"三、 {ym_str} 停機與非生產時數統計")

            def build_downtime_summary(sub_df, exclude_changeover=False):
                rows = []
                types_to_show = [
                    t for t in ALL_INTERRUPT_TYPES
                    if not (exclude_changeover and t == "換線作業停機 1837-946" and len(sub_df[sub_df['作業類型'] == t]) == 0)
                ]
                abn_cnt, abn_hrs, pln_cnt, pln_hrs = 0, 0.0, 0, 0.0
                for t_name in types_to_show:
                    group_label = "異常停機" if t_name in ABNORMAL_DOWNTIME_TYPES else "計畫性清洗／用餐"
                    g = sub_df[sub_df['作業類型'] == t_name]
                    cnt = int(len(g))
                    hrs = float(g['_hours'].sum()) if not g.empty else 0.0
                    if group_label == "異常停機":
                        abn_cnt += cnt
                        abn_hrs += hrs
                    else:
                        pln_cnt += cnt
                        pln_hrs += hrs
                    rows.append({
                        '類別': group_label,
                        '作業類型(原因)': t_name,
                        '發生次數': cnt,
                        '總時數(H)': round(hrs, 2)
                    })
                return pd.DataFrame(rows), abn_cnt, round(abn_hrs, 2), pln_cnt, round(pln_hrs, 2)

            dt_line_src = df_m[(df_m['設備類別'] == '生產線') & (df_m['作業類型'].isin(ALL_INTERRUPT_TYPES))]
            dt_ster_src = df_m[(df_m['設備類別'] == '殺菌機') & (df_m['作業類型'].isin(ALL_INTERRUPT_TYPES))]

            df_dt_line, l_abn_c, l_abn_h, l_pln_c, l_pln_h = build_downtime_summary(dt_line_src, exclude_changeover=False)
            df_dt_ster, s_abn_c, s_abn_h, s_pln_c, s_pln_h = build_downtime_summary(dt_ster_src, exclude_changeover=True)

            dt_col1, dt_col2 = st.columns(2)
            with dt_col1:
                st.markdown("**🏭 生產線（4 條產線合計）**")
                m1, m2 = st.columns(2)
                m1.metric("異常停機", f"{l_abn_h:.2f} H", delta=f"{l_abn_c} 次", delta_color="off")
                m2.metric("計畫性清洗／用餐", f"{l_pln_h:.2f} H", delta=f"{l_pln_c} 次", delta_color="off")
                st.dataframe(df_dt_line, use_container_width=True, hide_index=True)
                st.download_button(
                    label="⬇️ 下載：生產線停機統計 (CSV)",
                    data=df_to_csv_bytes(df_dt_line),
                    file_name=f"{ym_str}_生產線停機統計.csv",
                    mime="text/csv",
                    key=f"dl_dt_line_{ym_str}"
                )

            with dt_col2:
                st.markdown("**🌡️ 殺菌機（3 台殺菌機合計）**")
                m3, m4 = st.columns(2)
                m3.metric("異常停機", f"{s_abn_h:.2f} H", delta=f"{s_abn_c} 次", delta_color="off")
                m4.metric("計畫性清洗／用餐", f"{s_pln_h:.2f} H", delta=f"{s_pln_c} 次", delta_color="off")
                st.dataframe(df_dt_ster, use_container_width=True, hide_index=True)
                st.download_button(
                    label="⬇️ 下載：殺菌機停機統計 (CSV)",
                    data=df_to_csv_bytes(df_dt_ster),
                    file_name=f"{ym_str}_殺菌機停機統計.csv",
                    mime="text/csv",
                    key=f"dl_dt_ster_{ym_str}"
                )

            # 停機原因分組長條圖
            df_dt_line_c = df_dt_line.assign(設備類別='生產線')
            df_dt_ster_c = df_dt_ster.assign(設備類別='殺菌機')
            df_dt_plot = pd.concat([df_dt_line_c, df_dt_ster_c], ignore_index=True)
            df_dt_plot = df_dt_plot[df_dt_plot['總時數(H)'] > 0]
            if not df_dt_plot.empty:
                fig_dt = px.bar(
                    df_dt_plot,
                    x='作業類型(原因)',
                    y='總時數(H)',
                    color='設備類別',
                    barmode='group',
                    color_discrete_map={'生產線': '#5C6BC0', '殺菌機': '#26A69A'},
                    text='總時數(H)',
                    hover_data=['類別', '發生次數'],
                    title=f"{ym_str} 各原因停機與非生產時數對比 (H)",
                    height=360
                )
                fig_dt.update_traces(texttemplate='%{text:.1f}H', textposition='outside')
                fig_dt.update_yaxes(range=[0, df_dt_plot['總時數(H)'].max() * 1.18 + 1])
                fig_dt.update_layout(xaxis_title="", margin=dict(t=50, b=30))
                st.plotly_chart(fig_dt, use_container_width=True)

            # --------------------------------------------------
            # 四、殺菌機當月處理量統計（扣除重疊並依流速重算）
            # --------------------------------------------------
            st.markdown("---")
            st.subheader(f"四、 {ym_str} 殺菌機當月處理量統計（扣除重疊並依流速重算）")

            ster_df = df_m[(df_m['設備類別'] == '殺菌機') & (df_m['作業類型'] == '產品殺菌作業')].copy()
            if not ster_df.empty:
                ster_df['_net_hours'] = ster_df.apply(
                    lambda r: calc_net_hours(r['_start_dt'], r['_end_dt'], interrupt_map.get((r['設備名稱'], r['_date_str']), [])),
                    axis=1
                )
                ster_df['_flow_rate'] = ster_df.apply(
                    lambda r: r['_rate'] if r['_rate'] > 0 else float(STERILIZER_CAPACITY.get(r['設備名稱'], 0)),
                    axis=1
                )
                ster_df['_net_vol_L'] = ster_df['_net_hours'] * ster_df['_flow_rate']
                ster_df['_net_vol_T'] = ster_df['_net_vol_L'] / 1000.0

            ster_equip_rows = []
            ster_cols = st.columns(len(STERILIZERS))
            for idx, s_name in enumerate(STERILIZERS):
                g = ster_df[ster_df['設備名稱'] == s_name] if not ster_df.empty else pd.DataFrame()
                batches = int(len(g))
                net_h = g['_net_hours'].sum() if not g.empty else 0.0
                vol_L = g['_net_vol_L'].sum() if not g.empty else 0.0
                vol_T = vol_L / 1000.0

                ster_equip_rows.append({
                    '殺菌機': s_name,
                    '殺菌批數': batches,
                    '總殺菌時數(H)': round(net_h, 2),
                    '總處理量(L)': round(vol_L, 1),
                    '總處理量(T)': round(vol_T, 2)
                })

                with ster_cols[idx]:
                    if batches > 0:
                        st.metric(
                            label=f"🌡️ {s_name}",
                            value=f"{vol_L:,.1f} L",
                            delta=f"{vol_T:,.2f} T ｜ 淨殺菌 {net_h:.2f} H",
                            delta_color="off"
                        )
                    else:
                        st.metric(label=f"⚪ {s_name}", value="0 L", delta="無殺菌紀錄", delta_color="off")

            df_ster_equip = pd.DataFrame(ster_equip_rows)
            df_se_chart = df_ster_equip[df_ster_equip['總處理量(L)'] > 0].copy()
            if not df_se_chart.empty:
                df_se_chart['顯示文字'] = df_se_chart.apply(lambda r: f"{r['總處理量(L)']:,.0f} L ({r['總處理量(T)']:,.2f} T)", axis=1)
                fig_se = px.bar(
                    df_se_chart,
                    x='殺菌機',
                    y='總處理量(L)',
                    text='顯示文字',
                    color='殺菌機',
                    title=f"{ym_str} 各殺菌機月處理量 (L / T)",
                    height=340
                )
                fig_se.update_traces(textposition='outside')
                fig_se.update_yaxes(range=[0, df_se_chart['總處理量(L)'].max() * 1.18 + 100])
                fig_se.update_layout(showlegend=False, xaxis_title="", margin=dict(t=50, b=30))
                st.plotly_chart(fig_se, use_container_width=True)

            st.dataframe(df_ster_equip, use_container_width=True, hide_index=True)
            st.download_button(
                label="⬇️ 下載：殺菌機各機台總量 (CSV)",
                data=df_to_csv_bytes(df_ster_equip),
                file_name=f"{ym_str}_殺菌機各機台總量.csv",
                mime="text/csv",
                key=f"dl_ster_equip_{ym_str}"
            )

            st.markdown("#### 📋 各殺菌品項總量表")
            if ster_df.empty:
                st.info(f"{ym_str} 尚無「產品殺菌作業」紀錄。")
            else:
                ster_prod_rows = []
                for p_name, g in ster_df.groupby('產品名稱', dropna=False):
                    if not p_name or "非" in p_name:
                        continue
                    vol_L = g['_net_vol_L'].sum()
                    ster_prod_rows.append({
                        '產品名稱': p_name,
                        '殺菌批數': int(len(g)),
                        '總殺菌時數(H)': round(g['_net_hours'].sum(), 2),
                        '總處理量(L)': round(vol_L, 1),
                        '總處理量(T)': round(vol_L / 1000.0, 2)
                    })

                if not ster_prod_rows:
                    st.info(f"{ym_str} 尚無有效的殺菌品項紀錄。")
                else:
                    df_ster_prod = pd.DataFrame(ster_prod_rows).sort_values(
                        by='總處理量(L)', ascending=False
                    ).reset_index(drop=True)

                    st.dataframe(df_ster_prod, use_container_width=True, hide_index=True)
                    st.download_button(
                        label="⬇️ 下載：殺菌品項總量 (CSV)",
                        data=df_to_csv_bytes(df_ster_prod),
                        file_name=f"{ym_str}_殺菌品項總量.csv",
                        mime="text/csv",
                        key=f"dl_ster_prod_{ym_str}"
                    )

                    df_sp_chart = df_ster_prod[df_ster_prod['總處理量(L)'] > 0].copy()
                    if not df_sp_chart.empty:
                        df_sp_chart['顯示文字'] = df_sp_chart.apply(lambda r: f"{r['總處理量(L)']:,.0f} L ({r['總處理量(T)']:,.2f} T)", axis=1)
                        fig_sp = px.bar(
                            df_sp_chart,
                            x='總處理量(L)',
                            y='產品名稱',
                            orientation='h',
                            text='顯示文字',
                            title=f"{ym_str} 各殺菌品項月處理量 (L / T)",
                            height=max(320, len(df_sp_chart) * 32 + 90)
                        )
                        fig_sp.update_traces(textposition='outside', marker_color='#26A69A')
                        fig_sp.update_yaxes(autorange="reversed", title_text="")
                        fig_sp.update_xaxes(range=[0, df_sp_chart['總處理量(L)'].max() * 1.25 + 100])
                        fig_sp.update_layout(margin=dict(t=50, b=30, l=10, r=40))
                        st.plotly_chart(fig_sp, use_container_width=True)
