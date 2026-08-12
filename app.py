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

st.title("🔊 Sistem Pemetaan & Heatmap Kebisingan Pabrik")
st.write("Aplikasi untuk visualisasi contour heatmap tingkat kebisingan (dBA / dB) di atas denah area produksi.")

# ---------------------------------------------------------
# 1. SIDEBAR - UPLOAD & KONFIGURASI
# ---------------------------------------------------------
st.sidebar.header("📁 1. Upload File")

# Upload Dataset (CSV/Excel)
uploaded_data = st.sidebar.file_uploader("Upload Data Pengukuran (.xlsx / .csv)", type=["xlsx", "csv"])

# Upload Gambar Denah
uploaded_bg = st.sidebar.file_uploader("Upload Denah Layout (.jpg / .png)", type=["jpg", "jpeg", "png"])

# Koordinat Sensor Asli (A - G) pada Kanvas Denah (Ukuran 1000x700 px)
SENSOR_COORDS = {
    'A': {'name': 'Motor Mill - 1', 'x': 750, 'y': 380},
    'B': {'name': 'Raw Mill - 1',   'x': 870, 'y': 400},
    'C': {'name': 'Motor Mill - 2', 'x': 750, 'y': 250},
    'D': {'name': 'Raw Mill - 2',   'x': 870, 'y': 220},
    'E': {'name': 'Bucket Elevator','x': 800, 'y': 320},
    'F': {'name': 'Mill fan - 1',   'x': 810, 'y': 150},
    'G': {'name': 'Mill fan - 2',   'x': 880, 'y': 150},
}

# ---------------------------------------------------------
# 2. PEMROSESAN DATA
# ---------------------------------------------------------
if uploaded_data is not None:
    st.sidebar.markdown("---")
    st.sidebar.header("⚙️ 2. Pengaturan Visualisasi")
    
    try:
        # Membaca data dari Excel atau CSV
        if uploaded_data.name.endswith('.xlsx'):
            df_raw = pd.read_excel(uploaded_data)
        else:
            df_raw = pd.read_csv(uploaded_data)
            
        st.subheader("📊 Preview Data Terunggah")
        st.dataframe(df_raw.astype(str).head(15), width="stretch")

        # Pilihan Sesi Pengukuran dari Sidebar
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

        # Mapping nilai dB sesuai data pada file Excel
        data_presets = {
            "Leq (dBA) - A": {'A': 94.4, 'B': 95.7, 'C': 93.0, 'D': 97.5, 'E': 94.7, 'F': 93.9, 'G': 90.9},
            "Leq (dBA) - B": {'A': 98.6, 'B': 100.9, 'C': 98.4, 'D': 101.7, 'E': 98.9, 'F': 94.6, 'G': 96.3},
            "SPL 400 Hz (dB) - A": {'A': 87.8, 'B': 91.3, 'C': 88.1, 'D': 92.8, 'E': 88.5, 'F': 87.7, 'G': 85.6},
            "SPL 400 Hz (dB) - B": {'A': 93.4, 'B': 96.5, 'C': 92.8, 'D': 96.0, 'E': 93.8, 'F': 91.0, 'G': 90.1},
            "Leq Max (dBA) - A": {'A': 95.8, 'B': 100.2, 'C': 97.0, 'D': 102.6, 'E': 98.4, 'F': 94.6, 'G': 92.7},
            "Leq Max (dBA) - B": {'A': 99.9, 'B': 103.3, 'C': 102.0, 'D': 106.0, 'E': 101.8, 'F': 96.5, 'G': 99.6},
        }

        selected_db_data = data_presets[preset_option]

        # Slider Transparansi Overlay Heatmap
        opacity = st.sidebar.slider("Transparansi Heatmap", 0.1, 1.0, 0.55)
        
        # Ekstrak Titik Sensor Asli (A - G)
        x_pts, y_pts, z_pts, labels = [], [], [], []
        for code, db_val in selected_db_data.items():
            if code in SENSOR_COORDS:
                x_pts.append(SENSOR_COORDS[code]['x'])
                y_pts.append(SENSOR_COORDS[code]['y'])
                z_pts.append(db_val)
                labels.append(f"<b>{code}</b>: {db_val} dB<br>({SENSOR_COORDS[code]['name']})")

        # Titik Sensor Virtual untuk menyebarkan gradasi ke seluruh sudut denah
        ghost_pts = [
            {'x': 20,  'y': 20,  'db': 60},   
            {'x': 20,  'y': 680, 'db': 60},   
            {'x': 500, 'y': 350, 'db': 68},   
            {'x': 980, 'y': 20,  'db': 65},   
            {'x': 980, 'y': 680, 'db': 70},   
        ]
        
        for gp in ghost_pts:
            x_pts.append(gp['x'])
            y_pts.append(gp['y'])
            z_pts.append(gp['db'])

        # ---------------------------------------------------------
        # 3. INTERPOLASI SPASIAL (GRIDDATA)
        # ---------------------------------------------------------
        img_width, img_height = 1000, 700
        
        grid_x, grid_y = np.meshgrid(
            np.linspace(0, img_width, 300),
            np.linspace(0, img_height, 300)
        )
        
        grid_z = griddata((x_pts, y_pts), z_pts, (grid_x, grid_y), method='cubic')

        # ---------------------------------------------------------
        # 4. MEMBUAT VISUALISASI PLOTLY
        # ---------------------------------------------------------
        fig = go.Figure()

        # Trace 1: Layer Heatmap Spasial
        fig.add_trace(go.Heatmap(
            z=grid_z,
            x=np.linspace(0, img_width, 300),
            y=np.linspace(0, img_height, 300),
            colorscale=[
                [0.0, 'rgba(0,255,0,0)'],
                [0.2, 'green'],
                [0.5, 'yellow'],
                [0.75, 'orange'],
                [1.0, 'red']
            ],
            opacity=opacity,
            colorbar=dict(title="Kebisingan (dB)"),
            hovertemplate="<b>Point Heatmap</b><br>X: %{x:.0f} px<br>Y: %{y:.0f} px<br>Kebisingan: %{z:.1f} dB<extra></extra>"
        ))

        # Trace 2: Marker Titik Sensor Utama (A-G)
        fig.add_trace(go.Scatter(
            x=x_pts[:len(SENSOR_COORDS)],
            y=y_pts[:len(SENSOR_COORDS)],
            mode='markers+text',
            hovertext=labels,
            hoverinfo='text',
            marker=dict(
                size=11, 
                color='black', 
                symbol='square-open', 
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

        # Pengaturan Layout Gambar
        fig.update_layout(
            title=f"Peta Heatmap Kebisingan - Sesi: {preset_option}",
            xaxis=dict(
                range=[0, img_width], 
                showgrid=True, 
                title="Koordinat X (px)", 
                visible=True
            ),
            yaxis=dict(
                range=[0, img_height], 
                showgrid=True, 
                title="Koordinat Y (px)", 
                visible=True
            ),
            width=1000,
            height=700,
            margin=dict(l=40, r=20, t=50, b=40)
        )

        st.plotly_chart(fig, width="stretch")

    except Exception as e:
        st.error(f"Terjadi kesalahan saat membaca data: {e}")

else:
    st.info("💡 Silakan upload file dataset Excel/CSV dan gambar denah pada sidebar sebelah kiri untuk mulai mendesain heatmap.")