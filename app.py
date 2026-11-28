
import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import secrets
import calendar
import uuid
from datetime import date, datetime
from pathlib import Path

# =====================================================
# 1. CẤU HÌNH
# =====================================================

st.set_page_config(
    page_title="FINBANK | Digital Savings",
    page_icon="🏦",
    layout="wide"
)

DB = "finbank.db"

RATES = {
    "Không kỳ hạn": 0.20,
    "1 tháng": 3.00,
    "3 tháng": 3.50,
    "6 tháng": 4.50,
    "9 tháng": 4.70,
    "12 tháng": 5.50,
    "18 tháng": 5.70,
    "24 tháng": 6.00
}

TERMS = {
    "1 tháng": 1,
    "3 tháng": 3,
    "6 tháng": 6,
    "9 tháng": 9,
    "12 tháng": 12,
    "18 tháng": 18,
    "24 tháng": 24
}

# =====================================================
# 2. GIAO DIỆN
# =====================================================

st.markdown("""
<style>
.stApp {
    background: #F3F6FA;
}
[data-testid="stSidebar"] {
    background: #102B46;
}
[data-testid="stSidebar"] * {
    color: white;
}
.main-title {
    color: #102B46;
    font-size: 32px;
    font-weight: 800;
}
.bank-card {
    background: linear-gradient(120deg,#102B46,#167D72);
    color: white;
    padding: 25px;
    border-radius: 18px;
    margin-bottom: 15px;
}
.bank-card h1 {
    color: white;
}
div[data-testid="stMetric"] {
    background: white;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #E4EAF0;
}
.stButton button {
    border-radius: 9px;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)


def money(value):
    return f"{value:,.0f} VNĐ".replace(",", ".")


def add_months(d, months):
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return d.replace(year=year, month=month, day=day)


def interest(principal, rate, days):
    return round(principal * rate / 100 * days / 365)


def date_text(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def new_id(prefix):
    return prefix + uuid.uuid4().hex[:8].upper()


# =====================================================
# 3. DATABASE
# =====================================================

def connect():
    return sqlite3.connect(DB)


def init_db():
    with connect() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            fullname TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS savings (
            id TEXT PRIMARY KEY,
            username TEXT NOT NULL,
            principal REAL NOT NULL,
            deposit_type TEXT NOT NULL,
            term TEXT NOT NULL,
            rate REAL NOT NULL,
            start_date TEXT NOT NULL,
            maturity_date TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            transaction_id TEXT NOT NULL,
            savings_id TEXT,
            transaction_type TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT,
            transaction_date TEXT NOT NULL
        )
        """)


init_db()


# =====================================================
# 4. XÁC THỰC TÀI KHOẢN
# =====================================================

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()
    return salt + "$" + hashed


def check_password(password, stored):
    salt, hashed = stored.split("$")
    return secrets.compare_digest(
        hash_password(password, salt),
        stored
    )


def register(username, password, fullname):
    try:
        with connect() as conn:
            conn.execute(
                """INSERT INTO users VALUES (?, ?, ?, ?)""",
                (
                    username,
                    hash_password(password),
                    fullname,
                    datetime.now().isoformat()
                )
            )
        return True
    except sqlite3.IntegrityError:
        return False


def login(username, password):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

    if row and check_password(password, row[1]):
        return row[2]
    return None


# =====================================================
# 5. QUẢN LÝ SỔ TIẾT KIỆM
# =====================================================

def get_savings(username):
    with connect() as conn:
        df = pd.read_sql_query(
            "SELECT * FROM savings WHERE username=?",
            conn,
            params=(username,)
        )
    return df


def create_savings(
    username, principal, deposit_type,
    term, rate, start, maturity
):
    savings_id = new_id("FB")

    with connect() as conn:
        conn.execute("""
        INSERT INTO savings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            savings_id,
            username,
            principal,
            deposit_type,
            term,
            rate,
            start.isoformat(),
            maturity.isoformat(),
            "Đang hoạt động",
            datetime.now().isoformat()
        ))

        conn.execute("""
        INSERT INTO transactions
        (username, transaction_id, savings_id,
         transaction_type, amount, description, transaction_date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            username,
            new_id("GD"),
            savings_id,
            "Gửi tiết kiệm",
            principal,
            f"Mở sổ {savings_id}",
            datetime.now().isoformat()
        ))

    return savings_id


