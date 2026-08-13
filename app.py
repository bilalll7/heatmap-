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
    page_title="Pemetaan Kebisingan Area Pabrik",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🔊 Peta Kontur Kebisingan Pabrik (Isoline)")
st.write("Visualisasi tingkat kebisingan dengan garis kontur batas zona (Isoline Plot).")

# ---------------------------------------------------------
# 1. SIDEBAR - UPLOAD & KONFIGURASI
# ---------------------------------------------------------
st.sidebar.header("📁 1. Upload File")

# Upload Dataset (CSV/Excel)
uploaded_data = st.sidebar.file_uploader("Upload Data Pengukuran (.xlsx / .csv)", type=["xlsx", "csv"])

# Upload Gambar Denah
uploaded_bg = st.sidebar.file_uploader("Upload Denah Layout (.jpg / .png)", type=["jpg", "jpeg", "png"])

# KOORDINAT SENSOR DENGAN TATA LETAK DENAH GAMBAR (1000x800 px)
# A (Kanan Bawah), B (Kanan Tengah), C (Kanan Atas), D (Kiri Atas), E (Kiri Tengah), F (Kiri Bawah)
SENSOR_COORDS = {
    'A': {'name': 'Area A', 'x': 750, 'y': 200},
    'B': {'name': 'Area B', 'x': 750, 'y': 500},
    'C': {'name': 'Area C', 'x': 750, 'y': 700},
    'D': {'name': 'Area D', 'x': 300, 'y': 700},
    'E': {'name': 'Area E', 'x': 300, 'y': 400},
    'F': {'name': 'Area F', 'x': 300, 'y': 100},
    'G': {'name': 'Area G', 'x': 500, 'y': 400},
}

