import network
import time
import ujson
from umqtt.simple import MQTTClient
from machine import Pin, I2C, reset
import mpu6050
import mlx90614

# --- KONFIGURASI ---
WIFI_SSID = "Christian"
WIFI_PASS = "19021973"
MQTT_BROKER = "192.168.100.32"
MQTT_TOPIC = b"mrt/sensor/roda"
TRAIN_ID = "TR-001"
WHEEL_ID= "W-2"
CARRIAGE_ID = "G-1"
READ_INTERVAL = 5  # detik

# --- KONEKSI WIFI ---
def connect_wifi(max_retry=10):
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    if wlan.isconnected():
        print('Wi-Fi Sudah Terhubung:', wlan.ifconfig()[0])
        return True
    
    print('Menghubungkan ke Wi-Fi...')
    wlan.connect(WIFI_SSID, WIFI_PASS)
    
    retry = 0
    while not wlan.isconnected() and retry < max_retry:
        print(f"Percobaan {retry+1}/{max_retry}")
        time.sleep(1)
        retry += 1
    
    if wlan.isconnected():
        print('Wi-Fi Terhubung:', wlan.ifconfig()[0])
        return True
    else:
        print('Wi-Fi Gagal Terhubung')
        return False

# --- SETUP MQTT ---
def setup_mqtt():
    try:
        client = MQTTClient("esp32-mrt", MQTT_BROKER, keepalive=60)
        client.connect()
        print("Terhubung ke MQTT Broker")
        return client
    except Exception as e:
        print(f"Gagal konek Broker: {e}")
        return None

# --- RECONNECT MQTT ---
def reconnect_mqtt(client):
    try:
        client.connect()
        print("MQTT Reconnect Berhasil")
        return True
    except:
        print("MQTT Reconnect Gagal")
        return False

# --- PUBLISH DENGAN RETRY ---
def publish_data(client, topic, payload, max_retry=3):
    for attempt in range(max_retry):
        try:
            client.publish(topic, payload)
            return True
        except Exception as e:
            print(f"Publish gagal (attempt {attempt+1}): {e}")
            if attempt < max_retry - 1:
                time.sleep(1)
                reconnect_mqtt(client)
    return False

# --- PROGRAM UTAMA ---
def main():
    # 1. Koneksi WiFi
    if not connect_wifi():
        print("Restart dalam 10 detik...")
        time.sleep(10)
        reset()
    
    # 2. Setup Sensor
    try:
        i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)
        print("Scanning I2C:", [hex(x) for x in i2c.scan()])
        
        mpu = mpu6050.MPU6050(i2c)
        mlx = mlx90614.MLX90614(i2c)
        print("Sensor Siap (MPU6050 + MLX90614)")
    except Exception as e:
        print(f"Sensor Error: {e}")
        print("Restart dalam 10 detik...")
        time.sleep(10)
        reset()
    
    # 3. Setup MQTT
    client = setup_mqtt()
    if not client:
        print("Restart dalam 10 detik...")
        time.sleep(10)
        reset()
    
    # 4. Loop Utama
    error_count = 0
    max_errors = 10
    
    print("\n🚀 Mulai Monitoring...\n")
    
    while True:
        try:
            # Cek WiFi
            wlan = network.WLAN(network.STA_IF)
            if not wlan.isconnected():
                print("WiFi Terputus, Reconnecting...")
                connect_wifi()
            
            # Baca Sensor MPU6050
            mpu_data = mpu.get_values()
            val_getaran = mpu_data["AcZ"] / 16384.0  # Konversi ke g
            
            # Baca Sensor MLX90614
            val_suhu = mlx.read_object_temp()
            
            # Kirim Data Getaran
            payload_vib = ujson.dumps({
                "train_id": TRAIN_ID,
                "carriage_id": CARRIAGE_ID,
                "sensor_id": "MPU-Roda-1",
                "wheel_id": WHEEL_ID,
                "sensor_type": "vibration",
                "value": round(val_getaran, 3),
                "unit": "g",
                "timestamp": time.time()
            })
            
            success_vib = publish_data(client, MQTT_TOPIC, payload_vib)
            
            # Kirim Data Suhu
            payload_temp = ujson.dumps({
                "train_id": TRAIN_ID,
                "carriage_id": CARRIAGE_ID,
                "sensor_id": "MLX-Roda-1",
                "wheel_id": WHEEL_ID,
                "sensor_type": "temperature",
                "value": round(val_suhu, 2),
                "unit": "C",
                "timestamp": time.time()
            })
            
            success_temp = publish_data(client, MQTT_TOPIC, payload_temp)
            
            # Status
            if success_vib and success_temp:
                print(f"Getaran={val_getaran:.3f}g | Suhu={val_suhu:.2f}°C |")
                error_count = 0  # Reset error counter
            else:
                print(f"Publish Sebagian Gagal")
                error_count += 1
            
            # Safety: Reset jika terlalu banyak error
            if error_count >= max_errors:
                print(f"Terlalu banyak error ({error_count}), Restart...")
                time.sleep(5)
                reset()
            
        except OSError as e:
            print(f"Sensor/MQTT Error: {e}")
            error_count += 1
            
            # Coba reconnect MQTT
            if not reconnect_mqtt(client):
                client = setup_mqtt()
            
            time.sleep(2)
            
        except Exception as e:
            print(f"Unexpected Error: {e}")
            error_count += 1
            time.sleep(2)
        
        time.sleep(READ_INTERVAL)

# Jalankan program
try:
    main()
except KeyboardInterrupt:
    print("\nProgram Dihentikan")
except Exception as e:
    print(f"\n💥 Fatal Error: {e}")
    print("Restart dalam 10 detik...")
    time.sleep(10)
    reset()