def add_transaction(username, savings_id, kind, amount, description):
    with connect() as conn:
        conn.execute("""
        INSERT INTO transactions
        (username, transaction_id, savings_id,
         transaction_type, amount, description, transaction_date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            username,
            new_id("GD"),
            savings_id,
            kind,
            amount,
            description,
            datetime.now().isoformat()
        ))


def close_savings(username, savings_id):
    with connect() as conn:
        conn.execute("""
        UPDATE savings SET status='Đã tất toán'
        WHERE id=? AND username=?
        """, (savings_id, username))


def refresh_status(username):
    today = date.today()

    df = get_savings(username)

    with connect() as conn:
        for _, row in df.iterrows():
            if row["status"] == "Đang hoạt động":
                if date.fromisoformat(row["maturity_date"]) <= today:
                    conn.execute("""
                    UPDATE savings SET status='Đã đáo hạn'
                    WHERE id=? AND username=?
                    """, (row["id"], username))


# =====================================================
# 6. TÍNH TOÁN SỔ TIẾT KIỆM
# =====================================================

def calculate_savings(row, today=None):
    today = today or date.today()

    start = date.fromisoformat(row["start_date"])
    maturity = date.fromisoformat(row["maturity_date"])

    principal = float(row["principal"])
    rate = float(row["rate"])

    deposit_type = row["deposit_type"]

    if deposit_type == "Không kỳ hạn":
        days = max(0, (today - start).days)
        applied_rate = rate

    elif today < maturity:
        # Rút trước hạn: áp dụng lãi suất không kỳ hạn
        days = max(0, (today - start).days)
        applied_rate = RATES["Không kỳ hạn"]

    else:
        # Đã đáo hạn: tính lãi theo kỳ hạn đã cam kết
        days = (maturity - start).days
        applied_rate = rate

    earned = interest(principal, applied_rate, days)

    return {
        "days": days,
        "rate": applied_rate,
        "interest": earned,
        "total": principal + earned,
        "maturity": maturity
    }


# =====================================================
# 7. ĐĂNG NHẬP / ĐĂNG KÝ
# =====================================================

if "username" not in st.session_state:
    st.session_state.username = None

if not st.session_state.username:

    st.markdown(
        '<p class="main-title">🏦 FINBANK DIGITAL BANKING</p>',
        unsafe_allow_html=True
    )

    st.write("Hệ thống quản lý tiền gửi tiết kiệm trực tuyến")

    tab1, tab2 = st.tabs(["🔐 Đăng nhập", "📝 Đăng ký"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            submit = st.form_submit_button(
                "ĐĂNG NHẬP",
                use_container_width=True
            )

            if submit:
                fullname = login(username, password)

                if fullname:
                    st.session_state.username = username
                    st.session_state.fullname = fullname
                    st.rerun()
                else:
                    st.error("Tên đăng nhập hoặc mật khẩu không đúng.")

    with tab2:
        with st.form("register_form"):
            fullname = st.text_input("Họ và tên")
            new_username = st.text_input("Tên đăng nhập")
            new_password = st.text_input(
                "Mật khẩu",
                type="password"
            )
            confirm = st.text_input(
                "Xác nhận mật khẩu",
                type="password"
            )

            submit_register = st.form_submit_button(
                "TẠO TÀI KHOẢN",
                use_container_width=True
            )

            if submit_register:
                if not fullname or not new_username or not new_password:
                    st.error("Vui lòng điền đầy đủ thông tin.")
                elif len(new_password) < 6:
                    st.error("Mật khẩu phải có ít nhất 6 ký tự.")
                elif new_password != confirm:
                    st.error("Mật khẩu xác nhận không khớp.")
                elif register(
                    new_username.strip(),
                    new_password,
                    fullname.strip()
                ):
                    st.success("Đăng ký thành công. Hãy đăng nhập!")
                else:
                    st.error("Tên đăng nhập đã tồn tại.")

    st.stop()


# =====================================================
# 8. SIDEBAR VÀ ĐIỀU HƯỚNG
# =====================================================

username = st.session_state.username
fullname = st.session_state.fullname

refresh_status(username)

with st.sidebar:
    st.markdown("# 🏦 FINBANK")
    st.caption("SMART SAVINGS SYSTEM")
    st.divider()

    st.write(f"Xin chào, **{fullname}**")

    menu = st.radio(
        "DANH MỤC",
        [
            "🏠 Tổng quan",
            "💰 Gửi tiết kiệm",
            "📊 Tra cứu lãi suất",
            "📁 Quản lý sổ",
            "↩️ Rút tiền / Tất toán",
            "🔄 Tái tục",
            "📜 Lịch sử giao dịch"
        ]
    )

    st.divider()

    if st.button("🚪 Đăng xuất", use_container_width=True):
        st.session_state.username = None
        st.session_state.fullname = None
        st.rerun()

    st.caption("FINBANK | VERSION 2.0")


savings = get_savings(username)


# =====================================================
# 9. TRANG TỔNG QUAN
# =====================================================

if menu == "🏠 Tổng quan":

    st.markdown(
        '<p class="main-title">TỔNG QUAN TÀI CHÍNH</p>',
        unsafe_allow_html=True
    )

    st.write(f"Chào mừng bạn trở lại, {fullname}!")

    active = savings[
        savings["status"].isin(["Đang hoạt động", "Đã đáo hạn"])
    ]

    total_principal = active["principal"].sum() if len(active) else 0

    total_interest = 0
    total_receivable = 0

    for _, row in active.iterrows():
        result = calculate_savings(row)
        total_interest += result["interest"]
        total_receivable += result["total"]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Tổng tiền gốc", money(total_principal))
    c2.metric("Lãi dự kiến", money(total_interest))
    c3.metric("Tổng tiền nhận", money(total_receivable))
    c4.metric("Số sổ tiết kiệm", len(active))

    st.markdown("---")

    st.markdown("""
    <div class="bank-card">
        <p>FINBANK SAVINGS</p>
        <h1>Tiết kiệm hôm nay - Vững vàng ngày mai</h1>
        <p>Quản lý tài chính thông minh và tiện lợi.</p>
    </div>
    """, unsafe_allow_html=True)

    if len(active):
        chart_data = pd.DataFrame({
            "Loại tài sản": ["Tiền gốc", "Tiền lãi dự kiến"],
            "Giá trị": [total_principal, total_interest]
        })

        st.subheader("📊 Cơ cấu tiền gửi")
        st.bar_chart(
            chart_data.set_index("Loại tài sản")
        )

        st.subheader("📌 Danh sách sổ tiết kiệm")

        display = active[[
            "id", "principal", "term", "rate",
            "maturity_date", "status"
        ]].copy()

        display.columns = [
            "Mã sổ", "Tiền gốc", "Kỳ hạn",
            "Lãi suất (%)", "Ngày đáo hạn", "Trạng thái"
        ]

        st.dataframe(display, use_container_width=True, hide_index=True)
    else:
        st.info("Bạn chưa có sổ tiết kiệm nào.")


# =====================================================
# 10. GỬI TIẾT KIỆM
# =====================================================

elif menu == "💰 Gửi tiết kiệm":

    st.markdown(
        '<p class="main-title">MỞ SỔ TIẾT KIỆM</p>',
        unsafe_allow_html=True
    )

    st.write("Nhập thông tin để mở một khoản tiền gửi mới.")

    with st.form("deposit_form"):

        principal = st.number_input(
            "Số tiền gửi (VNĐ)",
            min_value=100000,
            value=100000000,
            step=1000000
        )

        deposit_type = st.radio(
            "Hình thức gửi",
            ["Có kỳ hạn", "Không kỳ hạn"],
            horizontal=True
        )

        if deposit_type == "Có kỳ hạn":
            term = st.selectbox(
                "Chọn kỳ hạn",
                list(TERMS.keys())
            )
            rate = RATES[term]
            months = TERMS[term]
            start = date.today()
            maturity = add_months(start, months)
        else:
            term = "Không kỳ hạn"
            rate = RATES["Không kỳ hạn"]
            start = date.today()
            maturity = date.max

        st.info(f"Lãi suất áp dụng: {rate}%/năm")

        submitted = st.form_submit_button(
            "MỞ SỔ TIẾT KIỆM",
            use_container_width=True
        )

    if submitted:

        if principal <= 0:
            st.error("Số tiền gửi không hợp lệ.")
        else:
            savings_id = create_savings(
                username,
                principal,
                deposit_type,
                term,
                rate,
                start,
                maturity
            )

            st.session_state.last_savings = savings_id
            st.success("Mở sổ tiết kiệm thành công!")

    # Hiển thị kết quả tính toán cho khách hàng
    st.divider()
    st.subheader("🧮 MÔ PHỎNG TIỀN NHẬN ĐƯỢC")

    sim_type = st.selectbox(
        "Chọn loại mô phỏng",
        ["Có kỳ hạn", "Không kỳ hạn"],
        key="sim_type"
    )

    sim_principal = st.number_input(
        "Số tiền muốn mô phỏng (VNĐ)",
        min_value=100000,
        value=100000000,
        step=1000000,
        key="sim_principal"
    )

    if sim_type == "Có kỳ hạn":
        sim_term = st.selectbox(
            "Kỳ hạn mô phỏng",
            list(TERMS.keys()),
            key="sim_term"
        )
        sim_rate = RATES[sim_term]
        sim_days = (
            add_months(date.today(), TERMS[sim_term])
            - date.today()
        ).days
    else:
        sim_days = st.number_input(
            "Số ngày gửi",
            min_value=1,
            max_value=3650,
            value=30,
            key="sim_days"
        )
        sim_rate = RATES["Không kỳ hạn"]

    sim_interest = interest(
        sim_principal,
        sim_rate,
        sim_days
    )

    sim_total = sim_principal + sim_interest

    st.markdown(
        f"""
        <div class="bank-card">
            <p>💰 SỐ TIỀN KHÁCH HÀNG NHẬN ĐƯỢC</p>
            <h1>{money(sim_total)}</h1>
            <p>Tiền lãi dự kiến: {money(sim_interest)}</p>
        </div>
        """,
        unsafe_allow_html=True
    )

    a, b, c = st.columns(3)
    a.metric("Tiền gốc", money(sim_principal))
    b.metric("Tiền lãi", money(sim_interest))
    c.metric("Lãi suất", f"{sim_rate}%/năm")

    st.caption(
        "Kết quả mô phỏng chưa phải giao dịch thực tế. "
        "Tiền lãi được tính theo phương pháp lãi đơn, "
        "quy ước 365 ngày/năm."
    )


# =====================================================
# 11. TRA CỨU LÃI SUẤT
# =====================================================

elif menu == "📊 Tra cứu lãi suất":

    st.markdown(
        '<p class="main-title">BẢNG LÃI SUẤT TIẾT KIỆM</p>',
        unsafe_allow_html=True
    )

    df_rate = pd.DataFrame([
        {
            "Kỳ hạn": term,
            "Lãi suất (%/năm)": rate
        }
        for term, rate in RATES.items()
    ])

    st.dataframe(
        df_rate,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("📈 So sánh lãi suất")

    chart = df_rate.set_index("Kỳ hạn")
    st.bar_chart(chart)

    st.warning(
        "Lãi suất trong ứng dụng là dữ liệu giả lập "
        "phục vụ học tập. Không đại diện cho biểu lãi suất "
        "của bất kỳ ngân hàng thực tế nào."
    )


# =====================================================
# 12. QUẢN LÝ SỔ
# =====================================================

elif menu == "📁 Quản lý sổ":

    st.markdown(
        '<p class="main-title">QUẢN LÝ SỔ TIẾT KIỆM</p>',
        unsafe_allow_html=True
    )

    if savings.empty:
        st.info("Bạn chưa có sổ tiết kiệm.")
    else:
        for _, row in savings.iterrows():

            result = calculate_savings(row)

            with st.expander(
                f"📘 {row['id']} | {money(row['principal'])} | {row['status']}"
            ):
                a, b, c = st.columns(3)

                a.metric("Tiền gốc", money(row["principal"]))
                b.metric("Lãi dự kiến", money(result["interest"]))
                c.metric("Tổng tiền nhận", money(result["total"]))

                st.write(f"**Hình thức:** {row['deposit_type']}")
                st.write(f"**Kỳ hạn:** {row['term']}")
                st.write(f"**Lãi suất:** {row['rate']}%/năm")
                st.write(f"**Ngày mở:** {date_text(row['start_date'])}")

                if row["deposit_type"] == "Có kỳ hạn":
                    st.write(
                        f"**Ngày đáo hạn:** {date_text(row['maturity_date'])}"
                    )
                else:
                    st.write("**Ngày đáo hạn:** Không xác định")


# =====================================================
# 13. RÚT TIỀN / TẤT TOÁN
# =====================================================

elif menu == "↩️ Rút tiền / Tất toán":

    st.markdown(
        '<p class="main-title">RÚT TIỀN / TẤT TOÁN</p>',
        unsafe_allow_html=True
    )

    available = savings[
        savings["status"].isin(["Đang hoạt động", "Đã đáo hạn"])
    ]

    if available.empty:
        st.info("Không có sổ tiết kiệm có thể tất toán.")
    else:

        labels = {
            f"{r['id']} | {money(r['principal'])} | {r['term']}": r["id"]
            for _, r in available.iterrows()
        }

        selected = st.selectbox(
            "Chọn sổ tiết kiệm",
            list(labels.keys())
        )

        savings_id = labels[selected]

        row = available[available["id"] == savings_id].iloc[0]
        result = calculate_savings(row)

        today = date.today()
        maturity = date.fromisoformat(row["maturity_date"])

        is_early = (
            row["deposit_type"] == "Có kỳ hạn"
            and today < maturity
        )

        if is_early:
            st.warning(
                "Bạn đang rút trước hạn. "
                "Lãi suất sẽ được tính lại theo mức không kỳ hạn."
            )
        else:
            st.success(
                "Khoản tiền gửi đã đến hạn hoặc là tiền gửi không kỳ hạn."
            )

        st.metric(
            "SỐ TIỀN KHÁCH HÀNG THỰC NHẬN",
            money(result["total"])
        )

        st.write(f"Tiền gốc: **{money(row['principal'])}**")
        st.write(f"Tiền lãi: **{money(result['interest'])}**")
        st.write(f"Lãi suất áp dụng: **{result['rate']}%/năm**")
        st.write(f"Số ngày tính lãi: **{result['days']} ngày**")

        confirm = st.checkbox(
            "Tôi xác nhận muốn tất toán sổ tiết kiệm này."
        )

        if st.button("XÁC NHẬN TẤT TOÁN", use_container_width=True):

            if not confirm:
                st.error("Vui lòng xác nhận trước khi tất toán.")
            else:
                close_savings(username, savings_id)

                add_transaction(
                    username,
                    savings_id,
                    "Tất toán",
                    result["total"],
                    "Tất toán sổ tiết kiệm"
                )

                st.success(
                    f"Đã tất toán thành công! "
                    f"Khách hàng nhận: {money(result['total'])}"
                )

                st.rerun()


# =====================================================
# 14. TÁI TỤC
# =====================================================

elif menu == "🔄 Tái tục":

    st.markdown(
        '<p class="main-title">TÁI TỤC TIỀN GỬI</p>',
        unsafe_allow_html=True
    )

    today = date.today()

    available = savings[
        (savings["status"] == "Đã đáo hạn")
        & (savings["deposit_type"] == "Có kỳ hạn")
    ]

    if available.empty:
        st.info(
            "Chưa có sổ có kỳ hạn đã đáo hạn để tái tục."
        )
    else:

        labels = {
            f"{r['id']} | {money(r['principal'])}": r["id"]
            for _, r in available.iterrows()
        }

        selected = st.selectbox(
            "Chọn sổ muốn tái tục",
            list(labels.keys())
        )

        savings_id = labels[selected]
        row = available[available["id"] == savings_id].iloc[0]

        result = calculate_savings(row)

        st.write(f"Tiền gốc: **{money(row['principal'])}**")
        st.write(f"Tiền lãi: **{money(result['interest'])}**")
        st.metric(
            "Tổng gốc và lãi",
            money(result["total"])
        )

        renewal_type = st.radio(
            "Hình thức tái tục",
            [
                "Chỉ tái tục tiền gốc",
                "Tái tục cả gốc và lãi"
            ]
        )

        new_term = st.selectbox(
            "Chọn kỳ hạn mới",
            list(TERMS.keys())
        )

        new_principal = (
            row["principal"]
            if renewal_type == "Chỉ tái tục tiền gốc"
            else result["total"]
        )

        st.info(
            f"Số tiền mở sổ mới: {money(new_principal)}"
        )

        if st.button("XÁC NHẬN TÁI TỤC", use_container_width=True):

            new_start = today
            new_maturity = add_months(
                new_start,
                TERMS[new_term]
            )

            close_savings(username, savings_id)

            new_savings_id = create_savings(
                username,
                new_principal,
                "Có kỳ hạn",
                new_term,
                RATES[new_term],
                new_start,
                new_maturity
            )

            if result["interest"] > 0 and renewal_type == "Tái tục cả gốc và lãi":
                add_transaction(
                    username,
                    savings_id,
                    "Tái tục lãi",
                    result["interest"],
                    f"Chuyển lãi vào sổ {new_savings_id}"
                )

            elif result["interest"] > 0:
                add_transaction(
                    username,
                    savings_id,
                    "Nhận lãi",
                    result["interest"],
                    "Nhận lãi khi tái tục gốc"
                )

            add_transaction(
                username,
                savings_id,
                "Tái tục",
                new_principal,
                f"Tạo sổ mới {new_savings_id}"
            )

            st.success(
                f"Tái tục thành công! Mã sổ mới: {new_savings_id}"
            )

            st.rerun()


# =====================================================
# 15. LỊCH SỬ GIAO DỊCH
# =====================================================

elif menu == "📜 Lịch sử giao dịch":

    st.markdown(
        '<p class="main-title">LỊCH SỬ GIAO DỊCH</p>',
        unsafe_allow_html=True
    )

    with connect() as conn:
        history = pd.read_sql_query(
            """
            SELECT transaction_id AS 'Mã giao dịch',
                   savings_id AS 'Mã sổ',
                   transaction_type AS 'Loại giao dịch',
                   amount AS 'Số tiền (VNĐ)',
                   description AS 'Nội dung',
                   transaction_date AS 'Thời gian'
            FROM transactions
            WHERE username=?
            ORDER BY id DESC
            """,
            conn,
            params=(username,)
        )

    if history.empty:
        st.info("Bạn chưa có giao dịch nào.")
    else:

        st.metric("Tổng giao dịch", len(history))

        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True
        )

        csv = history.to_csv(
            index=False
        ).encode("utf-8-sig")

        st.download_button(
            "⬇️ TẢI LỊCH SỬ GIAO DỊCH",
            csv,
            "finbank_history.csv",
            "text/csv"
        )


# =====================================================
# 16. FOOTER
# =====================================================

st.divider()

st.markdown(
    """
    <center style="color:gray">
    🏦 FINBANK DIGITAL BANKING<br>
    Smart Savings Management System<br>
    © 2026 FINBANK | Educational Demo
    </center>
    """,
    unsafe_allow_html=True
)
