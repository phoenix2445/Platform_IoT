require('dotenv').config();

const express = require('express');
const bodyParser = require('body-parser');
const cors = require('cors');
const morgan = require('morgan');
const rateLimit = require('express-rate-limit');
const { createClient } = require('@supabase/supabase-js');

// KONFIGURASI
const PORT = process.env.PORT || 3000;
const SUPABASE_URL = process.env.SUPABASE_URL;
const SUPABASE_KEY = process.env.SUPABASE_KEY;
const TABLE_SENSOR = process.env.TABLE_SENSOR || 'sensor_readings';
const TABLE_ANALYSIS = process.env.TABLE_ANALYSIS || 'analysis_results';
const NODE_ENV = process.env.NODE_ENV || 'development';

// Validasi Env
if (!SUPABASE_URL || !SUPABASE_KEY) {
    console.error("❌ ERROR: File .env belum disetting atau Supabase URL/Key hilang.");
    console.error("   Pastikan file .env berisi SUPABASE_URL dan SUPABASE_KEY");
    process.exit(1);
}

// INISIALISASI
const app = express();
const supabase = createClient(SUPABASE_URL, SUPABASE_KEY);

app.use(bodyParser.json());
app.use(cors()); // Izinkan akses dari Android/Desktop

if (NODE_ENV === 'development') {
    app.use(morgan('dev'));
}

const sensorLimiter = rateLimit({
    windowMs: 60 * 1000,
    max: 1000, // Max 500 request per menit per IP
    message: { 
        status: "error", 
        message: "Terlalu banyak request, santai dulu..." 
    },
    standardHeaders: true,
    legacyHeaders: false,
});

console.log("🚀 Menyiapkan REST API Server untuk MRT (Support Wheel ID)...");

// --- FUNGSI VALIDASI UPDATE (+ wheel_id) ---
function validasiDataSensor(data) {
    const errors = [];
    
    if (!data.train_id || typeof data.train_id !== 'string') {
        errors.push("train_id harus berupa string (Contoh: TR-001)");
    }
    
    if (!data.carriage_id || typeof data.carriage_id !== 'string') {
        errors.push("carriage_id harus berupa string (Contoh: G-1)");
    }

    // Validasi Roda (BARU)
    if (!data.wheel_id || typeof data.wheel_id !== 'string') {
        errors.push("wheel_id harus berupa string (Contoh: W-1)");
    }
    
    if (!data.sensor_type || typeof data.sensor_type !== 'string') {
        errors.push("sensor_type harus string (vibration/temperature)");
    }
    
    if (data.value === undefined || data.value === null) {
        errors.push("value tidak boleh kosong");
    }
    
    if (typeof data.value !== 'number') {
        errors.push("value harus berupa angka");
    }
    
    return errors;
}

function successResponse(data, message = "Success") {
    return {
        status: "success",
        message: message,
        data: data,
        timestamp: new Date().toISOString()
    };
}

function errorResponse(message, errors = null) {
    const response = {
        status: "error",
        message: message,
        timestamp: new Date().toISOString()
    };
    if (errors) response.errors = errors;
    return response;
}

// --- ENDPOINTS API ---

// 1. ROOT (Dokumentasi JSON)
app.get('/', (req, res) => {
    res.json({
        name: "MRT IoT REST API",
        version: "3.5 (Wheel Update)",
        status: "running",
        endpoints: {
            postData: "POST /sensor_readings",
            latest: "GET /sensor_readings/latest",
            byTrain: "GET /sensor_readings/train/:train_id",
            alerts: "GET /analysis_results"
        }
    });
});

