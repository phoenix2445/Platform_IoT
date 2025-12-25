package com.example.aplikasiplatformiot

import android.graphics.Color
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.github.mikephil.charting.charts.LineChart
import com.github.mikephil.charting.components.XAxis
import com.github.mikephil.charting.data.Entry
import com.github.mikephil.charting.data.LineData
import com.github.mikephil.charting.data.LineDataSet
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.GET
import retrofit2.http.Path
import retrofit2.http.Query

// --- MODEL DATA (Sama) ---
data class ApiResponse(val status: String, val data: List<SensorData>)
data class SensorData(
    val value: Double,
    val sensor_type: String,
    val carriage_id: String?,
    val wheel_id: String?,
    val created_at: String
)
data class AlertData(val train_id: String, val description: String, val created_at: String)

interface MrtApiService {
    @GET("/sensor_readings/train/{id}")
    suspend fun getHistory(@Path("id") trainId: String, @Query("limit") limit: Int = 200): ApiResponse // Ambil lebih banyak data (200)
    @GET("/analysis_results")
    suspend fun getAlerts(@Query("limit") limit: Int = 5): List<AlertData>
}

class MainActivity : AppCompatActivity() {

    private val BASE_URL = "http://10.0.2.2:3000/"

    // View: 8 Grafik
    private lateinit var charts: List<Pair<LineChart, LineChart>>
    private lateinit var tvStatus: TextView
    private lateinit var alertContainer: LinearLayout
    private lateinit var btnSelectTrain: androidx.cardview.widget.CardView
    private lateinit var tvUnitName: TextView
    private lateinit var btnSelectCarriage: androidx.cardview.widget.CardView
    private lateinit var tvCarriageName: TextView

    private lateinit var apiService: MrtApiService
    private var monitoringJob: Job? = null
    private var selectedTrainId = "TR-001"
    private var selectedCarriageId = "G-1"

    // Data List
    private val trainList = arrayOf("TR-001", "TR-002", "TR-003", "TR-004", "TR-005")
    private val carriageList = arrayOf("G-1", "G-2", "G-3", "G-4")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tvStatus = findViewById(R.id.tvStatus)
        alertContainer = findViewById(R.id.alertContainer)
        btnSelectTrain = findViewById(R.id.btnSelectTrain)
        tvUnitName = findViewById(R.id.tvUnitName)
        btnSelectCarriage = findViewById(R.id.btnSelectCarriage)
        tvCarriageName = findViewById(R.id.tvCarriageName)

        // Mapping 8 Grafik (Pasangan Vib & Temp)
        charts = listOf(
            Pair(findViewById(R.id.chartVib1), findViewById(R.id.chartTemp1)), // Roda 1
            Pair(findViewById(R.id.chartVib2), findViewById(R.id.chartTemp2)), // Roda 2
            Pair(findViewById(R.id.chartVib3), findViewById(R.id.chartTemp3)), // Roda 3
            Pair(findViewById(R.id.chartVib4), findViewById(R.id.chartTemp4))  // Roda 4
        )

        // Setup Style Semua Grafik
        charts.forEach { (vib, temp) ->
            setupChartStyle(vib, "Vib")
            setupChartStyle(temp, "Temp")
        }

        val retrofit = Retrofit.Builder()
            .baseUrl(BASE_URL)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        apiService = retrofit.create(MrtApiService::class.java)

        btnSelectTrain.setOnClickListener {
            showSelector("Pilih Unit", trainList) { selected ->
                selectedTrainId = selected
                tvUnitName.text = "$selected ▼"
                restartMonitoring()
            }
        }

        btnSelectCarriage.setOnClickListener {
            showSelector("Pilih Gerbong", carriageList) { selected ->
                selectedCarriageId = selected
                tvCarriageName.text = "$selected ▼"
                restartMonitoring()
            }
        }

