import streamlit as st
from datetime import datetime, time, date, timezone, timedelta
from typing import List, Dict, Optional
import pandas as pd
import hashlib
import os

WIB_TZ = timezone(timedelta(hours=7))

def now_wib() -> datetime:
    return datetime.now(WIB_TZ)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "patients.csv")


# Simple in-memory storage. In a real app, use a DB.
EXPECTED_COLUMNS = [
    "queue","name","age","gender","address","complaint","phone","doctor_type","created_at","status"
]

def ensure_csv_exists_and_valid() -> None:
    # Create file with headers if missing or invalid
    if not os.path.exists(CSV_FILE):
        df = pd.DataFrame(columns=EXPECTED_COLUMNS)
        df.to_csv(CSV_FILE, index=False)
        return
    try:
        df = pd.read_csv(CSV_FILE, nrows=1)
        # If columns missing or wrong order, rewrite headers preserving data if possible
        missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
        if missing:
            try:
                full_df = pd.read_csv(CSV_FILE)
            except Exception:
                full_df = pd.DataFrame(columns=EXPECTED_COLUMNS)
            for c in EXPECTED_COLUMNS:
                if c not in full_df.columns:
                    full_df[c] = None
            full_df = full_df[EXPECTED_COLUMNS]
            full_df.to_csv(CSV_FILE, index=False)
    except Exception:
        # If unreadable, recreate with headers
        pd.DataFrame(columns=EXPECTED_COLUMNS).to_csv(CSV_FILE, index=False)

def load_patients_from_csv() -> List[Dict]:
    ensure_csv_exists_and_valid()
    try:
        df = pd.read_csv(CSV_FILE)
        records: List[Dict] = []
        for _, row in df.iterrows():
            try:
                created_at = datetime.fromisoformat(str(row.get("created_at"))).astimezone(WIB_TZ)
            except Exception:
                try:
                    created_at = datetime.strptime(str(row.get("created_at")), "%Y-%m-%d %H:%M:%S").replace(tzinfo=WIB_TZ)
                except Exception:
                    created_at = now_wib()
            records.append({
                "queue": int(row.get("queue", 0)),
                "name": str(row.get("name", "")),
                "age": int(row.get("age", 0)),
                "gender": str(row.get("gender", "")),
                "address": str(row.get("address", "")),
                "complaint": str(row.get("complaint", "")),
                "phone": str(row.get("phone", "")),
                "doctor_type": str(row.get("doctor_type", "Dokter Umum")),
                "created_at": created_at,
                "status": str(row.get("status", "Menunggu")),
            })
        return records
    except Exception:
        return []

def save_patients_to_csv(patients: List[Dict]) -> None:
    if not patients:
        # Write empty file with headers for consistency
        df = pd.DataFrame(columns=EXPECTED_COLUMNS)
        df.to_csv(CSV_FILE, index=False)
        return
    df = pd.DataFrame([
        {
            "queue": p.get("queue", 0),
            "name": p.get("name", ""),
            "age": p.get("age", 0),
            "gender": p.get("gender", ""),
            "address": p.get("address", ""),
            "complaint": p.get("complaint", ""),
            "phone": p.get("phone", ""),
            "doctor_type": p.get("doctor_type", "Dokter Umum"),
            "created_at": (p.get("created_at") or now_wib()).astimezone(WIB_TZ).strftime("%Y-%m-%d %H:%M:%S"),
            "status": p.get("status", "Menunggu"),
        }
        for p in patients
    ])
    df.to_csv(CSV_FILE, index=False)

if "patients" not in st.session_state:
    st.session_state.patients = load_patients_from_csv()
if "last_queue_number" not in st.session_state:
    st.session_state.last_queue_number = max([p.get("queue", 0) for p in st.session_state.patients], default=0)

# Authentication system
if "user_role" not in st.session_state:
    st.session_state.user_role = None
if "is_logged_in" not in st.session_state:
    st.session_state.is_logged_in = False
if "username" not in st.session_state:
    st.session_state.username = None
if "user_registered_today" not in st.session_state:
    st.session_state.user_registered_today = False

# Default credentials (in real app, use secure database)
ADMIN_CREDENTIALS = {
    "admin": "admin123",  # username: password
    "dokter": "dokter123"
}

def hash_password(password: str) -> str:
    """Simple password hashing"""
    return hashlib.sha256(password.encode()).hexdigest()

def authenticate_user(username: str, password: str, role: str) -> bool:
    """Authenticate user based on role"""
    if role == "admin":
        return username in ADMIN_CREDENTIALS and ADMIN_CREDENTIALS[username] == password
    elif role == "pasien":
        # Pasien tidak perlu password, hanya nama
        return len(username.strip()) > 0
    return False

def login_user(username: str, role: str):
    """Login user with role"""
    st.session_state.is_logged_in = True
    st.session_state.user_role = role
    st.session_state.username = username

def logout_user():
    """Logout current user"""
    st.session_state.is_logged_in = False
    st.session_state.user_role = None
    st.session_state.username = None
    st.session_state.user_registered_today = False

def check_user_registered_today() -> bool:
    """Check if current user has already registered today"""
    if not st.session_state.is_logged_in or not st.session_state.username:
        return False
    
    # Check session state first (faster)
    if st.session_state.user_registered_today:
        return True
    
    # Also check patient records for verification
    today = now_wib().date()
    user_queues = [p for p in st.session_state.patients 
                  if p["name"].lower() == st.session_state.username.lower() 
                  and p["created_at"].astimezone(WIB_TZ).date() == today
                  and p.get("status") != "Batal"]
    
    # Update session state based on actual records
    st.session_state.user_registered_today = len(user_queues) > 0
    return st.session_state.user_registered_today

