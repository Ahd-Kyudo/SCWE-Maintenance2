const appRoot = document.getElementById("app");
let role = appRoot.dataset.role;
let currentUser = appRoot.dataset.name;
let reports = [];
let categories = [];
let users = [];
let page = "dashboard";
let historyPeriod = "all";
let selectedId = null;
let wizardStep = 1;
let formData = {
  category: "",
  damage: "",
  building: "",
  floor: "",
  room: "",
  description: "",
  image: "",
};
let toastTimer;
const categoryColors = [
  "#fff2d9",
  "#e5f4fb",
  "#f4eefa",
  "#eaf4eb",
  "#fff0e8",
  "#e9effb",
];
const iconFor = (name) => categories.find((c) => c.name === name)?.icon || "🔧";
const statusClass = (status) => `status-${status.toLowerCase()}`;
const statusBadge = (status) =>
  `<span class="status ${statusClass(status)}">${escapeHtml(status)}</span>`;
const safe = (value) => escapeHtml(value || "");
function escapeHtml(value) {
  return String(value).replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        char
      ],
  );
}
async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new Error(body.error || "Terjadi kesalahan. Silakan coba kembali.");
  return body;
}
async function refreshData() {
  const results = await Promise.all([
    api("/api/reports"),
    api("/api/categories"),
    role === "admin" ? api("/api/users") : Promise.resolve([]),
  ]);
  [reports, categories, users] = results;
}
function showToast(message) {
  document.querySelector(".toast")?.remove();
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = message;
  document.body.appendChild(el);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.remove(), 3000);
}
function handleError(error) {
  showToast(error.message);
}
function navItems() {
  return role === "user"
    ? [
        ["dashboard", "▦", "Dashboard"],
        ["create", "＋", "Buat Laporan"],
        ["mine", "▤", "Laporan Saya"],
        ["history", "◷", "Riwayat Laporan"],
      ]
    : [
        ["dashboard", "▦", "Dashboard"],
        ["create", "＋", "Buat Laporan"],
        ["reports", "▤", "Manajemen Laporan"],
        ["categories", "◈", "Kategori Fasilitas"],
        ["damages", "⚒", "Jenis Kerusakan"],
        ["users", "♙", "Manajemen Pengguna"],
        ["history", "◷", "Riwayat Maintenance"],
      ];
}
function go(next) {
  page = next;
  selectedId = null;
  if (next === "create") {
    wizardStep = 1;
    formData = {
      category: "",
      damage: "",
      building: "",
      floor: "",
      room: "",
      description: "",
      image: "",
    };
  }
  render();
}
function openDetail(id) {
  selectedId = id;
  page = "detail";
  render();
}
function heading(title, subtitle, action = "") {
  return `<div class="page-heading"><div><h1>${title}</h1><p class="subtitle">${subtitle}</p></div>${action}</div>`;
}
function statsCards(list) {
  return `<div class="stats">${list.map((s) => `<div class="stat-card"><div class="stat-top"><span>${s.label}</span><span class="stat-icon" style="background:${s.bg};color:${s.color}">${s.icon}</span></div><div class="stat-number">${s.value}</div><div class="stat-foot">${s.foot || "Diperbarui hari ini"}</div></div>`).join("")}</div>`;
}
function reportRows(list, admin = false, limit = 99, dateField = "date") {
  if (!list.length)
    return `<tr><td colspan="${admin ? 7 : 5}"><div class="empty-state">Belum ada laporan untuk ditampilkan.</div></td></tr>`;
  return list
    .slice(0, limit)
    .map(
      (r) =>
        `<tr>${admin ? `<td><span class="report-title">${safe(r.id)}</span></td>` : ""}<td><div class="report-title">${safe(r.damage)}</div><div class="sub-cell">${safe(r.category)}</div></td>${admin ? `<td>${safe(r.reporter)}</td>` : ""}<td>${safe(r.building)}<div class="sub-cell">${safe(r.floor)} · ${safe(r.room)}</div></td><td>${safe(r[dateField] || r.date)}</td><td>${statusBadge(r.status)}</td><td>${admin ? `<button class="text-link" onclick="openReportEdit('${safe(r.id)}')">Ubah</button> ` : ""}<button class="text-link" onclick="openDetail('${safe(r.id)}')">Detail →</button></td></tr>`,
    )
    .join("");
}
function reportTable(list, admin = false, limit = 99, dateField = "date") {
  const sorted = [...list].sort((a, b) =>
    (dateField === "completed_date" ? b.completed_sort_date : b.sort_date || "").localeCompare(
      dateField === "completed_date" ? a.completed_sort_date : a.sort_date || "",
    ),
  );
  return `<div class="table-wrap"><table><thead><tr>${admin ? `<th>ID Laporan</th>` : ""}<th>Kerusakan</th>${admin ? `<th>Pelapor</th>` : ""}<th>Lokasi</th><th>Tanggal</th><th>Status</th><th></th></tr></thead><tbody>${reportRows(sorted, admin, limit, dateField)}</tbody></table></div>`;
}
function dashboardUser() {
  const data = reports;
  return `${heading(`Selamat pagi, ${safe(currentUser)} 👋`, "Pantau kondisi fasilitas dan laporkan kerusakan dengan mudah.", `<button class="btn btn-primary" onclick="go('create')">＋ Buat Laporan</button>`)}${statsCards(
    [
      {
        label: "Total Laporan",
        value: data.length,
        icon: "▤",
        bg: "#eaf4fb",
        color: "#2878b5",
        foot: '<span class="positive">●</span> Laporan Anda',
      },
      {
        label: "Menunggu",
        value: data.filter((r) => r.status === "Menunggu").length,
        icon: "◷",
        bg: "#fff4df",
        color: "#d59325",
      },
      {
        label: "Diproses",
        value: data.filter((r) => r.status === "Diproses").length,
        icon: "⚒",
        bg: "#eaf4fb",
        color: "#2878b5",
      },
      {
        label: "Selesai",
        value: data.filter((r) => r.status === "Selesai").length,
        icon: "✓",
        bg: "#e8f6f1",
        color: "#159477",
      },
    ],
  )}<div class="dashboard-grid"><div class="panel"><div class="panel-head"><div><h2>Laporan Terbaru</h2><small>Perkembangan laporan fasilitas Anda</small></div><button class="text-link" onclick="go('mine')">Lihat semua →</button></div>${reportTable([...data].reverse(), false, 4)}</div><div class="panel"><div class="panel-head"><div><h2>Informasi Status</h2><small>Alur penanganan laporan</small></div><span>ⓘ</span></div><div class="activity-list"><div class="activity"><div class="activity-icon" style="background:#fff5df;color:#c68a22">◷</div><div><strong>Menunggu</strong><p>Laporan diterima dan menunggu pemeriksaan petugas.</p></div></div><div class="activity"><div class="activity-icon">⚒</div><div><strong>Diproses</strong><p>Petugas sedang memeriksa atau memperbaiki kerusakan.</p></div></div><div class="activity"><div class="activity-icon" style="background:#e8f6f1;color:#159477">✓</div><div><strong>Selesai</strong><p>Perbaikan telah selesai. Terima kasih sudah melapor!</p></div></div><div class="activity"><div class="activity-icon" style="background:#fff0ef;color:#c64a4a">!</div><div><strong>Ditolak</strong><p>Alasan penolakan tersedia di detail laporan.</p></div></div></div></div></div>`;
}
function dashboardAdmin() {
  const total = reports.length,
    waiting = reports.filter((r) => r.status === "Menunggu").length,
    processing = reports.filter((r) => r.status === "Diproses").length,
    completed = reports.filter((r) => r.status === "Selesai").length;
  return `${heading("Dashboard Admin", "Ringkasan aktivitas maintenance asrama.", `<span class="date-chip">◷ &nbsp; ${new Date().toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })}</span>`)}${statsCards(
    [
      {
        label: "Total Laporan",
        value: total,
        icon: "▤",
        bg: "#eaf4fb",
        color: "#2878b5",
        foot: '<span class="positive">↑</span> Seluruh laporan',
      },
      {
        label: "Laporan Baru",
        value: waiting,
        icon: "◷",
        bg: "#fff4df",
        color: "#d59325",
        foot: "Perlu ditinjau",
      },
      {
        label: "Sedang Diproses",
        value: processing,
        icon: "⚒",
        bg: "#eaf4fb",
        color: "#2878b5",
      },
      {
        label: "Laporan Selesai",
        value: completed,
        icon: "✓",
        bg: "#e8f6f1",
        color: "#159477",
        foot: "Pekerjaan tuntas",
      },
    ],
  )}<div class="dashboard-grid"><div class="panel"><div class="panel-head"><div><h2>Laporan berdasarkan Kategori</h2><small>Jumlah laporan per kategori fasilitas</small></div></div><div class="chart-area"><div class="chart-legend">${categories
    .slice(0, 4)
    .map(
      (c, i) =>
        `<span class="legend-item"><i class="legend-dot" style="background:${["#2878b5", "#20a39e", "#f0ad55", "#8e77bd"][i]}"></i>${safe(c.name)}</span>`,
    )
    .join("")}</div><div class="bar-chart">${categories
    .slice(0, 6)
    .map((c, i) => {
      const count = reports.filter((r) => r.category === c.name).length;
      return `<div class="bar-group"><div class="bar" title="${count} laporan" style="height:${Math.max(8, count * 30)}px;background:${["#2878b5", "#20a39e", "#f0ad55", "#8e77bd", "#e18d67", "#6985ad"][i]}"></div><span class="bar-label">${safe(c.name.split(" ")[0])}</span></div>`;
    })
    .join(
      "",
    )}</div></div></div><div class="panel"><div class="panel-head"><div><h2>Status Laporan</h2><small>Distribusi keseluruhan laporan</small></div></div><div class="donut-row"><div class="donut"><div class="donut-center">${total}<small>Total</small></div></div><div class="legend-list">${[
    ["Diproses", processing, "#2878b5"],
    ["Selesai", completed, "#20a39e"],
    ["Menunggu", waiting, "#f0ad55"],
    [
      "Ditolak",
      reports.filter((r) => r.status === "Ditolak").length,
      "#dfe5e9",
    ],
  ]
    .map(
      (x) =>
        `<div class="legend-line"><span><i class="legend-dot" style="background:${x[2]}"></i>${x[0]}</span><b>${x[1]}</b></div>`,
    )
    .join(
      "",
    )}</div></div></div></div><div class="panel wide-panel"><div class="panel-head"><div><h2>Laporan Terbaru</h2><small>Laporan terbaru dari penghuni asrama</small></div><button class="text-link" onclick="go('reports')">Kelola laporan →</button></div>${reportTable([...reports].reverse(), true, 5)}</div>`;
}
function reportsPage() {
  const list = reports;
  return `${heading(role === "admin" ? "Manajemen Laporan" : "Laporan Saya", role === "admin" ? "Kelola dan pantau seluruh laporan kerusakan dari penghuni." : "Semua laporan kerusakan yang pernah Anda kirim.", `<button class="btn btn-primary" onclick="go('create')">＋ Buat Laporan</button>`)}<div class="panel"><div class="panel-head"><div><h2>${list.length} Laporan</h2><small>Data laporan fasilitas asrama</small></div><div class="filter-row"><input id="reportSearch" class="search-input" placeholder="⌕  Cari laporan..." oninput="filterReports()"><select id="statusFilter" class="select-input" onchange="filterReports()"><option value="">Semua status</option><option>Menunggu</option><option>Diproses</option><option>Selesai</option><option>Ditolak</option></select></div></div><div id="reportTable">${reportTable([...list].reverse(), role === "admin")}</div></div>`;
}
async function downloadMaintenance(format) {
  try {
    const response = await fetch(
      `/admin/maintenance/export?format=${encodeURIComponent(format)}&period=${encodeURIComponent(historyPeriod)}`,
      { credentials: "same-origin" },
    );
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || `Unduhan gagal (HTTP ${response.status}).`);
    }

    const file = await response.blob();
    if (!file.size) throw new Error("File ekspor kosong.");
    const downloadUrl = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = `riwayat-maintenance-${historyPeriod}.${format === "xlsx" ? "xlsx" : format}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
  } catch (error) {
    showToast(
      error instanceof TypeError
        ? "Tidak dapat terhubung ke server. Pastikan aplikasi masih berjalan."
        : error.message,
    );
  }
}
function historyPage() {
  const completed = reports.filter((r) => r.status === "Selesai");
  const data =
    role === "admin"
      ? completed.filter((report) => isInHistoryPeriod(report, historyPeriod))
      : completed;
  const controls =
    role === "admin"
      ? `<div class="filter-row"><select class="select-input" aria-label="Filter periode riwayat maintenance" onchange="setHistoryPeriod(this.value)"><option value="all" ${historyPeriod === "all" ? "selected" : ""}>Semua</option><option value="today" ${historyPeriod === "today" ? "selected" : ""}>Hari ini</option><option value="week" ${historyPeriod === "week" ? "selected" : ""}>Minggu ini</option><option value="month" ${historyPeriod === "month" ? "selected" : ""}>Bulan ini</option><option value="year" ${historyPeriod === "year" ? "selected" : ""}>Tahun ini</option></select><button class="btn btn-outline" type="button" onclick="downloadMaintenance('csv')">CSV</button><button class="btn btn-outline" type="button" onclick="downloadMaintenance('xlsx')">Excel</button><button class="btn btn-outline" type="button" onclick="downloadMaintenance('pdf')">PDF</button></div>`
      : "";
  return `${heading(role === "admin" ? "Riwayat Maintenance" : "Riwayat Laporan", "Daftar laporan yang telah selesai ditangani.", `<span class="date-chip">✓ &nbsp; ${data.length} pekerjaan selesai</span>`)}<div class="panel"><div class="panel-head"><div><h2>Maintenance Selesai</h2><small>${role === "admin" ? `${data.length} pekerjaan pada periode terpilih` : "Catatan pekerjaan maintenance yang telah diselesaikan"}</small></div>${controls}</div>${reportTable([...data].reverse(), role === "admin", 99, role === "admin" ? "completed_date" : "date")}</div>`;
}
function isInHistoryPeriod(report, period) {
  if (period === "all") return true;
  const dateValue = report.completed_sort_date || report.sort_date;
  if (!dateValue) return false;
  const completedDate = new Date(`${dateValue.slice(0, 10)}T00:00:00`);
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  if (period === "week") {
    start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  } else if (period === "month") {
    start.setDate(1);
  } else if (period === "year") {
    start.setMonth(0, 1);
  }
  const end = new Date();
  end.setHours(0, 0, 0, 0);
  end.setDate(end.getDate() + 1);
  return completedDate >= start && completedDate < end;
}
function setHistoryPeriod(period) {
  historyPeriod = period;
  render();
}
function createPage() {
  const selected = categories.find(
    (category) => category.name === formData.category,
  );
  const buildings = ["Gedung 1", "Gedung 2"];
  const floors = Array.from(
    { length: 10 },
    (_, index) => `Lantai ${index + 1}`,
  );
  const stepper = ["Pilih kategori", "Detail kerusakan", "Konfirmasi"]
    .map(
      (label, index) =>
        `<div class="step ${wizardStep === index + 1 ? "active" : wizardStep > index + 1 ? "done" : ""}"><span class="step-num">${wizardStep > index + 1 ? "✓" : index + 1}</span>${label}</div>${index < 2 ? `<div class="step-line"></div>` : ""}`,
    )
    .join("");

  let stepContent = "";
  if (wizardStep === 1) {
    stepContent = `<h2 style="font:700 14px Manrope;margin:0 0 5px">Kategori fasilitas apa yang mengalami kerusakan?</h2>
      <p class="subtitle" style="margin-bottom:17px">Pilih kategori yang paling sesuai dengan kendala Anda.</p>
      <div class="category-grid">${categories.map((category, index) => `<button class="category-card" onclick="chooseCategory('${safe(category.name)}')"><span class="category-emoji" style="background:${categoryColors[index % categoryColors.length]}">${safe(category.icon)}</span><strong>${safe(category.name)}</strong><small>${category.damages.length} jenis kerusakan</small></button>`).join("")}</div>`;
  } else if (wizardStep === 2) {
    stepContent = `<h2 style="font:700 14px Manrope;margin:0 0 5px">Detail kerusakan</h2>
      <p class="subtitle" style="margin-bottom:19px">Kategori: <b style="color:#2878b5">${safe(selected?.name)}</b></p>
      <div class="form-grid">
        <div class="form-field full"><label>Jenis kerusakan <span style="color:#e06b5b">*</span></label><div class="damage-options">${(selected?.damages || []).map((damage) => `<button class="damage-option ${formData.damage === damage ? "selected" : ""}" onclick="formData.damage='${safe(damage)}';render()">${formData.damage === damage ? "●" : "○"} &nbsp; ${safe(damage)}</button>`).join("")}</div></div>
        <div class="form-field"><label>Gedung <span style="color:#e06b5b">*</span></label><select class="form-input" id="building"><option value="">Pilih gedung</option>${buildings.map((building) => `<option ${formData.building === building ? "selected" : ""}>${building}</option>`).join("")}</select></div>
        <div class="form-field"><label>Lantai <span style="color:#e06b5b">*</span></label><select class="form-input" id="floor"><option value="">Pilih lantai</option>${floors.map((floor) => `<option ${formData.floor === floor ? "selected" : ""}>${floor}</option>`).join("")}</select></div>
        <div class="form-field"><label>Nomor kamar / area <span style="color:#e06b5b">*</span></label><input id="room" class="form-input" placeholder="Contoh: Gedung 1, kamar 208" value="${safe(formData.room)}"></div>
        <div class="form-field full"><label>Deskripsi/catatan masalah <span style="font-weight:400;color:#98a4b0">(opsional)</span></label><textarea id="description" class="form-input" maxlength="500" rows="4" placeholder="Jelaskan kronologi, kondisi, atau detail tambahan kerusakan">${safe(formData.description)}</textarea></div>
        <div class="form-field"><label>Foto bukti <span style="font-weight:400;color:#98a4b0">(opsional)</span></label><label class="upload-box" for="photoUpload" style="display:block;cursor:pointer">＋ &nbsp; Klik untuk unggah foto<input type="file" id="photoUpload" accept="image/*" onchange="pickPhoto(this)"><span id="uploadName" class="upload-name">${safe(formData.imageName || "JPG, PNG · Maks. 5 MB")}</span></label></div>
      </div>`;
  } else {
    stepContent = `<div style="text-align:center;padding:22px 10px 28px"><div style="font-size:43px;margin-bottom:12px">📋</div><h2 style="font:700 16px Manrope;margin:0 0 7px">Periksa laporan Anda</h2><p class="subtitle">Pastikan informasi di bawah sudah benar sebelum dikirim.</p></div>
      <div class="detail-fields" style="max-width:540px;margin:auto">
        <div><div class="detail-label">Kategori fasilitas</div><div class="detail-value">${safe(formData.category)}</div></div>
        <div><div class="detail-label">Jenis kerusakan</div><div class="detail-value">${safe(formData.damage)}</div></div>
        <div><div class="detail-label">Lokasi</div><div class="detail-value">${safe(formData.building)}, ${safe(formData.floor)}</div></div>
        <div><div class="detail-label">Nomor kamar / area</div><div class="detail-value">${safe(formData.room)}</div></div>
        ${formData.description ? `<div><div class="detail-label">Deskripsi/catatan masalah</div><div class="detail-value">${safe(formData.description)}</div></div>` : ""}
      </div>
      <div class="management-note" style="max-width:540px;margin:10px auto 0">Laporan akan diteruskan kepada petugas maintenance. Anda dapat memantau statusnya di menu <b>Laporan Saya</b>.</div>`;
  }

  return `${heading("Buat Laporan", "Pilih kategori dan jenis kerusakan, lalu lengkapi lokasi fasilitas.")}
    <div class="panel"><div class="detail-content">
      <div class="stepper">${stepper}</div>
      ${stepContent}
      <div class="form-actions">${wizardStep > 1 ? `<button class="btn btn-outline" onclick="wizardStep--;render()">← Kembali</button>` : `<span></span>`}
        ${wizardStep < 3 ? `<button class="btn btn-primary" onclick="nextStep()">Lanjutkan →</button>` : `<button class="btn btn-teal" onclick="submitReport()">✓ Kirim Laporan</button>`}
      </div>
    </div></div>`;
}
function detailPage() {
  const r = reports.find((x) => x.id === selectedId);
  if (!r)
    return `${heading("Laporan tidak ditemukan", "Laporan yang Anda cari tidak tersedia.")}`;
  return `${heading("Detail Laporan", `Informasi lengkap laporan ${safe(r.id)}.`, `<button class="btn btn-outline" onclick="go(role==='admin'?'reports':'mine')">← Kembali</button>`)}<div class="detail-grid"><div class="panel"><div class="detail-content"><div class="detail-top"><div><h2>${safe(r.damage)}</h2><div class="detail-id">${safe(r.id)} · Dikirim ${safe(r.date)}</div></div>${statusBadge(r.status)}</div><div class="detail-fields"><div><div class="detail-label">Kategori fasilitas</div><div class="detail-value">${safe(iconFor(r.category))} &nbsp;${safe(r.category)}</div></div><div><div class="detail-label">Jenis kerusakan</div><div class="detail-value">${safe(r.damage)}</div></div><div><div class="detail-label">Gedung dan lantai</div><div class="detail-value">${safe(r.building)}, ${safe(r.floor)}</div></div><div><div class="detail-label">Nomor kamar / area</div><div class="detail-value">${safe(r.room)}</div></div><div><div class="detail-label">Pelapor</div><div class="detail-value">${safe(r.reporter)}</div></div><div><div class="detail-label">Tanggal laporan</div><div class="detail-value">${safe(r.date)}</div></div></div>${r.description ? `<div class="management-note"><b>Deskripsi/catatan masalah:</b> ${safe(r.description)}</div>` : ""}${r.reason ? `<div class="management-note"><b>Alasan penolakan:</b> ${safe(r.reason)}</div>` : ""}<div class="detail-label" style="margin-bottom:9px">Foto bukti</div>${r.image ? `<img src="${safe(r.image)}" alt="Foto bukti laporan" style="max-width:100%;max-height:250px;border-radius:10px">` : `<div class="photo-placeholder">▧ &nbsp; Tidak ada foto bukti</div>`}${role === "admin" ? `<div style="padding-top:18px;border-top:1px solid #edf0f3;margin-top:18px"><div class="form-field"><label>Ubah status laporan</label><select class="form-input" id="statusChange" style="max-width:240px"><option ${r.status === "Menunggu" ? "selected" : ""}>Menunggu</option><option ${r.status === "Diproses" ? "selected" : ""}>Diproses</option><option ${r.status === "Selesai" ? "selected" : ""}>Selesai</option><option ${r.status === "Ditolak" ? "selected" : ""}>Ditolak</option></select></div><div id="reasonWrap" style="display:${r.status === "Ditolak" ? "block" : "none"};margin-top:12px" class="form-field"><label>Alasan penolakan</label><input id="rejectReason" class="form-input" style="max-width:420px" placeholder="Tuliskan alasan yang jelas" value="${safe(r.reason)}"></div><div class="form-field" style="margin-top:12px"><label>Catatan admin</label><textarea id="adminNote" class="form-input" maxlength="500" rows="3" placeholder="Tambahkan catatan hasil pemeriksaan atau tindak lanjut"></textarea></div><div style="display:flex;gap:8px;margin-top:14px"><button class="btn btn-primary" onclick="updateStatus('${safe(r.id)}')">Simpan perubahan</button><button class="btn btn-danger" onclick="confirmDelete('${safe(r.id)}')">Hapus laporan</button></div></div>` : ""}</div></div><div class="panel"><div class="panel-head"><div><h2>Riwayat Status</h2><small>Perkembangan penanganan</small></div></div><div class="timeline">${(
    r.updates || []
  )
    .slice()
    .reverse()
    .map(
      (u) =>
        `<div class="timeline-item"><strong>${safe(u.title)}</strong><p>${safe(u.note)}</p><p style="color:#adb8c2">${safe(u.date)}</p></div>`,
    )
    .join("")}</div></div></div>`;
}
function categoriesPage() {
  return `${heading("Kategori Fasilitas", "Kelola kategori fasilitas yang dapat dipilih penghuni.", `<button class="btn btn-primary" onclick="openCategoryModal()">＋ Tambah Kategori</button>`)}<div class="management-note">Kategori yang digunakan pada laporan aktif tidak dapat dihapus. Data kategori tersimpan di database MySQL.</div><div class="panel"><div class="panel-head"><div><h2>${categories.length} Kategori Aktif</h2><small>Daftar kategori fasilitas asrama SCWE</small></div></div><div class="table-wrap"><table><thead><tr><th>Kategori</th><th>Jenis Kerusakan</th><th>Status</th><th></th></tr></thead><tbody>${categories.map((c, i) => `<tr><td><span class="category-emoji" style="display:inline-grid;width:30px;height:30px;font-size:15px;vertical-align:middle;margin:0 8px 0 0;background:${categoryColors[i % categoryColors.length]}">${safe(c.icon)}</span><span class="report-title">${safe(c.name)}</span></td><td>${c.damages.length} jenis</td><td><span class="status status-selesai">Aktif</span></td><td><button class="text-link" onclick="openCategoryEdit(${c.id})">Ubah</button> <button class="text-link" onclick="deleteCategory(${c.id},'${safe(c.name)}')">Hapus</button></td></tr>`).join("")}</tbody></table></div></div>`;
}
function damagesPage() {
  return `${heading("Jenis Kerusakan", "Kelola daftar jenis kerusakan berdasarkan kategori.", `<button class="btn btn-primary" onclick="openDamageModal()">＋ Tambah Jenis</button>`)}<div class="panel"><div class="panel-head"><div><h2>Daftar Jenis Kerusakan</h2><small>Pilihan kerusakan yang tersedia untuk penghuni</small></div><select id="damageCategoryFilter" class="select-input" onchange="window.damageCategory=this.value;render()"><option value="">Semua kategori</option>${categories.map((c) => `<option value="${c.id}" ${String(window.damageCategory) === String(c.id) ? "selected" : ""}>${safe(c.name)}</option>`).join("")}</select></div><div class="table-wrap"><table><thead><tr><th>Kategori</th><th>Jenis Kerusakan</th><th>Status</th><th></th></tr></thead><tbody>${categories
    .filter(
      (c) =>
        !window.damageCategory ||
        String(c.id) === String(window.damageCategory),
    )
    .flatMap((c) =>
      c.damage_records.map(
        (d) =>
          `<tr><td>${safe(c.name)}</td><td><span class="report-title">${safe(d.name)}</span></td><td><span class="status status-selesai">Aktif</span></td><td><button class="text-link" onclick="openDamageEdit(${c.id},${d.id})">Ubah</button> <button class="text-link" onclick="deleteDamage(${d.id},'${safe(d.name)}')">Hapus</button></td></tr>`,
      ),
    )
    .join("")}</tbody></table></div></div>`;
}
function usersPage() {
  return `${heading("Manajemen Pengguna", "Akun penghuni dan petugas yang terdaftar di database.", `<span class="date-chip">${users.length} akun terdaftar</span>`)}<div class="panel"><div class="panel-head"><div><h2>Daftar Akun</h2><small>Informasi akun dibaca langsung dari MySQL</small></div><input class="search-input" placeholder="⌕  Cari akun..." oninput="filterUsers(this.value)"></div><div class="table-wrap"><table><thead><tr><th>Nama Akun</th><th>Username</th><th>Role</th><th>Laporan</th><th>Status</th></tr></thead><tbody id="usersTable">${users.map((user) => `<tr data-search="${safe(user.display_name).toLowerCase()} ${safe(user.username).toLowerCase()} ${safe(user.role).toLowerCase()}"><td><span class="avatar" style="display:inline-grid;width:30px;height:30px;font-size:10px;vertical-align:middle;margin-right:8px">${safe(user.username.slice(0, 2).toUpperCase())}</span><span class="report-title">${safe(user.display_name)}</span></td><td>${safe(user.username)}</td><td>${user.role === "admin" ? "Admin / Petugas" : "Penghuni"}</td><td>${user.report_count}</td><td><span class="status ${user.is_active ? "status-selesai" : "status-ditolak"}">${user.is_active ? "Aktif" : "Nonaktif"}</span></td></tr>`).join("")}</tbody></table></div></div>`;
}
function renderPage() {
  if (page === "dashboard")
    return role === "admin" ? dashboardAdmin() : dashboardUser();
  if (page === "create") return createPage();
  if (page === "mine" || page === "reports") return reportsPage();
  if (page === "history") return historyPage();
  if (page === "detail") return detailPage();
  if (page === "categories") return categoriesPage();
  if (page === "damages") return damagesPage();
  if (page === "users") return usersPage();
  return dashboardUser();
}
function render() {
  const nav = navItems(),
    title =
      page === "detail"
        ? "Detail Laporan"
        : (nav.find((i) => i[0] === page) || [null, null, "Dashboard"])[2],
    initials = safe(currentUser.slice(0, 2).toUpperCase());
  const helpCard =
    role === "user"
      ? `<div class="help-card"><strong>Butuh bantuan?</strong><p>Hubungi tim pengelola asrama jika ada kendala.</p><a href="https://wa.me/6288293801485" target="_blank" rel="noopener noreferrer">Hubungi Pengelola</a></div>`
      : "";
  const navigation = nav
    .map(
      ([key, icon, label]) =>
        `<button class="nav-item ${page === key ? "active" : ""}" onclick="go('${key}')"><span class="nav-icon">${icon}</span>${label}${key === "reports" && role === "admin" ? `<span class="nav-count">${reports.filter((r) => r.status === "Menunggu").length}</span>` : ""}</button>`,
    )
    .join("");

  appRoot.innerHTML = `
    <aside class="sidebar" id="sidebar">
      <div class="brand">
        <img class="brand-mark" src="${appRoot.dataset.logoUrl}" alt="Logo SCWE">
        <div class="brand-name">SCWE Maintenance<span>SARANA CITRA WIDYA EDUKASI</span></div>
      </div>
      <div class="nav-label">MENU UTAMA</div>
      <nav class="nav">${navigation}</nav>
      <div class="sidebar-bottom">
        ${helpCard}
        <div class="sidebar-user">
          <div class="avatar">${initials}</div>
          <div>
            <div class="user-name">${safe(currentUser)}</div>
            <div class="user-role">${role === "admin" ? "Petugas Maintenance" : "Penghuni"}</div>
          </div>
        </div>
      </div>
    </aside>
    <main class="main">
      <header class="topbar">
        <button class="mobile-menu" onclick="document.getElementById('sidebar').classList.toggle('open')">☰</button>
        <div class="breadcrumb">SCWE <span style="padding:0 7px;color:#c0c9d1">/</span><strong>${title}</strong></div>
        <div class="top-actions">
          <button class="icon-button" onclick="showToast('Tidak ada notifikasi baru')">♧<span class="notification-dot"></span></button>
          <div class="top-profile">
            <div class="avatar">${initials}</div>
            <span style="font-size:11px;font-weight:700">${safe(currentUser)}</span>
          </div>
          <form method="post" action="/logout">
            <button class="icon-button" title="Keluar">⇥</button>
          </form>
        </div>
      </header>
      <section class="content" id="content">${renderPage()}</section>
    </main>`;
}
function chooseCategory(name) {
  formData.category = name;
  formData.damage = "";
  wizardStep = 2;
  render();
}
function nextStep() {
  if (wizardStep === 1 && !formData.category)
    return showToast("Pilih kategori fasilitas terlebih dahulu");
  if (wizardStep === 2) {
    formData.building = document.getElementById("building").value;
    formData.floor = document.getElementById("floor").value;
    formData.room = document.getElementById("room").value.trim();
    formData.description = document.getElementById("description").value.trim();
    if (
      !formData.damage ||
      !formData.building ||
      !formData.floor ||
      !formData.room
    )
      return showToast("Lengkapi jenis kerusakan dan lokasi laporan");
  }
  wizardStep++;
  render();
}
function pickPhoto(input) {
  const file = input.files?.[0];
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) {
    showToast("Ukuran foto maksimal 5 MB");
    input.value = "";
    return;
  }
  if (!file.type.startsWith("image/")) {
    showToast("Pilih file gambar yang valid");
    input.value = "";
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    formData.image = reader.result;
    formData.imageName = file.name;
    const label = document.getElementById("uploadName");
    if (label) label.textContent = file.name;
  };
  reader.readAsDataURL(file);
}
async function submitReport() {
  try {
    await api("/api/reports", {
      method: "POST",
      body: JSON.stringify(formData),
    });
    await refreshData();
    page = role === "admin" ? "reports" : "mine";
    wizardStep = 1;
    render();
    showToast("Laporan berhasil dikirim!");
  } catch (error) {
    handleError(error);
  }
}
async function saveReportEdit(id) {
  const values = {
    category: document.getElementById("editReportCategory").value,
    damage: document.getElementById("editReportDamage").value,
    building: document.getElementById("editReportBuilding").value,
    floor: document.getElementById("editReportFloor").value,
    room: document.getElementById("editReportRoom").value,
    description: document.getElementById("editReportDescription").value,
  };
  try {
    await api(`/api/reports/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(values),
    });
    await refreshData();
    closeModal();
    render();
    showToast("Informasi laporan berhasil diperbarui");
  } catch (error) {
    handleError(error);
  }
}
function filterReports() {
  const term = document.getElementById("reportSearch").value.toLowerCase(),
    status = document.getElementById("statusFilter").value;
  const list = reports.filter(
    (r) =>
      (!status || r.status === status) &&
      `${r.id} ${r.damage} ${r.category} ${r.reporter} ${r.building}`
        .toLowerCase()
        .includes(term),
  );
  document.getElementById("reportTable").innerHTML = reportTable(
    [...list].reverse(),
    role === "admin",
  );
}
async function updateStatus(id) {
  const status = document.getElementById("statusChange").value,
    reason = document.getElementById("rejectReason")?.value.trim() || "",
    note = document.getElementById("adminNote")?.value.trim() || "";
  try {
    await api(`/api/reports/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ status, reason, note }),
    });
    await refreshData();
    render();
    showToast("Status laporan berhasil diperbarui");
  } catch (error) {
    handleError(error);
  }
}
function confirmDelete(id) {
  const r = reports.find((x) => x.id === id);
  document.getElementById("overlay").innerHTML =
    `<div class="modal-backdrop" onclick="if(event.target===this)closeModal()"><div class="modal"><div style="font-size:24px;margin-bottom:10px">⚠️</div><h2>Hapus laporan ini?</h2><p>Laporan <b>${safe(r?.id)}</b> — ${safe(r?.damage)} akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.</p><div class="modal-actions"><button class="btn btn-outline" onclick="closeModal()">Batal</button><button class="btn btn-danger" onclick="deleteReport('${safe(id)}')">Ya, Hapus</button></div></div></div>`;
}
function closeModal() {
  document.getElementById("overlay").innerHTML = "";
}
async function deleteReport(id) {
  try {
    await api(`/api/reports/${encodeURIComponent(id)}`, { method: "DELETE" });
    await refreshData();
    closeModal();
    page = "reports";
    render();
    showToast("Laporan berhasil dihapus");
  } catch (error) {
    handleError(error);
  }
}
function openCategoryModal() {
  openFormModal(
    "Tambah kategori fasilitas",
    `<div class="form-field"><label>Nama kategori</label><input id="newCategoryName" class="form-input" placeholder="Contoh: Area Parkir"></div><div class="form-field" style="margin-top:12px"><label>Ikon</label><input id="newCategoryIcon" class="form-input" value="🔧" maxlength="4"></div>`,
    "Simpan",
    createCategory,
  );
}
function openReportEdit(id) {
  const report = reports.find((item) => item.id === id),
    buildings = ["Gedung 1", "Gedung 2"],
    floors = Array.from({ length: 10 }, (_, index) => `Lantai ${index + 1}`);
  openFormModal(
    "Edit informasi laporan",
    `<div class="form-grid"><div class="form-field full"><label>Kategori</label><select id="editReportCategory" class="form-input">${categories.map((c) => `<option ${c.name === report.category ? "selected" : ""}>${safe(c.name)}</option>`).join("")}</select></div><div class="form-field full"><label>Jenis kerusakan</label><input id="editReportDamage" class="form-input" value="${safe(report.damage)}"></div><div class="form-field"><label>Gedung</label><select id="editReportBuilding" class="form-input">${buildings.map((building) => `<option ${report.building === building ? "selected" : ""}>${building}</option>`).join("")}</select></div><div class="form-field"><label>Lantai</label><select id="editReportFloor" class="form-input">${floors.map((floor) => `<option ${report.floor === floor ? "selected" : ""}>${floor}</option>`).join("")}</select></div><div class="form-field full"><label>Kamar / area</label><input id="editReportRoom" class="form-input" value="${safe(report.room)}"></div><div class="form-field full"><label>Deskripsi/catatan masalah</label><textarea id="editReportDescription" class="form-input" maxlength="500" rows="4">${safe(report.description)}</textarea></div></div>`,
    "Simpan",
    () => saveReportEdit(id),
  );
}
function openCategoryEdit(categoryId) {
  const category = categories.find((item) => item.id === categoryId);
  openFormModal(
    "Ubah kategori fasilitas",
    `<div class="form-field"><label>Nama kategori</label><input id="newCategoryName" class="form-input" value="${safe(category.name)}"></div><div class="form-field" style="margin-top:12px"><label>Ikon</label><input id="newCategoryIcon" class="form-input" value="${safe(category.icon)}" maxlength="4"></div>`,
    "Simpan",
    () => saveCategoryEdit(categoryId),
  );
}
function openDamageModal() {
  openFormModal(
    "Tambah jenis kerusakan",
    `<div class="form-field"><label>Kategori fasilitas</label><select id="newDamageCategory" class="form-input">${categories.map((c) => `<option value="${c.id}">${safe(c.name)}</option>`).join("")}</select></div><div class="form-field" style="margin-top:12px"><label>Jenis kerusakan</label><input id="newDamageName" class="form-input" placeholder="Contoh: Pegangan pintu longgar"></div>`,
    "Simpan",
    createDamage,
  );
}
function openDamageEdit(categoryId, damageId) {
  const category = categories.find((item) => item.id === categoryId),
    damage = category.damage_records.find((item) => item.id === damageId);
  openFormModal(
    "Ubah jenis kerusakan",
    `<div class="form-field"><label>Kategori fasilitas</label><select id="editDamageCategory" class="form-input">${categories.map((c) => `<option value="${c.id}" ${c.id === categoryId ? "selected" : ""}>${safe(c.name)}</option>`).join("")}</select></div><div class="form-field" style="margin-top:12px"><label>Jenis kerusakan</label><input id="newDamageName" class="form-input" value="${safe(damage.name)}"></div>`,
    "Simpan",
    () => saveDamageEdit(damageId),
  );
}
function openFormModal(title, content, submitLabel, onSubmit) {
  window.modalSubmit = onSubmit;
  document.getElementById("overlay").innerHTML =
    `<div class="modal-backdrop" onclick="if(event.target===this)closeModal()"><div class="modal"><h2>${title}</h2><div style="margin-top:17px">${content}</div><div class="modal-actions"><button class="btn btn-outline" onclick="closeModal()">Batal</button><button class="btn btn-primary" onclick="window.modalSubmit()">${submitLabel}</button></div></div></div>`;
}
async function createCategory() {
  try {
    await api("/api/categories", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("newCategoryName").value,
        icon: document.getElementById("newCategoryIcon").value,
      }),
    });
    await refreshData();
    closeModal();
    render();
    showToast("Kategori berhasil ditambahkan");
  } catch (error) {
    handleError(error);
  }
}
async function saveCategoryEdit(categoryId) {
  try {
    await api(`/api/categories/${categoryId}`, {
      method: "PATCH",
      body: JSON.stringify({
        name: document.getElementById("newCategoryName").value,
        icon: document.getElementById("newCategoryIcon").value,
      }),
    });
    await refreshData();
    closeModal();
    render();
    showToast("Kategori berhasil diperbarui");
  } catch (error) {
    handleError(error);
  }
}
async function deleteCategory(categoryId, name) {
  if (!confirm(`Hapus kategori "${name}"?`)) return;
  try {
    await api(`/api/categories/${categoryId}`, { method: "DELETE" });
    await refreshData();
    render();
    showToast("Kategori berhasil dihapus");
  } catch (error) {
    handleError(error);
  }
}
async function createDamage() {
  try {
    await api("/api/damages", {
      method: "POST",
      body: JSON.stringify({
        category_id: Number(document.getElementById("newDamageCategory").value),
        name: document.getElementById("newDamageName").value,
      }),
    });
    await refreshData();
    closeModal();
    render();
    showToast("Jenis kerusakan berhasil ditambahkan");
  } catch (error) {
    handleError(error);
  }
}
async function saveDamageEdit(damageId) {
  try {
    await api(`/api/damages/${damageId}`, {
      method: "PATCH",
      body: JSON.stringify({
        category_id: Number(
          document.getElementById("editDamageCategory").value,
        ),
        name: document.getElementById("newDamageName").value,
      }),
    });
    await refreshData();
    closeModal();
    render();
    showToast("Jenis kerusakan berhasil diperbarui");
  } catch (error) {
    handleError(error);
  }
}
async function deleteDamage(damageId, name) {
  if (!confirm(`Hapus jenis kerusakan "${name}"?`)) return;
  try {
    await api(`/api/damages/${damageId}`, { method: "DELETE" });
    await refreshData();
    render();
    showToast("Jenis kerusakan berhasil dihapus");
  } catch (error) {
    handleError(error);
  }
}
function filterUsers(value) {
  const term = value.toLowerCase();
  document
    .querySelectorAll("#usersTable tr")
    .forEach((row) => (row.hidden = !row.dataset.search.includes(term)));
}
document.addEventListener("change", (event) => {
  if (event.target.id === "statusChange") {
    const wrapper = document.getElementById("reasonWrap");
    if (wrapper)
      wrapper.style.display =
        event.target.value === "Ditolak" ? "block" : "none";
  }
  if (event.target.id === "damageCategoryFilter") {
    window.damageCategory = event.target.value;
    render();
  }
});
refreshData().then(render).catch(handleError);
