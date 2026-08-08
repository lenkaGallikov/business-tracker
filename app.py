import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, timedelta
import calendar
import os
import hashlib
import base64

DB_PATH = "data/restaurant_tracker.db"
os.makedirs("data", exist_ok=True)

# Helper function to encode image to base64 for direct inline HTML rendering
def get_image_base64(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return ""

# --- CRYPTOGRAPHY ENGINE ---
def hash_password(password, salt=None):
    """Generates a secure SHA-256 hash using a random salt."""
    if salt is None:
        salt = os.urandom(16).hex()
    enc = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
    return enc.hex(), salt

def verify_password(stored_hash, stored_salt, provided_password):
    """Verifies if the entered password matches the stored database hash."""
    check_hash, _ = hash_password(provided_password, stored_salt)
    return check_hash == stored_hash


# --- DATABASE SETUP ---
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS credentials 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, password_hash TEXT, password_salt TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS financials 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, type TEXT, category TEXT, 
                      item_name TEXT, quantity INTEGER, base_amount REAL, tax_amount REAL, net_amount REAL, 
                      status TEXT, original_order_id INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS employees 
                     (name TEXT PRIMARY KEY, hourly_rate REAL, ot_multiplier REAL, standard_hours REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS attendance 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, employee_name TEXT, date TEXT, clock_in TEXT, clock_out TEXT, 
                      reg_hours REAL, ot_hours REAL, total_hours REAL, is_late TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS salary_payouts 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, employee_name TEXT, hours_covered REAL, amount_paid REAL, system_calculated REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS menu 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, course_type TEXT, item_name TEXT, price REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS rota 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, employee_name TEXT, date TEXT, start_time TEXT, allocated_hours REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS daily_budget 
                     (date TEXT PRIMARY KEY, wage_budget REAL)''')
        conn.commit()

init_db()

def run_query(query, params=()):
    try:
        with sqlite3.connect(DB_PATH) as conn:
            return pd.read_sql_query(query, conn, params=params)
    except Exception:
        return pd.DataFrame()

def execute_db(query, params=()):
    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute(query, params)
        conn.commit()

# --- STREAMLIT UI SETUP ---
st.set_page_config(page_title="EPOS Restaurant Hub", layout="wide")

# --- BRANDED FOOTER BANNER ---
logo_b64 = get_image_base64("logo.png")
logo_html = f'<img src="data:image/png;base64,{logo_b64}" style="height: 70px; border-radius: 8px; margin-bottom: 10px;" />' if logo_b64 else '💡'

st.markdown(
    f"""
    <style>
    .brand-footer {{
        position: fixed;
        left: 0;
        bottom: 0;
        width: 100%;
        background-color: #0b192c;
        color: white;
        text-align: center;
        padding: 10px 15px;
        z-index: 99999;
        border-top: 3px solid #ffcc00;
        box-shadow: 0px -4px 15px rgba(0,0,0,0.6);
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-sizing: border-box;
    }}
    .brand-info {{
        display: flex;
        align-items: center;
        gap: 15px;
    }}
    .brand-text {{
        text-align: left;
    }}
    .brand-title {{
        font-weight: bold;
        font-size: 16px;
        color: #ffffff;
        margin: 0;
    }}
    .brand-subtitle {{
        font-size: 13px;
        color: #b0c4de;
        margin: 0;
    }}
    .subscribe-btn {{
        background-color: #FF4D4D;
        color: white !important;
        padding: 8px 18px;
        text-decoration: none;
        border-radius: 6px;
        font-weight: bold;
        font-size: 14px;
        transition: transform 0.2s, background-color 0.2s;
        display: inline-block;
    }}
    .subscribe-btn:hover {{
        background-color: #FF6666;
        transform: scale(1.05);
    }}
    .main .block-container {{
        padding-bottom: 90px !important;
    }}
    </style>

    <div class="brand-footer">
        <div class="brand-info">
            {logo_html}
            <div class="brand-text">
                <p class="brand-title">Designed & Developed by The Tech Think Tank</p>
                <p class="brand-subtitle">Stay Curious and Keep On Thinking</p>
            </div>
        </div>
        <div>
            <a href="https://www.youtube.com/@the-tech-think-tank?sub_confirmation=1" target="_blank" class="subscribe-btn">
                Follow & Subscribe on YouTube
            </a>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

st.title("🍳 Restaurant EPOS Engine, Rota Planner & Analytics")

# --- INITIALIZATION AUTH CHECK ---
if "admin_authenticated" not in st.session_state:
    st.session_state["admin_authenticated"] = False

cred_df = run_query("SELECT password_hash, password_salt FROM credentials LIMIT 1")
IS_SETUP = not cred_df.empty

if not IS_SETUP:
    st.info("👋 Welcome! This appears to be your first time launching the application.")
    st.subheader("🔒 Create Your Master Admin Password")
    st.caption("This password secures your financial analytics, payroll records, and management rosters. Choose wisely.")
    
    new_pwd = st.text_input("Choose New Password", type="password", key="init_pwd")
    confirm_pwd = st.text_input("Confirm New Password", type="password", key="init_confirm_pwd")
    
    if st.button("Initialize & Lock System", type="primary", key="init_btn"):
        if not new_pwd:
            st.error("Password cannot be blank.")
        elif new_pwd != confirm_pwd:
            st.error("Passwords do not match. Please verify your typing.")
        else:
            p_hash, p_salt = hash_password(new_pwd)
            execute_db("INSERT INTO credentials (password_hash, password_salt) VALUES (?, ?)", (p_hash, p_salt))
            st.success("🎉 Master admin key created, encrypted, and written to database! Reloading...")
            st.rerun()
            
    st.stop()


def check_admin_access():
    if not st.session_state["admin_authenticated"]:
        st.subheader("🔒 Admin Access Required")
        entered_password = st.text_input("Enter Your Custom Admin Password", type="password", key=f"global_admin_pwd_{st.session_state.get('current_tab', 'default')}")
        if st.button("Unlock Management Tabs", key=f"global_admin_btn_{st.session_state.get('current_tab', 'default')}"):
            stored_creds = run_query("SELECT password_hash, password_salt FROM credentials LIMIT 1")
            if not stored_creds.empty:
                s_hash = stored_creds.iloc[0]['password_hash']
                s_salt = stored_creds.iloc[0]['password_salt']
                if verify_password(s_hash, s_salt, entered_password):
                    st.session_state["admin_authenticated"] = True
                    st.success("Access Granted!")
                    st.rerun()
                else:
                    st.error("Incorrect Password. Access Denied.")
        return False
    return True

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🧾 Log Sales & Ops (Public Floor Till)",
    "⏰ Clock, Rota & Staff Setup", 
    "📊 Menu & Budgets", 
    "💷 Payroll Auditor", 
    "📈 Performance Analytics"
])

MENU_CATEGORIES = [
    "Starters", "Chef Specials", "Burgers", "Sizzlers", "Wagyu X", "Premium Cuts", "Salads", "Sides", 
    "Mocktails", "Cold drinks", "Gourmet drinks", "Desserts"
]

# --- TAB 1: LOG SALES & OPERATIONS ---
with tab1:
    st.session_state["current_tab"] = "sales"
    st.header("Restaurant Order Processing & EPOS Tills")
    col1, col2 = st.columns([1, 1.2])
    
    with col1:
        st.subheader("Register Ticket Item")
        op_group = st.selectbox(
            "Transaction Group Type", 
            ["Sale", "Expense", "Void", "Customer Complaint (Replacement)"],
            key="t1_op_group_select"
        )
        
        date_option = st.selectbox(
            "Transaction Date Selection", 
            ["Today", "Yesterday", "Custom Date"], 
            key="entry_date_option"
        )
        if date_option == "Today":
            entry_date = datetime.today().date()
        elif date_option == "Yesterday":
            entry_date = datetime.today().date() - timedelta(days=1)
        else:
            entry_date = st.date_input("Select Custom Date", datetime.today().date(), key="custom_date_picker")

        tax_rate = st.number_input("Tax Rate / VAT Percentage (%)", min_value=0.0, value=20.0, step=1.0, key="t1_tax_rate") / 100.0
        
        # Use a consistent container to maintain static widget order
        ticket_container = st.container()
        
        with ticket_container:
            if op_group in ["Sale", "Void", "Customer Complaint (Replacement)"]:
                orig_id = None
                if op_group == "Customer Complaint (Replacement)":
                    orig_id = st.number_input(
                        "Original Order Ticket ID to Link", 
                        min_value=1, step=1, 
                        help="Enter the ID from your sales history ledger to map this loss.",
                        key="t1_orig_id_input"
                    )
                    
                sel_course = st.selectbox("Course Catalog Group", MENU_CATEGORIES, key="t1_course_select")
                menu_df = run_query("SELECT item_name, price FROM menu WHERE course_type=?", (sel_course,))
                
                if menu_df.empty:
                    st.error(f"⚠️ No items found under '{sel_course}'. Please log into the '📊 Menu & Budgets' tab to add your products first.")
                else:
                    sel_item = st.selectbox("Menu Item Select", menu_df['item_name'].tolist(), key="t1_item_select")
                    selected_rows = menu_df[menu_df['item_name'] == sel_item]
                    item_unit_price = float(selected_rows['price'].values[0]) if not selected_rows.empty else 0.0
                    qty = st.number_input("Quantity Ordered/Replaced", min_value=1, value=1, step=1, key="t1_qty_input")
                    
                    discount_type = st.selectbox(
                        "Apply Order Discount", 
                        ["None", "Student (10%)", "BlueLight (20%)", "Custom Custom Amount"],
                        key="t1_discount_select"
                    )
                    disc_pct = 0.0
                    if discount_type == "Student (10%)": disc_pct = 0.10
                    elif discount_type == "BlueLight (20%)": disc_pct = 0.20
                    
                    custom_disc = 0.0
                    if discount_type == "Custom Custom Amount":
                        custom_disc = st.number_input("Custom Discount Value (£)", min_value=0.0, value=0.0, key="t1_custom_disc_input")
                    
                    base_calc = (item_unit_price * qty) * (1.0 - disc_pct) - custom_disc
                    base_calc = max(0.0, base_calc)
                    
                    if op_group == "Void": 
                        base_calc = 0.0  
                    elif op_group == "Customer Complaint (Replacement)": 
                        base_calc = -(item_unit_price * qty * 0.30) 
                    
                    calculated_tax = base_calc * tax_rate if op_group == "Sale" else 0.0
                    final_net = base_calc - calculated_tax if op_group == "Sale" else base_calc
                    
                    st.warning(f"Estimated Impact Level: Gross Impact: £{base_calc:.2f} | Tax: £{calculated_tax:.2f} | Net: £{final_net:.2f}")
                    
                    if st.button("Post Ticket Entry", type="primary", key="t1_post_ticket_btn"):
                        execute_db("""INSERT INTO financials (date, type, category, item_name, quantity, base_amount, tax_amount, net_amount, status, original_order_id) 
                                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                   (entry_date.strftime("%Y-%m-%d"), op_group, sel_course, sel_item, qty, base_calc, calculated_tax, final_net, discount_type, orig_id))
                        st.success(f"Ticket Entry posted successfully for {entry_date.strftime('%Y-%m-%d')}.")
                        st.rerun()
            else:
                exp_cat = st.selectbox("Operating Expense Description", [
                    "Food/Ingredient Inventory", "Beverage Supplies", "Kitchen Equipment", 
                    "Rent & Lease", "Electricity & Gas", "Water Utility", "Interior Decoration"
                ], key="t1_exp_cat_select")
                exp_amt = st.number_input("Value Amount Paid Out (£)", min_value=0.0, key="t1_exp_amt_input")
                if st.button("Log Operational Expense", type="primary", key="t1_log_exp_btn"):
                    execute_db("INSERT INTO financials (date, type, category, base_amount, tax_amount, net_amount, status, original_order_id) VALUES (?, 'Expense', ?, ?, 0, ?, 'Standard', NULL)",
                               (entry_date.strftime("%Y-%m-%d"), exp_cat, -exp_amt, -exp_amt))
                    st.success(f"Expense logged for {entry_date.strftime('%Y-%m-%d')}.")
                    st.rerun()

    with col2:
        st.subheader("Live Operational Entry Stream")
        st.caption("Tip: Use the leftmost 'id' column number to delete accidental entries or use as Original Order ID reference.")
        live_df = run_query("SELECT id, date as Date, type as Type, category as Category, item_name as Item, base_amount as 'Cost/Rev (£)' FROM financials ORDER BY id DESC LIMIT 15")
        if not live_df.empty:
            st.dataframe(live_df, use_container_width=True)
        else:
            st.info("No transaction records found.")
        
        st.write("---")
        st.subheader("🗑️ Delete Faulty/Mistaken Entry")
        del_entry_id = st.number_input("Enter Transaction ID to Erase", min_value=1, step=1, key="del_trans_id")
        if st.button("Delete Transaction Record", type="secondary", key="t1_del_trans_btn"):
            check_exist = run_query("SELECT id FROM financials WHERE id=?", (del_entry_id,))
            if not check_exist.empty:
                execute_db("DELETE FROM financials WHERE id=?", (del_entry_id,))
                st.success(f"Transaction ID {del_entry_id} successfully deleted.")
                st.rerun()
            else:
                st.error(f"No entry found with ID {del_entry_id}.")

# --- TAB 2: CLOCK, ROTA & STAFF SETUP ---
with tab2:
    st.session_state["current_tab"] = "clock"
    if check_admin_access():
        st.header("Weekly Rota & Attendance Desk")
        st.subheader("👥 Employee Master Roster Profiles")
        col_emp1, col_emp2 = st.columns([1, 2])
        with col_emp1:
            st.write("**Add / Update Staff Member**")
            e_name = st.text_input("Full Name (Unique)", placeholder="e.g. John Doe", key="t2_emp_name").strip()
            e_rate = st.number_input("Standard Hourly Rate (£/hr)", min_value=0.0, value=11.44, step=0.5, key="t2_emp_rate")
            e_std = st.number_input("Standard Shift Length Max (Hours)", min_value=1.0, value=8.0, step=0.5, key="t2_emp_std")
            e_ot = st.number_input("Overtime Multiplier", min_value=1.0, value=1.5, step=0.1, key="t2_emp_ot")
            
            if st.button("Save Staff Profile", key="t2_save_emp_btn"):
                if e_name:
                    execute_db("""INSERT INTO employees (name, hourly_rate, ot_multiplier, standard_hours) 
                                  VALUES (?, ?, ?, ?) 
                                  ON CONFLICT(name) DO UPDATE SET 
                                  hourly_rate=excluded.hourly_rate, 
                                  ot_multiplier=excluded.ot_multiplier, 
                                  standard_hours=excluded.standard_hours""", 
                               (e_name, e_rate, e_ot, e_std))
                    st.success(f"Profile saved for {e_name}!")
                    st.rerun()
                else:
                    st.error("Please enter a name.")
        with col_emp2:
            st.write("**Active Roster Records**")
            df_emp = run_query("SELECT name as 'Employee Name', hourly_rate as 'Base Rate (£/hr)', standard_hours as 'Regular Shift Max (Hrs)', ot_multiplier as 'OT Rate' FROM employees")
            if not df_emp.empty:
                st.dataframe(df_emp, use_container_width=True)
            else:
                st.info("No employee records yet.")
            
        st.write("---")
        col1, col2 = st.columns([1.2, 2])
        emp_query = run_query("SELECT name FROM employees")
        emp_profiles = emp_query['name'].tolist() if not emp_query.empty else []
        
        with col1:
            st.subheader("📅 Schedule a Staff Shift (Rota)")
            if not emp_profiles:
                st.info("ℹ️ Create an employee profile above first to enable scheduling selections.")
            else:
                r_name = st.selectbox("Staff Member", emp_profiles, key="rota_name")
                r_date = st.date_input("Shift Date", datetime.today(), key="rota_date")
                r_start = st.time_input("Scheduled Start Time", datetime.strptime("17:00", "%H:%M").time(), key="t2_r_start")
                r_hours = st.number_input("Allocated Hours", min_value=0.5, max_value=16.0, value=8.0, step=0.5, key="t2_r_hours")
                if st.button("Publish to Rota", key="t2_pub_rota_btn"):
                    execute_db("INSERT INTO rota (employee_name, date, start_time, allocated_hours) VALUES (?, ?, ?, ?)",
                               (r_name, r_date.strftime("%Y-%m-%d"), r_start.strftime("%H:%M"), r_hours))
                    st.success(f"Shift published for {r_name} on {r_date}")
            
            st.write("---")
            st.subheader("⏱️ Live Punch Clock")
            if not emp_profiles:
                st.info("ℹ️ Attendance tools unlock once employee roster lines exist.")
            else:
                p_name = st.selectbox("Employee Select", emp_profiles, key="punch_name")
                p_action = st.radio("Punch", ["Clock In", "Clock Out"], key="t2_p_action")
                if st.button("Submit Time Punch", key="t2_punch_btn"):
                    t_str = datetime.today().strftime("%Y-%m-%d")
                    n_str = datetime.now().strftime("%H:%M:%S")
                    if p_action == "Clock In":
                        sched = run_query("SELECT start_time FROM rota WHERE employee_name=? AND date=?", (p_name, t_str))
                        is_late = "No"
                        if not sched.empty:
                            sched_time = datetime.strptime(f"{t_str} {sched.iloc[0]['start_time']}:00", "%Y-%m-%d %H:%M:%S")
                            if datetime.now() > sched_time + timedelta(minutes=15): is_late = "Yes"
                        execute_db("INSERT INTO attendance (employee_name, date, clock_in, is_late) VALUES (?, ?, ?, ?)", (p_name, t_str, n_str, is_late))
                        st.success(f"Clocked IN. Lateness flagged: {is_late}")
                    else:
                        active = run_query("SELECT id, clock_in FROM attendance WHERE employee_name=? AND clock_out IS NULL ORDER BY id DESC LIMIT 1", (p_name,))
                        if active.empty: st.error("No active shift setup found for this user.")
                        else:
                            t_in = datetime.strptime(active.iloc[0]['clock_in'], "%H:%M:%S")
                            t_out = datetime.strptime(n_str, "%H:%M:%S")
                            tot_h = max(0.1, (t_out - t_in).total_seconds() / 3600.0)
                            execute_db("UPDATE attendance SET clock_out=?, reg_hours=?, ot_hours=0, total_hours=? WHERE id=?", (n_str, round(tot_h, 2), round(tot_h, 2), int(active.iloc[0]['id'])))
                            st.success(f"Clocked OUT. Total hours: {tot_h:.2f}")
                            st.rerun()

        with col2:
            st.subheader("📋 Current Weekly Rota Blueprint")
            rota_df = run_query("SELECT date as Date, employee_name as Staff, start_time as 'Start Time', allocated_hours as 'Allocated Hrs' FROM rota ORDER BY date DESC")
            if not rota_df.empty:
                st.dataframe(rota_df, use_container_width=True)
            else:
                st.info("No shift schedules found.")
                
            st.subheader("🟢 Active Floor Shifts & Lateness Log")
            att_df = run_query("SELECT date as Date, employee_name as Staff, clock_in as 'In', clock_out as 'Out', total_hours as 'Hours', is_late as 'Late?' FROM attendance ORDER BY id DESC LIMIT 10")
            if not att_df.empty:
                st.dataframe(att_df, use_container_width=True)
            else:
                st.info("No punch clock logs found.")

# --- TAB 3: MENU & BUDGETS (ADMIN) ---
with tab3:
    st.session_state["current_tab"] = "menu"
    if check_admin_access():
        st.header("Global Configuration: Menus & Daily Wage Budgets")
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("🍴 Live Menu Management System")
            m_course = st.selectbox("Category Classification", MENU_CATEGORIES, key="menu_cat_mgr")
            m_name = st.text_input("New Item Title Name", key="t3_menu_name").strip()
            m_price = st.number_input("Base Selling Value Price (£)", min_value=0.0, value=5.0, key="t3_menu_price")
            
            if st.button("Save New Menu Item", key="t3_save_menu_btn"):
                if m_name:
                    execute_db("INSERT INTO menu (course_type, item_name, price) VALUES (?, ?, ?)", (m_course, m_name, m_price))
                    st.success(f"Added {m_name} to menu.")
                    st.rerun()
                    
            st.write("---")
            st.caption("Active Menu Listings (Select to Delete)")
            all_menu = run_query("SELECT id, course_type as Category, item_name as Name, price as 'Price (£)' FROM menu ORDER BY course_type ASC")
            if not all_menu.empty:
                st.dataframe(all_menu, use_container_width=True)
                del_id = st.number_input("Enter Menu ID number to erase", min_value=1, step=1, key="t3_del_menu_id")
                if st.button("Delete Selected Menu Item", type="secondary", key="t3_del_menu_btn"):
                    execute_db("DELETE FROM menu WHERE id=?", (del_id,))
                    st.success("Item removed from system index.")
                    st.rerun()

        with col2:
            st.subheader("💰 Daily Wage Cap Controls & Labor Budgets")
            b_date = st.date_input("Target Allocation Date", datetime.today(), key="t3_budget_date")
            b_budget = st.number_input("Target Daily Wage Cap Allowance (£)", min_value=0.0, value=200.0, key="t3_budget_amt")
            if st.button("Save Wage Budget Limit", key="t3_save_budget_btn"):
                execute_db("INSERT INTO daily_budget (date, wage_budget) VALUES (?, ?) ON CONFLICT(date) DO UPDATE SET wage_budget=excluded.wage_budget",
                           (b_date.strftime("%Y-%m-%d"), b_budget))
                st.success(f"Budget for {b_date} updated.")
                
            st.write("---")
            st.subheader("Daily Budget Financial Performance Tracker")
            b_logs = run_query("SELECT date as Date, wage_budget as 'Budget Limit (£)' FROM daily_budget ORDER BY date DESC LIMIT 10")
            if not b_logs.empty:
                st.dataframe(b_logs, use_container_width=True)

# --- TAB 4: PAYROLL AUDITOR (ADMIN) ---
with tab4:
    st.session_state["current_tab"] = "payroll"
    if check_admin_access():
        st.header("Automated Salary Calculator & Wage Disbursement")
        col1, col2 = st.columns([1, 1.5])
        emp_query = run_query("SELECT name FROM employees")
        emp_profiles = emp_query['name'].tolist() if not emp_query.empty else []
        
        with col1:
            st.subheader("Process Shift Payroll")
            if not emp_profiles:
                st.info("⚠️ Please add staff profiles in the 'Clock & Rota' setup area first.")
            else:
                pay_name = st.selectbox("Staff Target Member", emp_profiles, key="payout_sb")
                pay_date = st.date_input("Work Date Target to Settle", datetime.today(), key="t4_pay_date")
                p_date_str = pay_date.strftime("%Y-%m-%d")
                
                prof = run_query("SELECT hourly_rate, ot_multiplier FROM employees WHERE name=?", (pay_name,))
                shifts = run_query("SELECT SUM(reg_hours) as reg, is_late FROM attendance WHERE employee_name=? AND date=?", (pay_name, p_date_str))
                
                base_rate = float(prof.iloc[0]['hourly_rate']) if not prof.empty and pd.notna(prof.iloc[0]['hourly_rate']) else 0.0
                tracked_reg = float(shifts.iloc[0]['reg']) if not shifts.empty and pd.notna(shifts.iloc[0]['reg']) else 0.0
                is_late_flag = shifts.iloc[0]['is_late'] if not shifts.empty and pd.notna(shifts.iloc[0]['is_late']) else "No"
                
                system_earnings = tracked_reg * base_rate
                
                st.info(f"""
                **Payroll Analysis for {pay_name} on {p_date_str}:**
                * Total Hours Logged: {tracked_reg:.2f} Hours
                * Marked Late Today?: **{is_late_flag}**
                * **Suggested System Earnings: £{system_earnings:.2f}**
                """)
                
                pay_amount = st.number_input("Actual Amount Disbursed Out (£)", min_value=0.0, value=round(system_earnings, 2), key="t4_pay_amt")
                if st.button("Log & Settle Payout", key="t4_settle_btn"):
                    execute_db("INSERT INTO salary_payouts (date, employee_name, hours_covered, amount_paid, system_calculated) VALUES (?, ?, ?, ?, ?)",
                               (p_date_str, pay_name, tracked_reg, pay_amount, system_earnings))
                    execute_db("INSERT INTO financials (date, type, category, base_amount, tax_amount, net_amount, status, original_order_id) VALUES (?, 'Salary Paid', 'Labor Cost', ?, 0, ?, 'Standard', NULL)",
                               (p_date_str, -pay_amount, -pay_amount))
                    st.success("Payroll transaction cleared.")
                    st.rerun()

        with col2:
            st.subheader("Payroll Audits & Historic Records")
            p_df = run_query("SELECT date as Date, employee_name as Staff, hours_covered as Hours, system_calculated as 'Expected (£)', amount_paid as 'Paid (£)' FROM salary_payouts ORDER BY id DESC")
            if not p_df.empty:
                st.dataframe(p_df, use_container_width=True)

# --- TAB 5: PERFORMANCE ANALYTICS (ADMIN) ---
with tab5:
    st.session_state["current_tab"] = "analytics"
    if check_admin_access():
        st.header("Executive Restaurant Profit Analytics & Product Audits")
        
        years = [2026, 2027, 2025]
        months = list(calendar.month_name)[1:]
        
        col_sel1, col_sel2 = st.columns(2)
        with col_sel1: sel_m = st.selectbox("Primary Analysis Month", months, index=datetime.today().month - 1, key="t5_sel_m")
        with col_sel2: sel_y = st.selectbox("Primary Analysis Year", years, index=0, key="t5_sel_y")
        
        m_num = months.index(sel_m) + 1
        m_prefix = f"{sel_y}-{m_num:02d}"
        
        f_df = run_query("SELECT * FROM financials WHERE date LIKE ?", (f"{m_prefix}%",))
        
        st.subheader(f"📊 Business Dashboard: Overview for {sel_m} {sel_y}")
        if f_df.empty:
            st.info("No sales or expense metrics found for this period.")
        else:
            gross_sales = float(f_df[f_df['type'] == 'Sale']['base_amount'].sum() or 0.0)
            collected_tax = float(f_df[f_df['type'] == 'Sale']['tax_amount'].sum() or 0.0)
            
            ops_expenses = abs(float(f_df[f_df['type'] == 'Expense']['base_amount'].sum() or 0.0))
            complaints_cost = abs(float(f_df[f_df['type'] == 'Customer Complaint (Replacement)']['base_amount'].sum() or 0.0))
            labor_paid = abs(float(f_df[f_df['type'] == 'Salary Paid']['base_amount'].sum() or 0.0))
            
            total_profit = gross_sales - collected_tax - ops_expenses - complaints_cost - labor_paid
            
            budget_df = run_query("SELECT SUM(wage_budget) as allowed FROM daily_budget WHERE date LIKE ?", (f"{m_prefix}%",))
            allowed_wage_budget = float(budget_df.iloc[0]['allowed']) if not budget_df.empty and pd.notna(budget_df.iloc[0]['allowed']) else 0.0
            remaining_wage_budget = max(0.0, allowed_wage_budget - labor_paid)
            
            final_adjusted_profit = total_profit + remaining_wage_budget

            c_m1, c_m2, c_m3, c_m4 = st.columns(4)
            c_m1.metric("Gross Revenue (Total Sale)", f"£{gross_sales:,.2f}")
            c_m2.metric("Collected VAT Tax", f"£{collected_tax:,.2f}")
            c_m3.metric("Labor & Ops Costs", f"£{(ops_expenses + labor_paid + complaints_cost):,.2f}")
            c_m4.metric("Adjusted Net Profit", f"£{final_adjusted_profit:,.2f}", delta=f"£{remaining_wage_budget:.2f} Unspent Labor Savings Included")
            
            st.write("---")
            st.subheader("🚨 Month-End Customer Complaint Cost Audit")
            complaints_df = f_df[f_df['type'] == 'Customer Complaint (Replacement)']
            if not complaints_df.empty:
                st.dataframe(complaints_df[['date', 'original_order_id', 'item_name', 'quantity', 'base_amount']].rename(
                    columns={'date':'Date', 'original_order_id':'Original Ticket ID', 'item_name':'Item Name', 'quantity':'Qty', 'base_amount':'Wasted Cost Hit (£)'}
                ), use_container_width=True)
            else:
                st.info("Excellent! No food replacement complaints recorded this month.")

            st.write("---")
            st.subheader("📦 Product Sales Volume Count Report")
            sales_only = f_df[f_df['type'] == 'Sale']
            if not sales_only.empty:
                v_df = sales_only.groupby(['category', 'item_name'])['quantity'].sum().reset_index()
                v_df.columns = ['Product Group', 'Item Name', 'Units Sold Count']
                st.dataframe(v_df.sort_values(by='Units Sold Count', ascending=False), use_container_width=True)
            else:
                st.info("No item sales registered in this month.")

        st.write("---")
        st.subheader("📈 Multi-Month Performance Comparison Engines")
        
        comp_m = st.multiselect("Select Target Months to Compare Side-by-Side", months, default=["February", "March", "April", "May", "June"], key="t5_comp_m")
        if comp_m:
            comp_data = []
            for cm in comp_m:
                cm_num = months.index(cm) + 1
                cm_pref = f"{sel_y}-{cm_num:02d}"
                cm_df = run_query("SELECT item_name, quantity, type FROM financials WHERE date LIKE ?", (f"{cm_pref}%",))
                
                if not cm_df.empty:
                    sales_cm = cm_df[cm_df['type'] == 'Sale']
                    if not sales_cm.empty:
                        top_performer = sales_cm.groupby('item_name')['quantity'].sum().idxmax()
                        top_units = sales_cm.groupby('item_name')['quantity'].sum().max()
                        worst_performer = sales_cm.groupby('item_name')['quantity'].sum().idxmin()
                        worst_units = sales_cm.groupby('item_name')['quantity'].sum().min()
                        
                        comp_data.append({
                            "Month Evaluated": cm,
                            "Top Selling Menu Item": top_performer,
                            "Top Units Volume": int(top_units),
                            "Lowest Selling Menu Item": worst_performer,
                            "Lowest Units Volume": int(worst_units)
                        })
            if comp_data:
                st.dataframe(pd.DataFrame(comp_data), use_container_width=True)