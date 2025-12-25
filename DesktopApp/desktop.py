import customtkinter as ctk
import requests
import threading
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- KONFIGURASI ---
API_URL = "http://localhost:3000"
REFRESH_RATE = 2000 # 2 Detik

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class MRTDashboard(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MRT Monitoring System (Big Charts Mode)")
        self.geometry("1400x900") 

        # Variabel Pilihan
        self.selected_train = ctk.StringVar(value="TR-001")
        self.selected_carriage = ctk.StringVar(value="G-1")

        # Layout Utama
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR (Kiri) ---
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        
        ctk.CTkLabel(self.sidebar, text="MRT MONITOR", font=("Arial", 24, "bold")).pack(pady=30)
        
        ctk.CTkLabel(self.sidebar, text="Pilih Unit:", font=("Arial", 14)).pack(pady=(20,5))
        ctk.CTkOptionMenu(self.sidebar, variable=self.selected_train, values=["TR-001","TR-002","TR-003","TR-004","TR-005"], height=40).pack(pady=5)
        
        ctk.CTkLabel(self.sidebar, text="Pilih Gerbong:", font=("Arial", 14)).pack(pady=(20,5))
        ctk.CTkOptionMenu(self.sidebar, variable=self.selected_carriage, values=["G-1","G-2","G-3","G-4"], height=40).pack(pady=5)
        
        self.lbl_status = ctk.CTkLabel(self.sidebar, text="Connecting...", text_color="orange", font=("Arial", 16))
        self.lbl_status.pack(pady=40)

        # --- MAIN AREA (Kanan - Scrollable) ---
        self.main_area = ctk.CTkScrollableFrame(self, label_text="Live Monitoring (4 Roda)")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        
        # Setup Grafik Matplotlib
        self.setup_charts()
        
        # Mulai Loop Data
        self.update_data()

    def setup_charts(self):
        # Height 18 inci agar grafik terlihat besar memanjang ke bawah
        self.fig, self.axs = plt.subplots(4, 2, figsize=(12, 18), dpi=80, facecolor="#2b2b2b")
        self.fig.subplots_adjust(hspace=0.5) # Jarak antar baris
        
        self.lines = {} 

        for i in range(4): 
            wheel_label = f"W-{i+1}"
            
            # --- KOLOM KIRI: GETARAN ---
            ax_vib = self.axs[i][0]
            ax_vib.set_facecolor("#1e1e1e")
            ax_vib.tick_params(colors='white', labelsize=10)
            ax_vib.set_title(f"Getaran Roda {wheel_label}", color="#38BDF8", fontsize=12, pad=10)
            ax_vib.grid(True, color="#333333", linestyle='--')
            
            # Init garis kosong
            line_vib, = ax_vib.plot([], [], color="#38BDF8", linewidth=2.5)
            
            # --- KOLOM KANAN: SUHU ---
            ax_temp = self.axs[i][1]
            ax_temp.set_facecolor("#1e1e1e")
            ax_temp.tick_params(colors='white', labelsize=10)
            ax_temp.set_title(f"Suhu Roda {wheel_label}", color="#FACC15", fontsize=12, pad=10)
            ax_temp.grid(True, color="#333333", linestyle='--')
            
            # Init garis kosong
            line_temp, = ax_temp.plot([], [], color="#FACC15", linewidth=2.5)

            # Simpan referensi biar bisa diupdate
            self.lines[f"{wheel_label}_vib"] = (line_vib, ax_vib)
            self.lines[f"{wheel_label}_temp"] = (line_temp, ax_temp)

        # Masukkan Canvas ke Scrollable Frame
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.main_area)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def update_data(self):
        # Jalankan fetch_api di thread terpisah biar GUI tidak macet
        threading.Thread(target=self.fetch_api, daemon=True).start()
        
        # Jadwalkan fungsi ini dipanggil lagi dalam 2 detik
        self.after(REFRESH_RATE, self.update_data)

    def fetch_api(self):
        try:
            train = self.selected_train.get()
            carriage = self.selected_carriage.get()
            
            # Request ke Server
            url = f"{API_URL}/sensor_readings/train/{train}?limit=300"
            res = requests.get(url, timeout=3)
            
            if res.status_code == 200:
                json_data = res.json()
                if json_data['status'] == 'success':
                    data = [d for d in json_data['data'] if d.get('carriage_id') == carriage]
                    data.reverse() # Urutkan lama -> baru
                    
                    # ⚠️ PERBAIKAN PENTING DI SINI:
                    # Jangan update GUI di sini! Panggil self.after untuk pindah ke Main Thread
                    self.after(0, self.update_plots, data)
                    
                    # Update status text juga harus di main thread
                    self.after(0, lambda: self.lbl_status.configure(text="Connected (Live) 🟢", text_color="#4ADE80"))

        except Exception as e:
            print(f"Error Fetch: {e}")
            self.after(0, lambda: self.lbl_status.configure(text="Disconnect 🔴", text_color="red"))

    def update_plots(self, data):
        # Fungsi ini AMAN dijalankan karena sudah dipanggil lewat self.after (Main Thread)
        
        wheels = {f"W-{i}": {'vib': [], 'temp': []} for i in range(1, 5)}
        
        # Pilah data per roda
        for item in data:
            wid = item.get('wheel_id')
            if wid in wheels:
                val = float(item['value'])
                if item['sensor_type'] == 'vibration':
                    wheels[wid]['vib'].append(val)
                else:
                    wheels[wid]['temp'].append(val)

        for wid, sensors in wheels.items():
            # --- UPDATE GETARAN ---
            line_v, ax_v = self.lines[f"{wid}_vib"]
            
            # Cek jika data ada
            if len(sensors['vib']) > 0:
                x_data = range(len(sensors['vib']))
                line_v.set_data(x_data, sensors['vib'])
                
                # Scroll Sumbu X (Biar jalan)
                ax_v.set_xlim(max(0, len(sensors['vib']) - 50), len(sensors['vib']) + 5)
                
                # Auto Scale Sumbu Y (Zoom in/out otomatis)
                ax_v.relim()
                ax_v.autoscale_view()
            
            # --- UPDATE SUHU ---
            line_t, ax_t = self.lines[f"{wid}_temp"]
            
            if len(sensors['temp']) > 0:
                x_data_t = range(len(sensors['temp']))
                line_t.set_data(x_data_t, sensors['temp'])
                
                ax_t.set_xlim(max(0, len(sensors['temp']) - 50), len(sensors['temp']) + 5)
                
                ax_t.relim()
                ax_t.autoscale_view()
        
        # Gambar ulang canvas
        self.canvas.draw()

if __name__ == "__main__":
    app = MRTDashboard()
    app.mainloop()