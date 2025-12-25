import paho.mqtt.client as mqtt
import json
import time
import random
import threading

# --- KONFIGURASI ---
MQTT_BROKER = "192.168.100.32" 
MQTT_PORT = 1883
MQTT_TOPIC = "mrt/sensor/roda"

# --- SIMULASI KERETA ---
class DummyTrain(threading.Thread):
    def __init__(self, index):
        threading.Thread.__init__(self)
        self.index = index
        self.daemon = True
        self.running = True 
        
        # Train_id acak: TR-001 sampai TR-005
        self.train_id = f"TR-{random.randint(1, 5):03d}" 
        
        # Carriage_id acak: G-1 sampai G-4
        self.carriage_id = f"G-{random.randint(1, 4)}"
        
        self.mqtt_client_id = f"dummy-esp32-{index}-{random.randint(1000,9999)}"
        
        # Status Kesehatan (30% Rusak, 70% Sehat)
        self.is_broken = random.choices([True, False], weights=[0.3, 0.7])[0]
        
        # Jika Rusak, pilih salah satu roda (1-4) yang bermasalah secara acak
        # Jika Sehat, set -1 (tidak ada yang rusak)
        self.broken_wheel_index = random.randint(1, 4) if self.is_broken else -1
        
        self.client = mqtt.Client(client_id=self.mqtt_client_id)

    def stop(self):
        """Method untuk menghentikan thread dengan aman"""
        self.running = False

    def run(self):
        try:
            self.client.connect(MQTT_BROKER, MQTT_PORT, 60)
            status = f"RUSAK (Roda W-{self.broken_wheel_index})" if self.is_broken else "SEHAT TOTAL"
            print(f"[{self.train_id} | {self.carriage_id}] Siap! Status: {status}")
        except Exception as e:
            print(f"[{self.train_id}] Gagal Konek ke Broker {MQTT_BROKER}: {e}")
            return

        self.client.loop_start()

        while self.running:
            # --- LOOP UNTUK 4 RODA (W-1 s/d W-4) ---
            for i in range(1, 5):
                wheel_id = f"W-{i}"
                
                # Buat Sensor ID Unik (Unit-Gerbong-Roda)
                # Contoh: MPU-TR-001-G-1-W-1
                sensor_vib_id = f"MPU-{self.train_id}-{self.carriage_id}-{wheel_id}"
                sensor_temp_id = f"MLX-{self.train_id}-{self.carriage_id}-{wheel_id}"

                # Logika Kerusakan:
                # Jika status kereta RUSAK DAN ini adalah roda yang rusak -> Nilai Tinggi
                is_this_wheel_bad = (self.is_broken and i == self.broken_wheel_index)

                if is_this_wheel_bad:
                    # Getaran Bahaya (> 2.5g) & Panas
                    val_getaran = round(random.uniform(3.5, 6.5), 2)
                    val_suhu = round(random.uniform(60.0, 95.0), 2)
                else:
                    # Normal
                    val_getaran = round(random.uniform(0.2, 1.5), 2)
                    val_suhu = round(random.uniform(30.0, 45.0), 2)

                # --- PAYLOAD DENGAN WHEEL_ID ---
                
                # 1. Payload Getaran
                payload_vib = {
                    "train_id": self.train_id,      
                    "carriage_id": self.carriage_id,
                    "wheel_id": wheel_id,        # <--- SUDAH ADA WHEEL ID
                    "sensor_id": sensor_vib_id,
                    "sensor_type": "vibration",      
                    "value": val_getaran             
                }

                # 2. Payload Suhu
                payload_temp = {
                    "train_id": self.train_id,
                    "carriage_id": self.carriage_id,
                    "wheel_id": wheel_id,        # <--- SUDAH ADA WHEEL ID
                    "sensor_id": sensor_temp_id,
                    "sensor_type": "temperature",
                    "value": val_suhu
                }

                try:
                    # Publish ke MQTT
                    self.client.publish(MQTT_TOPIC, json.dumps(payload_vib))
                    self.client.publish(MQTT_TOPIC, json.dumps(payload_temp))
                    
                    # Log khusus jika ini roda yang rusak biar kelihatan bedanya
                    if is_this_wheel_bad:
                        print(f"⚠️ {self.train_id} {self.carriage_id} [{wheel_id}]: ANOMALI! Vib={val_getaran}g")
                    
                except Exception as e:
                    print(f"[{self.train_id}] Error publishing: {e}")

                # Jeda kecil antar roda (biar tidak flood)
                time.sleep(0.2)

            # Jeda antar update gerbong (3-6 detik)
            time.sleep(random.uniform(3.0, 6.0))

        print(f" [{self.train_id}] Disconnecting...")
        self.client.loop_stop()
        self.client.disconnect()

# --- PROGRAM UTAMA ---
if __name__ == "__main__":
    print("=== MRT DUMMY DATA GENERATOR (WITH WHEEL ID) ===")
    print(f"Target Broker: {MQTT_BROKER}")
    print("-" * 40)
    
    try:
        jumlah_dummy = int(input("Mau simulasi berapa gerbong? (Contoh: 3): "))
    except:
        jumlah_dummy = 1

    print(f"\nMenyiapkan {jumlah_dummy} gerbong palsu...")
    print("Setiap gerbong akan mengirim data untuk 4 Roda (W-1 s/d W-4)")
    
    threads = []
    
    for i in range(1, jumlah_dummy + 1):
        t = DummyTrain(i)
        threads.append(t)
        t.start()
        time.sleep(1) # Jeda start

    print("-" * 40)
    print("Simulasi berjalan... Tekan Ctrl+C untuk stop.")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Menghentikan simulasi...")
        
        for t in threads:
            t.stop()

        print("Menunggu semua koneksi putus...")
        for t in threads:
            t.join(timeout=5)
        
        print("Selesai.")