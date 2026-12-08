const ctxEcg = document.getElementById("ecgChart").getContext("2d");
const ecgChart = new Chart(ctxEcg, {
  type: "line",
  data: {
    labels: [],
    datasets: [{
      label: "ECG (ADC 12 bits)",
      data: [],
      borderColor: "#dc2626",
      borderWidth: 2,
      pointRadius: 0,
      tension: 0.2
    }]
  },
  options: {
    animation: false,
    responsive: true,
    plugins: { legend: { display: false } },
    scales: {
      x: { display: false },
      y: { min: 0, max: 4095 }
    }
  }
});

const ctxVitals = document.getElementById("vitalsChart").getContext("2d");
const vitalsChart = new Chart(ctxVitals, {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "Temp (°C)", data: [], borderColor: "#f59e0b", tension: 0.25 },
      { label: "BPM", data: [], borderColor: "#ef4444", tension: 0.25 },
      { label: "SpO₂ (%)", data: [], borderColor: "#2563eb", tension: 0.25 }
    ]
  },
  options: {
    animation: false,
    responsive: true
  }
});

async function rafraichirEcg() {
  try {
    const res = await fetch(`/api/ecg/?patient=${encodeURIComponent(PATIENT_ACTIF)}`);
    const data = await res.json();
    const statusEl = document.getElementById("ecgStatus");

    if (!data.electrode_ok) {
      statusEl.textContent = "ALERTE : Électrode ECG détachée (LO+ / LO-)";
      statusEl.className = "small text-danger fw-bold";
    } else if (data.samples && data.samples.length > 0) {
      statusEl.textContent = "Signal ECG actif";
      statusEl.className = "small text-success fw-semibold";
      ecgChart.data.labels = data.samples.map((_, i) => i + 1);
      ecgChart.data.datasets[0].data = data.samples;
      ecgChart.update();
    } else {
      statusEl.textContent = "En attente d'échantillons ECG...";
      statusEl.className = "small text-muted";
    }
  } catch (err) {
    console.error("Erreur ECG :", err);
  }
}

async function rafraichirEtat() {
  try {
    const res = await fetch(`/api/etat/?patient=${encodeURIComponent(PATIENT_ACTIF)}`);
    const data = await res.json();

    const badge = document.getElementById("badgeStatut");
    if (data.statut === "en_ligne") {
      badge.textContent = "En ligne";
      badge.className = "badge bg-success";
    } else {
      badge.textContent = "Hors ligne";
      badge.className = "badge bg-secondary";
    }

    const a = data.actuel;
    document.getElementById("valTemp").textContent = a.temp !== null ? `${a.temp.toFixed(1)} °C` : "--.- °C";
    document.getElementById("majTemp").textContent = `Dernière mesure : ${a.date}`;
    document.getElementById("valBpm").textContent = a.bpm ? `${a.bpm} BPM` : "-- BPM";
    document.getElementById("valSpo2").textContent = a.spo2 ? `${a.spo2} %` : "-- %";

    vitalsChart.data.labels = data.historique.labels;
    vitalsChart.data.datasets[0].data = data.historique.temp;
    vitalsChart.data.datasets[1].data = data.historique.bpm;
    vitalsChart.data.datasets[2].data = data.historique.spo2;
    vitalsChart.update();

    const box = document.getElementById("listeAlertes");
    if (!data.alertes || data.alertes.length === 0) {
      box.innerHTML = `<p class="text-muted small mb-0">Aucune alerte active.</p>`;
    } else {
      box.innerHTML = data.alertes.map(al => `
        <div class="alert ${al.niveau === "critique" ? "alert-danger" : "alert-warning"} py-2 px-3 mb-2 d-flex justify-content-between align-items-center">
          <div>
            <div class="fw-bold small">${al.message}</div>
            <div class="text-muted" style="font-size:0.75rem;">${al.date}</div>
          </div>
          <button class="btn btn-sm btn-outline-dark" onclick="acquitter(${al.id})">OK</button>
        </div>
      `).join("");
    }
  } catch (err) {
    console.error("Erreur état :", err);
  }
}

async function acquitter(id) {
  await fetch(`/api/alerte/${id}/acquitter/`, {
    method: "POST",
    headers: { "X-CSRFToken": CSRF_TOKEN }
  });
  rafraichirEtat();
}

setInterval(rafraichirEcg, 300);
setInterval(rafraichirEtat, 2000);
rafraichirEcg();
rafraichirEtat();