        startMonitoring()
    }

    private fun showSelector(title: String, items: Array<String>, onSelected: (String) -> Unit) {
        val builder = androidx.appcompat.app.AlertDialog.Builder(this)
        builder.setTitle(title)
        builder.setItems(items) { _, which -> onSelected(items[which]) }
        builder.show()
    }

    private fun restartMonitoring() {
        monitoringJob?.cancel()
        tvStatus.text = "Refresh..."
        tvStatus.setTextColor(Color.YELLOW)
        charts.forEach { (vib, temp) -> vib.clear(); temp.clear() }
        startMonitoring()
    }

    private fun setupChartStyle(chart: LineChart, type: String) {
        chart.description.isEnabled = false
        chart.legend.isEnabled = false
        chart.setTouchEnabled(false) // Tetap matikan sentuhan biar tidak geser-geser tidak sengaja
        chart.axisRight.isEnabled = false

        // --- SETTING SUMBU Y (KIRI) AGAR AUTO SCALE ---
        chart.axisLeft.textColor = Color.LTGRAY
        chart.axisLeft.setDrawGridLines(true)
        chart.axisLeft.textSize = 10f // Huruf sumbu Y dibesarkan dikit

        // PENTING: Hapus batasan min/max biar auto-zoom
        chart.axisLeft.resetAxisMinimum()
        chart.axisLeft.resetAxisMaximum()

        // Opsional: Untuk getaran, mungkin tetap mulai dari 0 biar logis
        // Tapi untuk Suhu, biarkan floating (misal range 30-35 biar kelihatan naik turunnya)
        if (type == "Vib") {
            chart.axisLeft.axisMinimum = 0f
        }

        // --- SETTING SUMBU X (BAWAH) ---
        chart.xAxis.position = XAxis.XAxisPosition.BOTTOM
        chart.xAxis.setDrawLabels(false)
        chart.xAxis.setDrawGridLines(false)

        chart.setNoDataText(if(type == "Vib") "Vibration" else "Temp")
        chart.setNoDataTextColor(Color.DKGRAY)
    }

    private fun startMonitoring() {
        monitoringJob = lifecycleScope.launch(Dispatchers.IO) {
            while (isActive) {
                try {
                    val response = apiService.getHistory(selectedTrainId, 200)
                    val alerts = apiService.getAlerts()

                    withContext(Dispatchers.Main) {
                        if (response.status == "success") {
                            tvStatus.text = "Status: Live (4 Roda) 🟢"
                            tvStatus.setTextColor(Color.GREEN)
                            distributeDataToCharts(response.data)
                        }
                        updateAlertList(alerts)
                    }
                } catch (e: Exception) {
                    withContext(Dispatchers.Main) {
                        tvStatus.text = "Error: ${e.localizedMessage}"
                        tvStatus.setTextColor(Color.RED)
                    }
                }
                delay(3000) // 3 Detik refresh
            }
        }
    }

    private fun distributeDataToCharts(allData: List<SensorData>) {
        // Filter data milik gerbong ini
        val carriageData = allData.filter { it.carriage_id == selectedCarriageId }

        // Loop untuk 4 Roda
        for (i in 0 until 4) {
            val wheelId = "W-${i + 1}" // W-1, W-2, ...
            val wheelData = carriageData.filter { it.wheel_id == wheelId }.reversed()

            // Update Grafik Roda ke-i
            updateSingleChartPair(charts[i].first, charts[i].second, wheelData)
        }
    }

    private fun updateSingleChartPair(chartVib: LineChart, chartTemp: LineChart, dataList: List<SensorData>) {
        val vibEntries = ArrayList<Entry>()
        val tempEntries = ArrayList<Entry>()
        var idx = 0f

        for (item in dataList) {
            if (item.sensor_type == "vibration") vibEntries.add(Entry(idx, item.value.toFloat()))
            else tempEntries.add(Entry(idx, item.value.toFloat()))
            idx++
        }

        if (vibEntries.isNotEmpty()) {
            val set = LineDataSet(vibEntries, "Vib")
            set.color = Color.parseColor("#38BDF8")
            set.lineWidth = 1.5f
            set.setDrawCircles(false)
            set.setDrawValues(false)
            set.mode = LineDataSet.Mode.LINEAR
            chartVib.data = LineData(set)
            chartVib.invalidate()
        }

        if (tempEntries.isNotEmpty()) {
            val set = LineDataSet(tempEntries, "Temp")
            set.color = Color.parseColor("#FACC15")
            set.lineWidth = 1.5f
            set.setDrawCircles(false)
            set.setDrawValues(false)
            set.mode = LineDataSet.Mode.LINEAR
            chartTemp.data = LineData(set)
            chartTemp.invalidate()
        }
    }

    private fun updateAlertList(alerts: List<AlertData>) {
        alertContainer.removeAllViews()
        for (alert in alerts) {
            val tv = TextView(this)
            tv.text = "[${alert.train_id}] ${alert.description}"
            tv.setTextColor(Color.WHITE)
            tv.textSize = 12f
            alertContainer.addView(tv)
        }
    }
}