# ---------------------------------------------------------
# 2. PEMROSESAN DATA
# ---------------------------------------------------------
if uploaded_data is not None:
    st.sidebar.markdown("---")
    st.sidebar.header("⚙️ 2. Pengaturan Visualisasi")
    
    try:
        if uploaded_data.name.endswith('.xlsx'):
            df_raw = pd.read_excel(uploaded_data)
        else:
            df_raw = pd.read_csv(uploaded_data)
            
        st.subheader("📊 Preview Data Terunggah")
        st.dataframe(df_raw.astype(str).head(15), use_container_width=True)

        st.sidebar.subheader("Pilih Sesi Pengukuran")
        preset_option = st.sidebar.selectbox(
            "Pilih Sesi Pengukuran:",
            [
                "Leq (dBA) - A",
                "Leq (dBA) - B",
                "SPL 400 Hz (dB) - A",
                "SPL 400 Hz (dB) - B",
                "Leq Max (dBA) - A",
                "Leq Max (dBA) - B"
            ]
        )

        data_presets = {
            "Leq (dBA) - A": {'A': 94.4, 'B': 95.7, 'C': 93.0, 'D': 97.5, 'E': 94.7, 'F': 93.9, 'G': 90.9},
            "Leq (dBA) - B": {'A': 98.6, 'B': 100.9, 'C': 98.4, 'D': 101.7, 'E': 98.9, 'F': 94.6, 'G': 96.3},
            "SPL 400 Hz (dB) - A": {'A': 87.8, 'B': 91.3, 'C': 88.1, 'D': 92.8, 'E': 88.5, 'F': 87.7, 'G': 85.6},
            "SPL 400 Hz (dB) - B": {'A': 93.4, 'B': 96.5, 'C': 92.8, 'D': 96.0, 'E': 93.8, 'F': 91.0, 'G': 90.1},
            "Leq Max (dBA) - A": {'A': 95.8, 'B': 100.2, 'C': 97.0, 'D': 102.6, 'E': 98.4, 'F': 94.6, 'G': 92.7},
            "Leq Max (dBA) - B": {'A': 99.9, 'B': 103.3, 'C': 102.0, 'D': 106.0, 'E': 101.8, 'F': 96.5, 'G': 99.6},
        }

        selected_db_data = data_presets[preset_option]

        opacity = st.sidebar.slider("Transparansi Overlay", 0.1, 1.0, 0.65)
        step_size = st.sidebar.slider("Jarak Antar Garis Batas (dB)", 0.5, 5.0, 1.0, 0.5)

        x_pts, y_pts, z_pts, labels = [], [], [], []
        for code, db_val in selected_db_data.items():
            if code in SENSOR_COORDS:
                x_pts.append(float(SENSOR_COORDS[code]['x']))
                y_pts.append(float(SENSOR_COORDS[code]['y']))
                z_pts.append(float(db_val))
                labels.append(f"<b>{code}</b>: {db_val} dB")

        min_val = min(z_pts)
        max_val = max(z_pts)

        # Titik bantu batas luar
        ghost_pts = [
            {'x': 0.0,    'y': 0.0,   'db': min_val - 2.0},   
            {'x': 0.0,    'y': 800.0, 'db': min_val - 2.0},   
            {'x': 1000.0, 'y': 0.0,   'db': min_val - 2.0},   
            {'x': 1000.0, 'y': 800.0, 'db': min_val - 2.0},   
        ]
        
        for gp in ghost_pts:
            x_pts.append(gp['x'])
            y_pts.append(gp['y'])
            z_pts.append(gp['db'])

        # ---------------------------------------------------------
        # 3. INTERPOLASI SPASIAL
        # ---------------------------------------------------------
        img_width = 1000
        img_height = 800
        resolution = 200

        x_grid = np.linspace(0, img_width, int(resolution))
        y_grid = np.linspace(0, img_height, int(resolution))
        grid_x, grid_y = np.meshgrid(x_grid, y_grid)
        
        points = np.column_stack((x_pts, y_pts))
        values = np.array(z_pts, dtype=float)

        grid_z = griddata(points, values, (grid_x, grid_y), method='linear')

        # ---------------------------------------------------------
        # 4. MEMBUAT VISUALISASI CONTOUR PLOT
        # ---------------------------------------------------------
        fig = go.Figure()

        # Trace 1: Contour Plot dengan Garis Batas (Isoline)
        fig.add_trace(go.Contour(
            z=grid_z,
            x=x_grid,
            y=y_grid,
            opacity=opacity,
            colorscale='Jet', # Warna gradasi mirip gambar (Biru -> Hijau -> Kuning -> Merah)
            autocontour=False,
            contours=dict(
                start=np.floor(min_val),
                end=np.ceil(max_val),
                size=step_size,
                showlabels=True,  # Menampilkan angka nilai dB di sepanjang garis
                labelfont=dict(size=10, color='black')
            ),
            line=dict(
                smoothing=0.85,
                color='black',
                width=1
            ),
            colorbar=dict(title="Kebisingan (dB)"),
            hovertemplate="<b>Batas Kontur</b><br>X: %{x:.0f} px<br>Y: %{y:.0f} px<br>Kebisingan: %{z:.1f} dB<extra></extra>"
        ))

        # Trace 2: Marker Titik Sensor
        fig.add_trace(go.Scatter(
            x=x_pts[:len(SENSOR_COORDS)],
            y=y_pts[:len(SENSOR_COORDS)],
            mode='markers+text',
            hovertext=labels,
            hoverinfo='text',
            text=[f"<b>{k}</b>" for k in SENSOR_COORDS.keys()],
            textposition="top center",
            marker=dict(
                size=10, 
                color='black', 
                symbol='circle', 
                line=dict(width=2, color='white')
            )
        ))

        # Trace 3: Background Gambar Denah
        if uploaded_bg is not None:
            bg_image = Image.open(uploaded_bg)
            fig.add_layout_image(
                dict(
                    source=bg_image,
                    xref="x", yref="y",
                    x=0, y=img_height,
                    sizex=img_width, sizey=img_height,
                    sizing="stretch",
                    opacity=1.0,
                    layer="below"
                )
            )

        fig.update_layout(
            title=f"Peta Kontur Batas Kebisingan - Sesi: {preset_option}",
            xaxis=dict(range=[0, img_width], showgrid=True, title="Koordinat X (px)"),
            yaxis=dict(range=[0, img_height], showgrid=True, title="Koordinat Y (px)"),
            width=1000,
            height=800,
            margin=dict(l=40, r=20, t=50, b=40)
        )

        st.plotly_chart(fig, use_container_width=True)

    except Exception as e:
        st.error(f"Terjadi kesalahan saat membaca data: {e}")

else:
    st.info("💡 Silakan upload file dataset Excel/CSV dan gambar denah pada sidebar sebelah kiri untuk melihat peta kontur.")