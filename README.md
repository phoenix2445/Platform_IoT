MRT Wheel Predictive Maintenance (IoT)
Sistem pemantauan kesehatan roda kereta MRT secara real-time menggunakan sensor getaran dan suhu untuk mencegah kecelakaan dan mengoptimalkan jadwal perawatan.

Fitur Utama
- Real-time Monitoring: Pantau getaran (MPU-6050) dan suhu (MLX90614) roda.
- Multi-Platform: Dashboard Desktop (Python) & Aplikasi Mobile (Android).
- Early Warning: Deteksi otomatis anomali pada roda spesifik (ID Roda).
- Scalable Architecture: Menggunakan kombinasi MQTT dan REST API untuk efisiensi data.

Tech Stack
- Hardware: ESP32, MPU-6050 (Vibration), MLX90614 (Thermal).
- Backend: Node.js (Express), Supabase (PostgreSQL).
- Communication: MQTT & HTTP.
- Frontend: Python (CustomTkinter) & Kotlin (Android).

Arsitektur Sistem
- Device: ESP32 mengumpulkan data dari 12 sensor per gerbong.
- Network: Data dikirim via MQTT ke Broker, lalu diteruskan ke Database.
- Application:
- Desktop: Untuk operator pusat (OCC) memantau seluruh armada.
- Mobile: Untuk teknisi lapangan mengecek kondisi roda spesifik.
