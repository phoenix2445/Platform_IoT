const mqtt = require('mqtt');
const axios = require('axios');

// --- KONFIGURASI ---
// Ganti dengan IP VM/Laptop tempat MQTT Broker berjalan
const MQTT_BROKER = "192.168.100.32"; 
const MQTT_PORT = 1883;
const MQTT_TOPIC = "mrt/sensor/roda";

// URL API Node.js (Pastikan port sama dengan api.js)
const REST_API_URL = "http://localhost:3000/sensor_readings";

// --- INISIALISASI ---
console.log("🔄 Menghubungkan ke MQTT Broker...");
const client = mqtt.connect(`mqtt://${MQTT_BROKER}:${MQTT_PORT}`);

client.on('connect', () => {
    console.log(`✅ Terhubung ke Broker MQTT (${MQTT_BROKER})`);
    client.subscribe(MQTT_TOPIC, (err) => {
        if (!err) {
            console.log(`📡 Mendengarkan topik: ${MQTT_TOPIC}`);
        } else {
            console.error("❌ Gagal subscribe:", err);
        }
    });
});

client.on('message', async (topic, message) => {
    const payloadStr = message.toString();
    
    // Tampilkan data mentah
    // console.log(`\n[MQTT Raw] ${payloadStr}`); 

    try {
        // 1. Parsing JSON
        const jsonData = JSON.parse(payloadStr);

        // 2. Logging Cantik (Biar enak dilihat pas Demo)
        console.log(`\n📨 [DATA MASUK]`);
        console.log(`   Unit: ${jsonData.train_id} | Gerbong: ${jsonData.carriage_id} | Roda: ${jsonData.wheel_id}`);
        console.log(`   Sensor: ${jsonData.sensor_type} | Nilai: ${jsonData.value}`);

        // 3. Validasi Sederhana sebelum dikirim
        if (!jsonData.wheel_id) {
            console.warn("⚠️ PERINGATAN: Data tidak memiliki 'wheel_id'. API mungkin menolak.");
        }

        // 4. Kirim ke REST API via HTTP POST
        process.stdout.write("   Mengirim ke API... "); // Print tanpa enter
        
        const response = await axios.post(REST_API_URL, jsonData);
        
        console.log(`✅ OK! (Status: ${response.status})`);
        // console.log(`   ID Database: ${response.data.id}`);

    } catch (error) {
        console.log("❌ GAGAL"); // Baris baru setelah "Mengirim ke API..."
        
        if (error.response) {
            // Server API menolak (misal: Data tidak lengkap)
            console.error(`   Server Menolak: ${error.response.status} - ${JSON.stringify(error.response.data)}`);
        } else if (error.request) {
            // Server API mati
            console.error("   Server REST API Mati/Tidak Konek (Cek node api.js)");
        } else if (error instanceof SyntaxError) {
            console.error("   Format JSON dari ESP32 Salah/Rusak!");
        } else {
            console.error("   Error Lainnya:", error.message);
        }
    }
});

client.on('error', (err) => {
    console.error("❌ Error Koneksi MQTT:", err.message);
});