def show_login_page():
    """Display login page"""
    st.title("🩺 Klinik Permata - Login")
    st.markdown("---")
    
    # Hero / Intro with enhanced design
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, #ff6b9d 0%, #c44569 50%, #f8b500 100%); padding: 25px 30px; border-radius: 20px; box-shadow: 0 8px 32px rgba(255, 107, 157, 0.3); margin-bottom: 20px;">
          <h1 style="margin: 0 0 10px 0; color: white; text-align: center; font-size: 2.5em; text-shadow: 2px 2px 4px rgba(0,0,0,0.3);">
            🏥 Klinik Permata
          </h1>
          <p style="margin: 0 0 15px 0; color: white; font-size: 18px; text-align: center; font-weight: 500;">
            Layanan Kesehatan Terpercaya untuk Keluarga Anda
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    # Services highlight
    st.markdown(
        """
        <div style="background: linear-gradient(90deg, #ffeff7 0%, #f7f3ff 100%); padding: 20px; border: 2px solid #ffc1dd; border-radius: 15px; margin-bottom: 20px;">
          <h2 style="margin: 0 0 15px 0; color: #b3125b; text-align: center;">🩺 Layanan Kesehatan Lengkap</h2>
          <div style="display: flex; justify-content: space-around; align-items: center; flex-wrap: wrap;">
            <div style="text-align: center; margin: 10px; padding: 15px; background: white; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); min-width: 200px;">
              <div style="font-size: 3em; margin-bottom: 10px;">👨‍⚕️</div>
              <h3 style="margin: 0 0 5px 0; color: #b3125b;">Dokter Umum</h3>
              <p style="margin: 0; color: #6b1d3f; font-size: 14px;">Konsultasi kesehatan umum<br>dan pemeriksaan rutin</p>
            </div>
            <div style="text-align: center; margin: 10px; padding: 15px; background: white; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); min-width: 200px;">
              <div style="font-size: 3em; margin-bottom: 10px;">🦷</div>
              <h3 style="margin: 0 0 5px 0; color: #b3125b;">Dokter Gigi</h3>
              <p style="margin: 0; color: #6b1d3f; font-size: 14px;">Perawatan gigi dan mulut<br>untuk semua usia</p>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Enhanced information cards
    st.markdown(
        """
        <div style="margin: 20px 0;">
          <h2 style="text-align: center; color: #b3125b; margin-bottom: 20px;">📋 Informasi Penting Klinik</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    colh1, colh2, colh3 = st.columns(3)
    with colh1:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%); border: 2px solid #ff6b9d; border-radius: 15px; padding: 20px; box-shadow: 0 6px 20px rgba(255, 107, 157, 0.2); height: 100%;">
              <div style="font-weight: 700; color: #b3125b; font-size: 18px; margin-bottom: 15px; text-align: center;">
                🕗 Jam Operasional Klinik
              </div>
              <div style="color: #6b1d3f; line-height: 1.6;">
                <div style="margin-bottom: 8px; padding: 8px; background: rgba(255,255,255,0.7); border-radius: 8px;">
                  <strong>Senin–Jumat:</strong><br>
                  <span style="font-size: 16px; color: #b3125b;">08.00–20.00</span>
                </div>
                <div style="margin-bottom: 8px; padding: 8px; background: rgba(255,255,255,0.7); border-radius: 8px;">
                  <strong>Sabtu:</strong><br>
                  <span style="font-size: 16px; color: #b3125b;">08.00–14.00</span>
                </div>
                <div style="padding: 8px; background: rgba(255,255,255,0.7); border-radius: 8px;">
                  <strong>Minggu & Tanggal Merah:</strong><br>
                  <span style="font-size: 16px; color: #e74c3c;">Tutup</span>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with colh2:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%); border: 2px solid #ff6b9d; border-radius: 15px; padding: 20px; box-shadow: 0 6px 20px rgba(255, 107, 157, 0.2); height: 100%;">
              <div style="font-weight: 700; color: #b3125b; font-size: 18px; margin-bottom: 15px; text-align: center;">
                📝 Jam Pendaftaran
              </div>
              <div style="color: #6b1d3f; line-height: 1.6;">
                <div style="margin-bottom: 8px; padding: 8px; background: rgba(255,255,255,0.7); border-radius: 8px;">
                  <strong>Senin–Jumat:</strong><br>
                  <span style="font-size: 14px; color: #b3125b;">Pagi: 06.00–08.30</span><br>
                  <span style="font-size: 14px; color: #b3125b;">Siang: 12.00–14.30</span>
                </div>
                <div style="padding: 8px; background: rgba(255,255,255,0.7); border-radius: 8px;">
                  <strong>Sabtu:</strong><br>
                  <span style="font-size: 14px; color: #b3125b;">06.00–09.30</span><br>
                  <span style="font-size: 12px; color: #e74c3c;">(siang tutup)</span>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with colh3:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%); border: 2px solid #ff6b9d; border-radius: 15px; padding: 20px; box-shadow: 0 6px 20px rgba(255, 107, 157, 0.2); height: 100%;">
              <div style="font-weight: 700; color: #b3125b; font-size: 18px; margin-bottom: 15px; text-align: center;">
                ⏰ Kebijakan Keterlambatan
              </div>
              <div style="color: #6b1d3f; line-height: 1.6; text-align: center;">
                <div style="padding: 12px; background: rgba(255,255,255,0.7); border-radius: 8px; border-left: 4px solid #e74c3c;">
                  <strong>⚠️ Perhatian Penting:</strong><br><br>
                  Jika nomor Anda <strong>sudah dipanggil</strong> namun <strong>datang terlambat</strong>, sistem akan memindahkan nomor Anda <strong>ke antrean paling akhir</strong> secara otomatis.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Enhanced login section
    st.markdown(
        """
        <div style="margin: 30px 0;">
          <h2 style="text-align: center; color: #b3125b; margin-bottom: 30px;">🔐 Akses Sistem</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    # Create two columns for different login types
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 25px; border-radius: 20px; box-shadow: 0 8px 32px rgba(102, 126, 234, 0.3); margin-bottom: 20px;">
              <h3 style="color: white; text-align: center; margin: 0 0 10px 0; font-size: 24px;">👨‍⚕️ Login Admin</h3>
              <p style="color: rgba(255,255,255,0.9); text-align: center; margin: 0; font-size: 14px;">Untuk admin dan dokter</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
        with st.form("admin_login"):
            admin_username = st.text_input("Username Admin", placeholder="admin atau dokter", key="admin_user")
            admin_password = st.text_input("Password", type="password", placeholder="Masukkan password", key="admin_pass")
            admin_submit = st.form_submit_button("🔑 Login sebagai Admin", use_container_width=True)
            
        if admin_submit:
            if authenticate_user(admin_username, admin_password, "admin"):
                login_user(admin_username, "admin")
                st.success(f"🎉 Selamat datang, {admin_username}!")
                st.rerun()
            else:
                st.error("❌ Username atau password salah!")
    
    with col2:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); padding: 25px; border-radius: 20px; box-shadow: 0 8px 32px rgba(240, 147, 251, 0.3); margin-bottom: 20px;">
              <h3 style="color: white; text-align: center; margin: 0 0 10px 0; font-size: 24px;">👤 Akses Pasien</h3>
              <p style="color: rgba(255,255,255,0.9); text-align: center; margin: 0; font-size: 14px;">Untuk pendaftaran dan melihat antrean</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
        with st.form("patient_login"):
            patient_name = st.text_input("Nama Anda", placeholder="Masukkan nama lengkap", key="patient_name")
            patient_submit = st.form_submit_button("🏥 Masuk sebagai Pasien", use_container_width=True)
            
        if patient_submit:
            if authenticate_user(patient_name, "", "pasien"):
                login_user(patient_name, "pasien")
                st.success(f"🎉 Selamat datang, {patient_name}!")
                st.rerun()
            else:
                st.error("❌ Nama tidak boleh kosong!")
    
    # Enhanced credentials info (hide admin/dokter credentials; show only patient info)
    st.markdown("---")
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%); padding: 20px; border-radius: 15px; border: 2px solid #ff6b9d; margin-top: 20px;">
          <h3 style="color: #b3125b; text-align: center; margin: 0 0 15px 0;">ℹ️ Informasi Login</h3>
          <div style="display: flex; justify-content: center; flex-wrap: wrap;">
            <div style="background: white; padding: 15px; border-radius: 10px; margin: 5px; min-width: 260px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); text-align: center;">
              <h4 style="color: #b3125b; margin: 0 0 10px 0;">👤 Akses Pasien</h4>
              <p style="margin: 5px 0; color: #6b1d3f;">Masukkan <strong>nama lengkap</strong> Anda untuk mendaftar dan melihat antrean.</p>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def show_admin_interface():
    """Display admin interface with full control"""
    # Header with logout
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("🩺 Admin Panel - Klinik Permata")
        st.caption(f"Selamat datang, {st.session_state.username}")
    with col2:
        if st.button("Logout", use_container_width=True):
            logout_user()
            st.rerun()
    
    st.markdown("---")
    
    # Sidebar for admin actions
    with st.sidebar:
        st.header("🔧 Aksi Admin")
        
        # Quick stats
        total_patients = len(st.session_state.patients)
        waiting = len([p for p in st.session_state.patients if p["status"] == "Menunggu"])
        called = len([p for p in st.session_state.patients if p["status"] == "Dipanggil"])
        finished = len([p for p in st.session_state.patients if p["status"] == "Selesai"])
        
        st.metric("Total Pasien", total_patients)
        col_a, col_b = st.columns(2)
        col_a.metric("Menunggu", waiting)
        col_b.metric("Dipanggil", called)
        st.metric("Selesai", finished)
        
        st.markdown("---")
        
        if st.button("🔊 Panggil Pasien Berikutnya", use_container_width=True):
            next_patient = call_next_patient()
            if next_patient:
                st.success(f"Memanggil antrean {next_patient['queue']} - {next_patient['name']}")
            else:
                st.info("Tidak ada pasien menunggu.")

        with st.expander("🔍 Cari / Kelola Pasien"):
            search = st.text_input("Cari nama / no. telepon / alamat")
            doctor_filter = st.selectbox("Filter Dokter", ["Semua", "Dokter Umum", "Dokter Gigi"])
            if search or doctor_filter != "Semua":
                results = st.session_state.patients
                if search:
                    results = [p for p in results if search.lower() in str(p).lower()]
                if doctor_filter != "Semua":
                    results = [p for p in results if p.get("doctor_type", "Dokter Umum") == doctor_filter]
                st.write(f"Ditemukan {len(results)} hasil")
                if results:
                    render_responsive_table(patients_to_dataframe(results))

def show_patient_interface():
    """Display patient interface with limited access"""
    # Header with logout
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("🩺 Portal Pasien - Klinik Permata")
        st.caption(f"Selamat datang, {st.session_state.username}")
    with col2:
        if st.button("Logout", use_container_width=True):
            logout_user()
            st.rerun()
    
    st.markdown("---")
    
    # Patient sidebar - limited info
    with st.sidebar:
        st.header("📋 Info Antrean")
        
        # Show current queue status
        waiting = [p for p in st.session_state.patients if p["status"] == "Menunggu"]
        called = [p for p in st.session_state.patients if p["status"] == "Dipanggil"]
        
        if waiting:
            st.info(f"Pasien menunggu: {len(waiting)} orang")
            next_queue = min(p["queue"] for p in waiting)
            st.info(f"Antrean berikutnya: No. {next_queue}")
        else:
            st.success("Tidak ada antrean menunggu")
            
        if called:
            current_called = called[0]["queue"]
            st.warning(f"Sedang dipanggil: No. {current_called}")
        
        # Show user's queue if registered today
        user_queues = [p for p in st.session_state.patients 
                      if p["name"].lower() == st.session_state.username.lower() 
                      and p["created_at"].date() == datetime.now().date()]
        
        if user_queues:
            st.markdown("---")
            st.subheader("🎫 Nomor Antrean Anda")
            for queue in user_queues:
                status_color = {
                    "Menunggu": "🟡",
                    "Dipanggil": "🟢", 
                    "Selesai": "✅",
                    "Batal": "❌"
                }
                registration_time = queue['created_at'].astimezone(WIB_TZ).strftime("%d-%m-%Y %H:%M")
                doctor_icon = "👨‍⚕️" if queue.get("doctor_type", "Dokter Umum") == "Dokter Umum" else "🦷"
                st.info(
                    f"{status_color.get(queue['status'], '⚪')} **No. {queue['queue']}** - {queue['status']}\n\n"
                    f"{doctor_icon} **Dokter:** {queue.get('doctor_type', 'Dokter Umum')}\n\n"
                    f"📅 Daftar: {registration_time}"
                )


def generate_queue_number() -> int:
    st.session_state.last_queue_number += 1
    return st.session_state.last_queue_number


def add_patient(
    name: str,
    age: int,
    gender: str,
    address: str,
    complaint: str,
    phone: Optional[str],
    doctor_type: str,
) -> Dict:
    patient = {
        "queue": generate_queue_number(),
        "name": name.strip(),
        "age": age,
        "gender": gender,
        "address": address.strip(),
        "complaint": complaint.strip(),
        "phone": (phone or "").strip(),
        "doctor_type": doctor_type,
        "created_at": now_wib(),
        "status": "Menunggu",  # Menunggu | Dipanggil | Selesai | Batal
    }
    st.session_state.patients.append(patient)
    save_patients_to_csv(st.session_state.patients)
    return patient


def is_public_holiday(check_date: Optional[date] = None) -> bool:
    # Placeholder list; integrate with holiday API/CSV as needed
    holidays: set[date] = set()
    d = check_date or now_wib().date()
    return d in holidays


def is_clinic_open(current_dt: Optional[datetime] = None) -> bool:
    dt = current_dt or now_wib()
    d = dt.date()
    if is_public_holiday(d):
        return False
    weekday = dt.weekday()  # 0=Mon .. 6=Sun
    t = dt.time()
    if weekday == 6:
        return False  # Sunday closed
    if weekday == 5:
        return time(8, 0) <= t <= time(14, 0)  # Saturday 08:00-14:00
    return time(8, 0) <= t <= time(20, 0)  # Mon-Fri 08:00-20:00


def is_registration_open(current_dt: Optional[datetime] = None) -> bool:
    dt = current_dt or now_wib()
    if is_public_holiday(dt.date()):
        return False
    weekday = dt.weekday()
    t = dt.time()
    if weekday == 6:
        return False  # Sunday closed
    if weekday == 5:
        return time(6, 0) <= t <= time(9, 30)  # Saturday registration: 06:00-09:30
    # Mon-Fri registration: morning 06:00-08:30, noon 12:00-14:30
    return (time(6, 0) <= t <= time(8, 30)) or (time(12, 0) <= t <= time(14, 30))


def registration_status_text(current_dt: Optional[datetime] = None) -> str:
    dt = current_dt or now_wib()
    t = dt.time()
    d = dt.date()
    weekday = dt.weekday()
    if is_public_holiday(d):
        return "Tanggal merah: Klinik & pendaftaran tutup. Buka hari kerja berikutnya."
    if weekday == 6:
        return "Hari Minggu: Klinik & pendaftaran tutup. Buka Senin."
    if is_registration_open(dt):
        if weekday == 5:
            return "Pendaftaran SEDANG DIBUKA. Sabtu: 06.00–09.30 (siang tutup)."
        return "Pendaftaran SEDANG DIBUKA. Senin–Jumat: Pagi 06.00–08.30 dan Siang 12.00–14.30."
    # Next window info
    if weekday == 5:
        if t < time(6, 0):
            return "Pendaftaran belum dibuka. Sabtu buka 06.00–09.30."
        if t > time(9, 30):
            return "Pendaftaran Sabtu telah berakhir. Buka kembali Senin pukul 06.00."
        return "Pendaftaran tidak tersedia saat ini."
    # Weekdays
    if t < time(6, 0):
        return "Pendaftaran belum dibuka. Sesi berikutnya: Pagi 06.00–08.30."
    if time(8, 30) < t < time(12, 0):
        return "Pendaftaran tutup sementara. Sesi berikutnya: Siang 12.00–14.30."
    if t > time(14, 30):
        return "Pendaftaran hari ini telah berakhir. Buka kembali besok pukul 06.00."
    return "Pendaftaran tidak tersedia saat ini."


# Kuota per sesi (TOTAL semua pasien, semua jenis dokter)
# Senin–Jumat: Pagi 10, Siang 15; Sabtu (06.00–09.30): 25
SESSION_LIMITS = {
    "pagi": 10,
    "siang": 15,
    "sabtu": 25,
}


def get_session_label(current_dt: Optional[datetime] = None) -> Optional[str]:
    dt = current_dt or now_wib()
    weekday = dt.weekday()
    t = dt.time()
    if weekday == 6:
        return None
    if weekday == 5:  # Saturday
        if time(6, 0) <= t <= time(9, 30):
            return "sabtu"
        return None
    if time(6, 0) <= t <= time(8, 30):
        return "pagi"
    if time(12, 0) <= t <= time(14, 30):
        return "siang"
    return None


def is_time_in_session(t: time, session_label: str) -> bool:
    if session_label == "pagi":
        return time(6, 0) <= t <= time(8, 30)
    if session_label == "siang":
        return time(12, 0) <= t <= time(14, 30)
    if session_label == "sabtu":
        return time(6, 0) <= t <= time(9, 30)
    return False


def count_today_registrations_for_session(session_label: str, current_dt: Optional[datetime] = None) -> int:
    dt = current_dt or now_wib()
    today = dt.date()
    count = 0
    for p in st.session_state.patients:
        if (
            p["created_at"].date() == today
            and is_time_in_session(p["created_at"].time(), session_label)
            and p.get("status") != "Batal"
        ):
            count += 1
    return count


def remaining_quota_for_session(session_label: str, current_dt: Optional[datetime] = None) -> int:
    limit_val = SESSION_LIMITS.get(session_label, 0)
    used = count_today_registrations_for_session(session_label, current_dt)
    return max(0, limit_val - used)


def quota_status_text(current_dt: Optional[datetime] = None) -> str:
    dt = current_dt or now_wib()
    if is_public_holiday(dt.date()) or dt.weekday() == 6:
        return "Klinik & pendaftaran tutup hari ini."
    
    if dt.weekday() == 5:  # Saturday
        sabtu_sisa = remaining_quota_for_session("sabtu", dt)
        return f"Kuota Sabtu (06.00–09.30): {sabtu_sisa}/25"
    
    # Weekdays
    pagi_sisa = remaining_quota_for_session("pagi", dt)
    siang_sisa = remaining_quota_for_session("siang", dt)
    return (f"Kuota Pagi (06.00–08.30): {pagi_sisa}/10\n"
            f"Kuota Siang (12.00–14.30): {siang_sisa}/15")


def next_open_window_text(current_dt: Optional[datetime] = None) -> str:
    dt = current_dt or now_wib()
    d = dt.date()
    weekday = dt.weekday()
    t = dt.time()
    if is_public_holiday(d):
        return "Hari ini tanggal merah. Klinik buka hari kerja berikutnya, pendaftaran mulai 06.00."
    if weekday == 6:
        return "Hari Minggu: Klinik tutup. Pendaftaran buka Senin pukul 06.00."
    if weekday == 5:
        if t <= time(8, 30):
            return "Jika kuota penuh, silakan coba lagi sebelum 08.30 atau datang Senin pukul 06.00."
        return "Pendaftaran Sabtu berakhir. Silakan daftar Senin pukul 06.00."
    # Weekday (Mon-Fri)
    if t <= time(8, 30):
        return "Jika kuota penuh, silakan coba pada sesi Siang (12.00–14.30) hari ini."
    if t <= time(14, 30):
        return "Jika kuota penuh, silakan daftar besok pukul 06.00."
    return "Pendaftaran hari ini berakhir. Silakan daftar besok pukul 06.00."


def is_quota_available(current_dt: Optional[datetime] = None) -> bool:
    label = get_session_label(current_dt)
    if not label:
        return False
    return remaining_quota_for_session(label, current_dt) > 0


def call_next_patient() -> Optional[Dict]:
    for patient in st.session_state.patients:
        if patient["status"] == "Menunggu":
            patient["status"] = "Dipanggil"
            save_patients_to_csv(st.session_state.patients)
            return patient
    return None


def finish_patient(queue_number: int) -> None:
    for patient in st.session_state.patients:
        if patient["queue"] == queue_number:
            patient["status"] = "Selesai"
            save_patients_to_csv(st.session_state.patients)
            return


def cancel_patient(queue_number: int) -> None:
    for patient in st.session_state.patients:
        if patient["queue"] == queue_number:
            patient["status"] = "Batal"
            save_patients_to_csv(st.session_state.patients)
            return


def move_called_patient_to_end(queue_number: int) -> Optional[Dict]:
    # Find the called patient
    target = None
    for p in st.session_state.patients:
        if p["queue"] == queue_number and p["status"] == "Dipanggil":
            target = p
            break
    if not target:
        return None
    # Assign next queue number to move to the end
    st.session_state.last_queue_number = max(
        st.session_state.last_queue_number,
        *(pp["queue"] for pp in st.session_state.patients) if st.session_state.patients else 0,
    )
    st.session_state.last_queue_number += 1
    target["queue"] = st.session_state.last_queue_number
    target["status"] = "Menunggu"
    save_patients_to_csv(st.session_state.patients)
    return target


def patients_to_dataframe(patients: List[Dict]) -> pd.DataFrame:
    rows = []
    for p in patients:
        rows.append({
            "No": p["queue"],
            "Nama": p["name"],
            "Umur": p["age"],
            "JK": p["gender"],
            "Dokter": p.get("doctor_type", "Umum"),
            "Telepon": p.get("phone") or "-",
            "Keluhan": p["complaint"],
            "Alamat": p["address"],
            "Status": p["status"],
            "Dibuat": p["created_at"].strftime("%d-%m-%Y %H:%M"),
        })
    if not rows:
        return pd.DataFrame(columns=["No", "Nama", "Umur", "JK", "Dokter", "Telepon", "Keluhan", "Alamat", "Status", "Dibuat"])
    return pd.DataFrame(rows).sort_values("No")


def pink_style(df: pd.DataFrame):
    base_bg = "#ffeaf4"
    zebra_bg = "#fff5fa"
    header_bg = "#ff7fb8"
    border = "#ffc1dd"
    styler = df.style.set_table_styles([
        {"selector": "th", "props": [("background-color", header_bg), ("color", "white"), ("border", f"1px solid {border}"), ("text-align", "center")]},
        {"selector": "td", "props": [("border", f"1px solid {border}"), ("text-align", "center")]},
        {"selector": "table", "props": [("border", f"1px solid {border}"), ("border-collapse", "collapse"), ("width", "100%")]},
    ]).set_properties(**{"background-color": base_bg, "text-align": "center"})

    def zebra(row):
        color = zebra_bg if row.name % 2 == 0 else base_bg
        return [f"background-color: {color}"] * len(row)

    # Hide index so tidak ada kolom index kiri yang berbeda perataan
    try:
        styler = styler.hide(axis="index")
    except Exception:
        try:
            styler = styler.hide_index()
        except Exception:
            pass

    return styler.apply(zebra, axis=1)


def render_responsive_table(df: pd.DataFrame) -> None:
    if df is None or df.empty:
        st.info("Tidak ada data untuk ditampilkan.")
        return
    html = df.to_html(index=False, escape=False, classes="responsive-table")
    st.markdown(
        """
        <div style="overflow-x:auto;">
            <style>
                .responsive-table { border-collapse: collapse; width: 100%; }
                .responsive-table th, .responsive-table td {
                    text-align: center; padding: 8px; white-space: nowrap; border: 1px solid #ffc1dd;
                }
                .responsive-table th { background-color: #ff7fb8; color: white; position: sticky; top: 0; }
                @media (max-width: 768px) {
                    .responsive-table th, .responsive-table td { padding: 10px; }
                }
            </style>
            %s
        </div>
        """ % html,
        unsafe_allow_html=True,
    )

st.set_page_config(page_title="Klinik Permata", page_icon="🩺", layout="wide")

# Custom styling: pink tabs + pink inputs/buttons + sidebar expander + background
st.markdown(
    """
    <style>
    :root {
        --pink-50: #fff5fa; /* very light */
        --pink-100: #ffeaf4;
        --pink-200: #ffc1dd;
        --pink-400: #ff7fb8;
        --pink-500: #ff5fa1;
        --pink-700: #b3125b;
        --bg-1: #fff7fb; /* blush */
        --bg-2: #f7f3ff; /* soft lavender */
    }

    /* Page background */
    body {
        background: linear-gradient(180deg, var(--bg-1) 0%, var(--bg-2) 100%) !important;
    }
    .block-container {
        background: transparent !important;
    }

    /* Sidebar background */
    [data-testid=\"stSidebar\"] {
        background: linear-gradient(180deg, var(--bg-2) 0%, var(--bg-1) 100%);
        border-right: 1px solid var(--pink-200);
    }

    /* Enforce center for all table cells/headers */
    .stTable table td, .stTable table th { text-align: center !important; }

    /* Tabs */
    .stTabs [data-baseweb=\"tab\"] {
        background-color: var(--pink-100);
        color: var(--pink-700);
        border-radius: 12px 12px 0 0;
        padding: 10px 16px;
        margin-right: 6px;
        font-weight: 600;
    }
    .stTabs [aria-selected=\"true\"] {
        background-color: var(--pink-400) !important;
        color: white !important;
    }
    .stTabs [role=\"tablist\"] { gap: 6px; }

    /* Inputs (text/number) */
    div[data-baseweb=\"input\"] > div {
        background-color: var(--pink-50);
        border: 1px solid var(--pink-200);
    }
    div[data-baseweb=\"input\"] input { background-color: transparent; }

    /* Textarea */
    textarea {
        background-color: var(--pink-50) !important;
        border: 1px solid var(--pink-200) !important;
    }

    /* Select */
    div[data-baseweb=\"select\"] > div {
        background-color: var(--pink-50);
        border: 1px solid var(--pink-200);
    }

    /* Buttons */
    .stButton button {
        background-color: var(--pink-400);
        color: white;
        border: 1px solid var(--pink-400);
    }
    .stButton button:hover {
        background-color: var(--pink-500);
        border-color: var(--pink-500);
    }

    /* Sidebar expander */
    details > summary {
        background-color: var(--pink-100);
        color: var(--pink-700);
        border: 1px solid var(--pink-200);
        border-radius: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Main application logic with authentication
# Reset registration status if it's a new day
if "last_reset_date" not in st.session_state:
    st.session_state.last_reset_date = now_wib().date()
elif st.session_state.last_reset_date != now_wib().date():
    st.session_state.user_registered_today = False
    st.session_state.last_reset_date = now_wib().date()

if not st.session_state.is_logged_in:
    show_login_page()
else:
    if st.session_state.user_role == "admin":
        show_admin_interface()
        
        # Admin tabs with full functionality
        tab_daftar, tab_antrean, tab_dipanggil, tab_selesai = st.tabs(
            ["➕ Pendaftaran", "⏳ Antrean", "📢 Dipanggil", "✅ Selesai/Batal"]
        )

        with tab_daftar:
            st.subheader("Form Pendaftaran Pasien")
            # Tampilkan status jam pendaftaran
            if is_registration_open():
                st.info(registration_status_text())
            else:
                st.warning(registration_status_text())
            st.caption(f"Waktu saat ini: {now_wib().strftime('%d-%m-%Y %H:%M')} WIB")
            # Tampilkan kuota
            st.caption(quota_status_text())
            with st.form("patient_form", clear_on_submit=True):
                col1, col2 = st.columns(2)
                with col1:
                    name = st.text_input("Nama lengkap", placeholder="Nama pasien", max_chars=100)
                    age = st.number_input("Umur", min_value=0, max_value=120, step=1)
                    gender = st.selectbox("Jenis kelamin", ["Laki-laki", "Perempuan"])
                    doctor_type = st.selectbox("Pilih Dokter", ["Dokter Umum", "Dokter Gigi"])
                    phone = st.text_input("No. Telepon (opsional)")
                with col2:
                    address = st.text_area("Alamat", placeholder="Alamat lengkap", max_chars=200)
                    complaint = st.text_area(
                        "Keluhan", placeholder="Keluhan utama", max_chars=300, height=100
                    )
                
                # Check if user already registered today
                user_already_registered = check_user_registered_today()
                button_text = "Pendaftaran Berhasil" if user_already_registered else "Daftar & Ambil Nomor Antrean"
                button_disabled = user_already_registered
                
                submitted = st.form_submit_button(button_text, use_container_width=True, disabled=button_disabled)

            if submitted:
                if not is_registration_open():
                    st.error("Pendaftaran di luar jam operasional. Senin–Jumat: 06.00–08.30 & 12.00–14.30; Sabtu: 06.00–09.30.")
                elif not is_quota_available():
                    st.error("Kuota sesi saat ini sudah penuh. " + next_open_window_text())
                elif not name or not complaint or not address:
                    st.warning("Nama, alamat, dan keluhan wajib diisi.")
                else:
                    p = add_patient(name, int(age), gender, address, complaint, phone, doctor_type)
                    registration_time = p['created_at'].astimezone(WIB_TZ).strftime("%d-%m-%Y %H:%M:%S")
                    # Mark user as registered today
                    st.session_state.user_registered_today = True
                    st.success(
                        f"✅ Pendaftaran berhasil!\n\n"
                        f"📋 **Nomor Antrean:** {p['queue']}\n\n"
                        f"👤 **Nama:** {p['name']}\n\n"
                        f"👨‍⚕️ **Dokter:** {p['doctor_type']}\n\n"
                        f"📅 **Tanggal & Waktu Pendaftaran:** {registration_time}"
                    )

        with tab_antrean:
            st.subheader("Daftar Antrean (Menunggu)")
            
            # Separate queues for different doctor types
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("### 👨‍⚕️ Dokter Umum")
                waiting_umum = [p for p in st.session_state.patients 
                              if p["status"] == "Menunggu" and p.get("doctor_type", "Dokter Umum") == "Dokter Umum"]
                if waiting_umum:
                    render_responsive_table(patients_to_dataframe(waiting_umum))
                    options_umum = {f"No {p['queue']} - {p['name']}": p["queue"] for p in waiting_umum}
                    selected_umum = st.selectbox("Pilih antrean Dokter Umum", list(options_umum.keys()), key="umum")
                    if st.button("Panggil Dokter Umum", key="btn_umum"):
                        for p in st.session_state.patients:
                            if p["queue"] == options_umum[selected_umum] and p["status"] == "Menunggu":
                                p["status"] = "Dipanggil"
                                break
                        st.rerun()
                else:
                    st.info("Belum ada pasien menunggu Dokter Umum.")
            
            with col2:
                st.markdown("### 🦷 Dokter Gigi")
                waiting_gigi = [p for p in st.session_state.patients 
                              if p["status"] == "Menunggu" and p.get("doctor_type", "Dokter Umum") == "Dokter Gigi"]
                if waiting_gigi:
                    render_responsive_table(patients_to_dataframe(waiting_gigi))
                    options_gigi = {f"No {p['queue']} - {p['name']}": p["queue"] for p in waiting_gigi}
                    selected_gigi = st.selectbox("Pilih antrean Dokter Gigi", list(options_gigi.keys()), key="gigi")
                    if st.button("Panggil Dokter Gigi", key="btn_gigi"):
                        for p in st.session_state.patients:
                            if p["queue"] == options_gigi[selected_gigi] and p["status"] == "Menunggu":
                                p["status"] = "Dipanggil"
                                break
                        st.rerun()
                else:
                    st.info("Belum ada pasien menunggu Dokter Gigi.")

        with tab_dipanggil:
            st.subheader("Sedang Dipanggil")
            
            # Separate sections for different doctor types
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("### 👨‍⚕️ Dokter Umum")
                called_umum = [p for p in st.session_state.patients 
                             if p["status"] == "Dipanggil" and p.get("doctor_type", "Dokter Umum") == "Dokter Umum"]
                if called_umum:
                    render_responsive_table(patients_to_dataframe(called_umum))
                    options_c_umum = {f"No {p['queue']} - {p['name']}": p["queue"] for p in called_umum}
                    selected_c_umum = st.selectbox("Pilih antrean Dokter Umum", list(options_c_umum.keys()), key="called_umum")
                    col_a1, col_b1 = st.columns(2)
                    if col_a1.button("Tandai Selesai", key="finish_umum"):
                        finish_patient(options_c_umum[selected_c_umum])
                        st.rerun()
                    if col_b1.button("Terlambat - Pindah ke Akhir", key="move_umum"):
                        moved = move_called_patient_to_end(options_c_umum[selected_c_umum])
                        if moved:
                            st.success(f"Antrean {moved['name']} dipindah ke akhir dengan No {moved['queue']}.")
                        st.rerun()
                    if st.button("Batalkan Antrean Dokter Umum", key="cancel_umum"):
                        cancel_patient(options_c_umum[selected_c_umum])
                        st.rerun()
                else:
                    st.info("Belum ada pasien dipanggil Dokter Umum.")
            
            with col2:
                st.markdown("### 🦷 Dokter Gigi")
                called_gigi = [p for p in st.session_state.patients 
                             if p["status"] == "Dipanggil" and p.get("doctor_type", "Dokter Umum") == "Dokter Gigi"]
                if called_gigi:
                    render_responsive_table(patients_to_dataframe(called_gigi))
                    options_c_gigi = {f"No {p['queue']} - {p['name']}": p["queue"] for p in called_gigi}
                    selected_c_gigi = st.selectbox("Pilih antrean Dokter Gigi", list(options_c_gigi.keys()), key="called_gigi")
                    col_a2, col_b2 = st.columns(2)
                    if col_a2.button("Tandai Selesai", key="finish_gigi"):
                        finish_patient(options_c_gigi[selected_c_gigi])
                        st.rerun()
                    if col_b2.button("Terlambat - Pindah ke Akhir", key="move_gigi"):
                        moved = move_called_patient_to_end(options_c_gigi[selected_c_gigi])
                        if moved:
                            st.success(f"Antrean {moved['name']} dipindah ke akhir dengan No {moved['queue']}.")
                        st.rerun()
                    if st.button("Batalkan Antrean Dokter Gigi", key="cancel_gigi"):
                        cancel_patient(options_c_gigi[selected_c_gigi])
                        st.rerun()
                else:
                    st.info("Belum ada pasien dipanggil Dokter Gigi.")

        with tab_selesai:
            st.subheader("Riwayat (Selesai / Batal)")
            history = [p for p in st.session_state.patients if p["status"] in {"Selesai", "Batal"}]
            if history:
                render_responsive_table(patients_to_dataframe(history))
            else:
                st.info("Belum ada riwayat.")
                
    elif st.session_state.user_role == "pasien":
        show_patient_interface()
        
        # Patient tabs - limited functionality
        tab_daftar, tab_antrean = st.tabs(["➕ Pendaftaran", "📋 Lihat Antrean"])
        
        with tab_daftar:
            st.subheader("Form Pendaftaran")
            st.info("💡 Pastikan nama yang Anda masukkan sama dengan nama saat login untuk melihat nomor antrean Anda.")
            # Tampilkan status jam pendaftaran
            if is_registration_open():
                st.info(registration_status_text())
            else:
                st.warning(registration_status_text())
            st.caption(f"Waktu saat ini: {now_wib().strftime('%d-%m-%Y %H:%M')} WIB")
            # Tampilkan kuota
            st.caption(quota_status_text())
            
            with st.form("patient_form", clear_on_submit=True):
                col1, col2 = st.columns(2)
                with col1:
                    name = st.text_input("Nama lengkap", value=st.session_state.username, max_chars=100)
                    age = st.number_input("Umur", min_value=0, max_value=120, step=1)
                    gender = st.selectbox("Jenis kelamin", ["Laki-laki", "Perempuan"])
                    doctor_type = st.selectbox("Pilih Dokter", ["Dokter Umum", "Dokter Gigi"])
                    phone = st.text_input("No. Telepon (opsional)")
                with col2:
                    address = st.text_area("Alamat", placeholder="Alamat lengkap", max_chars=200)
                    complaint = st.text_area(
                        "Keluhan", placeholder="Keluhan utama", max_chars=300, height=100
                    )
                
                # Check if user already registered today
                user_already_registered = check_user_registered_today()
                button_text = "Pendaftaran Berhasil" if user_already_registered else "Daftar & Ambil Nomor Antrean"
                button_disabled = user_already_registered
                
                submitted = st.form_submit_button(button_text, use_container_width=True, disabled=button_disabled)

            if submitted:
                if not is_registration_open():
                    st.error("Pendaftaran di luar jam operasional. Senin–Jumat: 06.00–08.30 & 12.00–14.30; Sabtu: 06.00–09.30.")
                elif not is_quota_available():
                    st.error("Kuota sesi saat ini sudah penuh. " + next_open_window_text())
                elif not name or not complaint or not address:
                    st.warning("Nama, alamat, dan keluhan wajib diisi.")
                else:
                    p = add_patient(name, int(age), gender, address, complaint, phone, doctor_type)
                    registration_time = p['created_at'].astimezone(WIB_TZ).strftime("%d-%m-%Y %H:%M:%S")
                    # Mark user as registered today
                    st.session_state.user_registered_today = True
                    st.success(
                        f"🎫 **Pendaftaran berhasil!**\n\n"
                        f"📋 **Nomor Antrean Anda:** {p['queue']}\n\n"
                        f"👤 **Nama:** {p['name']}\n\n"
                        f"👨‍⚕️ **Dokter:** {p['doctor_type']}\n\n"
                        f"📅 **Tanggal & Waktu Pendaftaran:** {registration_time}\n\n"
                        f"💡 **Simpan nomor antrean ini untuk referensi Anda**"
                    )
                    st.balloons()
        
        with tab_antrean:
            st.subheader("Status Antrean Saat Ini")
            
            # Show current queue status
            waiting = [p for p in st.session_state.patients if p["status"] == "Menunggu"]
            called = [p for p in st.session_state.patients if p["status"] == "Dipanggil"]
            
            # Separate metrics for each doctor type
            waiting_umum = [p for p in waiting if p.get("doctor_type", "Dokter Umum") == "Dokter Umum"]
            waiting_gigi = [p for p in waiting if p.get("doctor_type", "Dokter Umum") == "Dokter Gigi"]
            called_umum = [p for p in called if p.get("doctor_type", "Dokter Umum") == "Dokter Umum"]
            called_gigi = [p for p in called if p.get("doctor_type", "Dokter Umum") == "Dokter Gigi"]
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### 👨‍⚕️ Dokter Umum")
                col1a, col1b = st.columns(2)
                with col1a:
                    st.metric("Menunggu", len(waiting_umum))
                with col1b:
                    if waiting_umum:
                        next_queue_umum = min(p["queue"] for p in waiting_umum)
                        st.metric("Berikutnya", f"No. {next_queue_umum}")
                    else:
                        st.metric("Berikutnya", "Tidak ada")
                if called_umum:
                    current_called_umum = called_umum[0]["queue"]
                    st.metric("Sedang Dipanggil", f"No. {current_called_umum}")
                else:
                    st.metric("Sedang Dipanggil", "Tidak ada")

            with col2:
                st.markdown("#### 🦷 Dokter Gigi")
                col2a, col2b = st.columns(2)
                with col2a:
                    st.metric("Menunggu", len(waiting_gigi))
                with col2b:
                    if waiting_gigi:
                        next_queue_gigi = min(p["queue"] for p in waiting_gigi)
                        st.metric("Berikutnya", f"No. {next_queue_gigi}")
                    else:
                        st.metric("Berikutnya", "Tidak ada")
                if called_gigi:
                    current_called_gigi = called_gigi[0]["queue"]
                    st.metric("Sedang Dipanggil", f"No. {current_called_gigi}")
                else:
                    st.metric("Sedang Dipanggil", "Tidak ada")
            
            st.markdown("---")
            
            # Show waiting list (limited view) - separate for each doctor type
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("👨‍⚕️ Antrean Dokter Umum")
                if waiting_umum:
                    waiting_display_umum = []
                    for p in waiting_umum:
                        waiting_display_umum.append({
                            "No. Antrean": p["queue"],
                            "Status": p["status"],
                            "Tanggal Daftar": p["created_at"].astimezone(WIB_TZ).strftime("%d-%m-%Y"),
                            "Waktu Daftar": p["created_at"].astimezone(WIB_TZ).strftime("%H:%M:%S")
                        })
                    render_responsive_table(pd.DataFrame(waiting_display_umum))
                else:
                    st.info("Tidak ada antrean Dokter Umum.")
            
            with col2:
                st.subheader("🦷 Antrean Dokter Gigi")
                if waiting_gigi:
                    waiting_display_gigi = []
                    for p in waiting_gigi:
                        waiting_display_gigi.append({
                            "No. Antrean": p["queue"],
                            "Status": p["status"],
                            "Tanggal Daftar": p["created_at"].astimezone(WIB_TZ).strftime("%d-%m-%Y"),
                            "Waktu Daftar": p["created_at"].astimezone(WIB_TZ).strftime("%H:%M:%S")
                        })
                    render_responsive_table(pd.DataFrame(waiting_display_gigi))
                else:
                    st.info("Tidak ada antrean Dokter Gigi.")

st.divider()
st.caption("💡 Tips: Data pendaftaran tersimpan di file patients.csv sehingga dapat diakses bersama oleh pasien, admin, dan dokter.")