// 2. MONITORING DASHBOARD (Dokumentasi HTML)
app.get('/monitoring', (req, res) => {
    res.send(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>MRT IoT Server</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                body { font-family: sans-serif; background: #1e293b; color: white; padding: 20px; display: flex; justify-content: center; }
                .container { background: #334155; padding: 40px; border-radius: 15px; max-width: 800px; width: 100%; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }
                h1 { color: #38bdf8; margin-top: 0; }
                .badge { background: #10b981; padding: 5px 15px; border-radius: 20px; font-size: 14px; font-weight: bold; }
                code { background: #0f172a; padding: 15px; display: block; border-radius: 8px; font-family: monospace; color: #fbbf24; margin: 10px 0; white-space: pre-wrap; }
                .info { margin-bottom: 20px; line-height: 1.6; }
                a { color: #38bdf8; text-decoration: none; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🚄 MRT IoT Server</h1>
                <span class="badge">ONLINE</span>
                
                <div class="info">
                    <p>Server Backend untuk sistem monitoring MRT (Unit -> Gerbong -> Roda).</p>
                    <strong>Info Server:</strong><br>
                    Port: ${PORT} | Env: ${NODE_ENV}<br>
                    DB Table: ${TABLE_SENSOR}
                </div>

                <div class="info">
                    <strong>Format Data Baru (JSON):</strong>
                    <code>{
    "train_id": "TR-001",
    "carriage_id": "G-1",
    "wheel_id": "W-1",      <-- KOLOM BARU
    "sensor_type": "vibration",
    "value": 2.5
}</code>
                </div>
                
                <div class="info">
                    <strong>Endpoint List:</strong><br>
                    GET <a href="/sensor_readings/latest">/sensor_readings/latest</a> (Cek Data Masuk)<br>
                    GET <a href="/analysis_results">/analysis_results</a> (Cek Alert)<br>
                    GET <a href="/sensor_readings/train/TR-001">/sensor_readings/train/TR-001</a>
                </div>
            </div>
        </body>
        </html>
    `);
});

// 3. POST DATA SENSOR (UTAMA)
app.post('/sensor_readings', sensorLimiter, async (req, res) => {
    const dataMasuk = req.body;
    
    // Log Terminal biar kelihatan pas demo
    console.log(`\n📡 [DATA MASUK] ${new Date().toLocaleTimeString()}`);
    console.log(`   Unit: ${dataMasuk.train_id} | Gerbong: ${dataMasuk.carriage_id} | Roda: ${dataMasuk.wheel_id}`);
    console.log(`   Tipe: ${dataMasuk.sensor_type} | Nilai: ${dataMasuk.value}`);
    
    // 1. Validasi Input
    const errors = validasiDataSensor(dataMasuk);
    if (errors.length > 0) {
        console.log("⚠️ Validasi Gagal:", errors);
        return res.status(400).json(errorResponse("Data tidak valid", errors));
    }
    
    try {
        // 2. Siapkan Objek untuk Database
        const dataToInsert = {
            train_id: dataMasuk.train_id,
            carriage_id: dataMasuk.carriage_id,
            wheel_id: dataMasuk.wheel_id,   // 👈 WAJIB ADA DI SUPABASE
            sensor_type: dataMasuk.sensor_type,
            value: dataMasuk.value,
            // Jika sensor_id tidak dikirim, kita buat otomatis (Opsional)
            sensor_id: dataMasuk.sensor_id || `${dataMasuk.sensor_type}-${dataMasuk.wheel_id}`,
            created_at: new Date().toISOString()
        };
        
        // 3. Insert ke Supabase
        const { data, error } = await supabase
            .from(TABLE_SENSOR)
            .insert([dataToInsert])
            .select();
        
        if (error) {
            console.error("❌ DB Error:", error.message);
            return res.status(500).json(errorResponse("Gagal simpan ke DB", [error.message]));
        }
        
        console.log(`✅ Tersimpan! ID: ${data[0].id}`);
        
        return res.status(200).json({
            status: "success",
            id: data[0].id,
            created_at: data[0].created_at
        });
        
    } catch (e) {
        console.error("⚠️ Server Error:", e.message);
        return res.status(500).json(errorResponse("Internal Server Error"));
    }
});

// 4. GET LATEST DATA
app.get('/sensor_readings/latest', async (req, res) => {
    const limit = parseInt(req.query.limit) || 10;
    try {
        const { data, error } = await supabase
            .from(TABLE_SENSOR)
            .select('*')
            .order('created_at', { ascending: false })
            .limit(limit);
        
        if (error) throw error;
        return res.json(successResponse(data, `${data.length} data terbaru`));
    } catch (e) {
        return res.status(500).json(errorResponse(e.message));
    }
});

// 5. GET BY TRAIN ID
app.get('/sensor_readings/train/:train_id', async (req, res) => {
    const { train_id } = req.params;
    const limit = parseInt(req.query.limit) || 50;
    
    try {
        const { data, error } = await supabase
            .from(TABLE_SENSOR)
            .select('*')
            .eq('train_id', train_id)
            .order('created_at', { ascending: false })
            .limit(limit);
        
        if (error) throw error;
        return res.json(successResponse(data));
    } catch (e) {
        return res.status(500).json(errorResponse(e.message));
    }
});

// 6. GET ANALYSIS RESULTS (ALERTS)
app.get('/analysis_results', async (req, res) => {
    try {
        const limit = parseInt(req.query.limit) || 50;
        const { data, error } = await supabase
            .from(TABLE_ANALYSIS)
            .select('*')
            .order('created_at', { ascending: false })
            .limit(limit);
        
        if (error) throw error;
        return res.json(data); // Return Array langsung biar gampang diparsing Android
    } catch (e) {
        return res.status(500).json(errorResponse(e.message));
    }
});

// 404 Handler
app.use((req, res) => {
    res.status(404).json(errorResponse("Endpoint tidak ditemukan"));
});

// START SERVER
const server = app.listen(PORT, '0.0.0.0', () => {
    console.log(`\n===================================================`);
    console.log(`✅ API SERVER SIAP (Update Roda)`);
    console.log(`===================================================`);
    console.log(`📡 Local:     http://localhost:${PORT}`);
    console.log(`🌍 Network:   http://[IP_LAPTOP_KAMU]:${PORT}`);
    console.log(`📊 Dashboard: http://localhost:${PORT}/monitoring`);
    console.log(`===================================================\n`);
});