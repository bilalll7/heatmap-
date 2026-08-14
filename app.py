import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from scipy.interpolate import griddata
from PIL import Image

# ---------------------------------------------------------
# KONFIGURASI HALAMAN STREAMLIT
# ---------------------------------------------------------
st.set_page_config(
    page_title="Pemetaan Kebisingan Area Pabrik P14",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🔊 Peta Kontur Kebisingan Pabrik P14")
st.write("Skala Luas Area Pabrik: **X = 120 meter**, **Y = 80 meter**")

# Dimensi Luas Area Pabrik
AREA_X = 120.0  # meter
AREA_Y = 80.0   # meter

# ---------------------------------------------------------
# 1. SIDEBAR - UPLOAD FILE
# ---------------------------------------------------------
st.sidebar.header("📁 1. Upload File")

uploaded_data = st.sidebar.file_uploader("Upload Data Pengukuran (.xlsx / .csv)", type=["xlsx", "csv"])
uploaded_bg = st.sidebar.file_uploader("Upload Denah Layout P14 (.jpg / .png)", type=["jpg", "jpeg", "png"])

# ---------------------------------------------------------
# 2. DEFAULT KOORDINAT MESIN / SENSOR (X: 0-120, Y: 0-80)
# ---------------------------------------------------------
# Pemetaan koordinat (x, y) dalam meter untuk tiap kode mesin
DEFAULT_COORDS = {
    'A': (90.0, 20.0),
    'B': (90.0, 50.0),
    'C': (90.0, 70.0),
    'D': (35.0, 70.0),
    'E': (35.0, 40.0),
    'F': (35.0, 10.0),
    'G': (60.0, 40.0),
    '1': (15.0, 10.0),
    '2': (35.0, 10.0),
    '3': (60.0, 10.0),
    '4': (85.0, 10.0),
    '5': (110.0, 10.0)
}

# ---------------------------------------------------------
# 3. PARSER DATA EXCEL P14
# ---------------------------------------------------------
def parse_p14_excel(file_obj, selected_sheet):
    """Membaca data titik mesin dari sheet P14"""
    df = pd.read_excel(file_obj, sheet_name=selected_sheet)
    
    header_idx = None
    for idx, row in df.iterrows():
        if row.astype(str).str.contains('Kode').any():
            header_idx = idx
            break
            
    if header_idx is None:
        header_idx = 6
        
    data_rows = df.iloc[header_idx+3:].copy()
    
    extracted = []
    for _, r in data_rows.iterrows():
        lokasi = str(r.iloc[0]).strip() if not pd.isna(r.iloc[0]) else ""
        kode = str(r.iloc[3]).strip() if not pd.isna(r.iloc[3]) else ""
        
        if not kode or kode.lower() in ['nan', 'none', 'sketsa', 'gambar', 'keterangan'] or 'sketsa' in lokasi.lower():
            continue
            
        def clean_val(v):
            try:
                val = float(v)
                return val if not np.isnan(val) else None
            except:
                return None
                
        extracted.append({
            'Kode': kode,
            'Lokasi': lokasi,
            'Leq_A': clean_val(r.iloc[4]),
            'Leq_B': clean_val(r.iloc[6]),
            'SPL_A': clean_val(r.iloc[8]),
            'SPL_B': clean_val(r.iloc[10]),
            'Max_A': clean_val(r.iloc[12]),
            'Max_B': clean_val(r.iloc[14]) if len(r) > 14 else None
        })
        
    return pd.DataFrame(extracted)

# ---------------------------------------------------------
# 4. KELOLA DATASET MESIN
# ---------------------------------------------------------
active_data = {}
sheet_selected = None

if uploaded_data is not None:
    st.sidebar.markdown("---")
    st.sidebar.header("⚙️ 2. Pilih Area & Parameter")
    
    try:
        if uploaded_data.name.endswith('.xlsx'):
            xls = pd.ExcelFile(uploaded_data)
            available_sheets = [s for s in xls.sheet_names if s not in ['Bising', 'Gbr. Peta.P.14 (25)']]
            sheet_selected = st.sidebar.selectbox("Pilih Sheet / Area Mesin:", available_sheets)
            
            df_parsed = parse_p14_excel(uploaded_data, sheet_selected)
            
            st.subheader(f"📊 Tabel Mesin & Data dB - Area: {sheet_selected}")
            st.dataframe(df_parsed, use_container_width=True)
            
            param_choice = st.sidebar.selectbox(
                "Pilih Sesi Pengukuran:",
                [
                    "Leq (dBA) - A",
                    "Leq (dBA) - B",
                    "SPL 4000 Hz (dB) - A",
                    "SPL 4000 Hz (dB) - B",
                    "Leq Max (dBA) - A",
                    "Leq Max (dBA) - B"
                ]
            )
            
            col_map = {
                "Leq (dBA) - A": "Leq_A",
                "Leq (dBA) - B": "Leq_B",
                "SPL 4000 Hz (dB) - A": "SPL_A",
                "SPL 4000 Hz (dB) - B": "SPL_B",
                "Leq Max (dBA) - A": "Max_A",
                "Leq Max (dBA) - B": "Max_B"
            }
            
            target_col = col_map[param_choice]
            
            for _, row in df_parsed.iterrows():
                val = row[target_col]
                if pd.notna(val) and val is not None:
                    label = f"{row['Kode']} ({row['Lokasi']})"
                    active_data[label] = {'kode': str(row['Kode']), 'db': float(val)}
        else:
            active_data = {
                'A (Motor Mill 1)': {'kode': 'A', 'db': 87.4},
                'B (Raw Mill 1)': {'kode': 'B', 'db': 89.7},
                'C (Motor Mill 2)': {'kode': 'C', 'db': 93.0},
                'D (Raw Mill 2)': {'kode': 'D', 'db': 91.5},
                'E (Bucket Elevator)': {'kode': 'E', 'db': 85.7},
                'F (Mill Fan 1)': {'kode': 'F', 'db': 83.9},
                'G (Mill Fan 2)': {'kode': 'G', 'db': 88.9}
            }
    except Exception as e:
        st.error(f"Gagal memproses file: {e}")

if not active_data:
    # Preset default jika belum upload
    active_data = {
        'A (Motor Mill 1)': {'kode': 'A', 'db': 87.4},
        'B (Raw Mill 1)': {'kode': 'B', 'db': 89.7},
        'C (Motor Mill 2)': {'kode': 'C', 'db': 93.0},
        'D (Raw Mill 2)': {'kode': 'D', 'db': 91.5},
        'E (Bucket Elevator)': {'kode': 'E', 'db': 85.7},
        'F (Mill Fan 1)': {'kode': 'F', 'db': 83.9},
        'G (Mill Fan 2)': {'kode': 'G', 'db': 88.9}
    }

# ---------------------------------------------------------
# 5. PENGATURAN KOORDINAT (0 - 120 m, 0 - 80 m)
# ---------------------------------------------------------
st.sidebar.markdown("---")
st.sidebar.header("📍 3. Atur Koordinat Mesin (X: 0-120m, Y: 0-80m)")

SENSOR_COORDS = {}
for label, info in active_data.items():
    k = info['kode']
    def_x, def_y = DEFAULT_COORDS.get(k, (60.0, 40.0))
    
    with st.sidebar.expander(f"📌 Mesin/Titik {label}"):
        pos_x = st.slider(f"X (meter) - {k}", 0.0, AREA_X, def_x, step=1.0, key=f"x_{label}")
        pos_y = st.slider(f"Y (meter) - {k}", 0.0, AREA_Y, def_y, step=1.0, key=f"y_{label}")
        SENSOR_COORDS[label] = {'x': pos_x, 'y': pos_y}

opacity = st.sidebar.slider("Transparansi Overlay", 0.1, 1.0, 0.7)
step_size = st.sidebar.slider("Jarak Garis Batas / Isoline (dB)", 0.5, 2.0, 0.5, 0.5)

# ---------------------------------------------------------
# 6. INTERPOLASI & VISUALISASI PLOTLY
# ---------------------------------------------------------
x_pts, y_pts, z_pts, labels_hover, node_names = [], [], [], [], []

for label, info in active_data.items():
    if label in SENSOR_COORDS:
        cx = SENSOR_COORDS[label]['x']
        cy = SENSOR_COORDS[label]['y']
        db = info['db']
        
        x_pts.append(cx)
        y_pts.append(cy)
        z_pts.append(db)
        labels_hover.append(f"<b>{label}</b><br>Posisi: ({cx}m, {cy}m)<br>Kebisingan: {db} dB")
        node_names.append(info['kode'])

# Ghost points di pojok luar area agar kontur menutupi seluruh denah (120 x 80)
ghost_pts = [
    {'x': 0.0,     'y': 0.0,     'db': 83.0},
    {'x': 0.0,     'y': AREA_Y,  'db': 83.0},
    {'x': AREA_X,  'y': 0.0,     'db': 83.0},
    {'x': AREA_X,  'y': AREA_Y,  'db': 83.0},
]

for gp in ghost_pts:
    x_pts.append(gp['x'])
    y_pts.append(gp['y'])
    z_pts.append(gp['db'])

# Interpolasi Spasial (Grid resolution 200x200)
x_grid = np.linspace(0, AREA_X, 200)
y_grid = np.linspace(0, AREA_Y, 200)
grid_x, grid_y = np.meshgrid(x_grid, y_grid)

points = np.column_stack((x_pts, y_pts))
values = np.array(z_pts, dtype=float)

grid_z = griddata(points, values, (grid_x, grid_y), method='linear')

# Skema Warna Resmi Sesuai Gambar Acuan
# 83-84 dB: Hijau, 85-86 dB: Kuning, 87-89 dB: Kuning Tua, 90-91 dB: Orange, >92 dB: Merah
vmin, vmax = 83.0, 93.0
custom_colorscale = [
    [0.00, '#8A2BE2'],  # < 83 dB  (Ungu)
    [0.10, '#00FF00'],  # 83-84 dB (Hijau)
    [0.30, '#FFFF00'],  # 85-86 dB (Kuning)
    [0.55, '#FFA500'],  # 87-89 dB (Kuning Tua / Orange Muda)
    [0.75, '#FF4500'],  # 90-91 dB (Orange / Oranye Tua)
    [1.00, '#FF0000']   # > 92 dB  (Merah)
]

fig = go.Figure()

# 1. Trace Contour Map
fig.add_trace(go.Contour(
    z=grid_z,
    x=x_grid,
    y=y_grid,
    opacity=opacity,
    colorscale=custom_colorscale,
    zmin=vmin,
    zmax=vmax,
    autocontour=False,
    contours=dict(
        start=83,
        end=93,
        size=step_size,
        showlabels=True,
        labelfont=dict(size=10, color='black')
    ),
    line=dict(
        smoothing=0.85,
        color='black',
        width=1
    ),
    colorbar=dict(
        title="Kebisingan (dB)",
        dtick=1,
        tick0=83
    ),
    hovertemplate="<b>Zona Kebisingan</b><br>X: %{x:.1f} m<br>Y: %{y:.1f} m<br>Kebisingan: %{z:.1f} dB<extra></extra>"
))

# 2. Trace Markers Mesin
fig.add_trace(go.Scatter(
    x=x_pts[:len(node_names)],
    y=y_pts[:len(node_names)],
    mode='markers+text',
    hovertext=labels_hover,
    hoverinfo='text',
    text=[f"<b>{name}</b>" for name in node_names],
    textposition="top center",
    marker=dict(
        size=14,
        color='black',
        symbol='circle',
        line=dict(width=2, color='white')
    )
))

# 3. Denah Layout Pabrik (Background Gambar)
if uploaded_bg is not None:
    bg_img = Image.open(uploaded_bg)
    fig.add_layout_image(
        dict(
            source=bg_img,
            xref="x", yref="y",
            x=0, y=AREA_Y,
            sizex=AREA_X, sizey=AREA_Y,
            sizing="stretch",
            opacity=1.0,
            layer="below"
        )
    )

fig.update_layout(
    title=f"Peta Kontur Kebisingan Pabrik P14 ({AREA_X:.0f}m x {AREA_Y:.0f}m)",
    xaxis=dict(range=[0, AREA_X], showgrid=True, title="Koordinat X (meter)"),
    yaxis=dict(range=[0, AREA_Y], showgrid=True, title="Koordinat Y (meter)"),
    width=1000,
    height=680,
    margin=dict(l=40, r=20, t=50, b=40)
)

st.plotly_chart(fig, use_container_width=True)