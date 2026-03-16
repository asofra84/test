"use strict";

// ─── State ────────────────────────────────────────────────────────────────────
const selectedIds = new Set();

// ─── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  const { duplicates, blurry, total_photos, duplicate_groups, blurry_count } = RESULT;

  // Stats bar
  document.getElementById("stat-total").textContent =
    `📷 Totale foto: ${total_photos}`;
  document.getElementById("stat-dups").textContent =
    `🔁 Gruppi duplicati: ${duplicate_groups}`;
  document.getElementById("stat-blurry").textContent =
    `💧 Foto sfocate: ${blurry_count}`;

  // Tab badges
  document.getElementById("tab-dup-count").textContent = duplicate_groups;
  document.getElementById("tab-blur-count").textContent = blurry_count;

  renderDuplicates(duplicates);
  renderBlurry(blurry);
});

// ─── Tab switching ────────────────────────────────────────────────────────────
function switchTab(tabName, btn) {
  document.querySelectorAll(".nav-link").forEach((el) => el.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("tab-duplicates").style.display =
    tabName === "duplicates" ? "" : "none";
  document.getElementById("tab-blurry").style.display =
    tabName === "blurry" ? "" : "none";
}

// ─── Render Duplicates ────────────────────────────────────────────────────────
function renderDuplicates(groups) {
  const container = document.getElementById("duplicates-container");
  if (!groups || groups.length === 0) {
    container.innerHTML = emptyState("🎉", "Nessun duplicato trovato!");
    return;
  }

  groups.forEach((group, gi) => {
    const groupEl = document.createElement("div");
    groupEl.className = "dup-group";

    const header = document.createElement("div");
    header.className = "dup-group-header";
    header.innerHTML = `
      <strong>Gruppo ${gi + 1}</strong>
      <span class="text-muted">${group.length} foto simili</span>
      <button class="btn btn-outline-secondary btn-sm btn-select-dupes"
              onclick="selectAllButBest(${gi})">
        Seleziona tutte tranne la migliore
      </button>
    `;
    groupEl.appendChild(header);

    const row = document.createElement("div");
    row.className = "row g-2";

    group.forEach((photo, pi) => {
      const col = document.createElement("div");
      col.className = "col-6 col-sm-4 col-md-3 col-lg-2";
      col.innerHTML = photoCardHTML(photo, gi, pi, pi === 0);
      row.appendChild(col);
    });

    groupEl.appendChild(row);
    container.appendChild(groupEl);
  });
}

// ─── Render Blurry ────────────────────────────────────────────────────────────
function renderBlurry(photos) {
  const container = document.getElementById("blurry-container");
  if (!photos || photos.length === 0) {
    container.innerHTML = emptyState("✨", "Nessuna foto sfocata trovata!");
    return;
  }

  // Select all button
  const topBar = document.createElement("div");
  topBar.className = "mb-3";
  topBar.innerHTML = `
    <button class="btn btn-outline-secondary btn-sm" onclick="selectAllBlurry()">
      Seleziona tutte le sfocate
    </button>
  `;
  container.appendChild(topBar);

  const row = document.createElement("div");
  row.className = "row g-2";

  photos.forEach((photo) => {
    const col = document.createElement("div");
    col.className = "col-6 col-sm-4 col-md-3 col-lg-2";
    col.innerHTML = blurryCardHTML(photo);
    row.appendChild(col);
  });

  container.appendChild(row);
}

// ─── Card HTML ────────────────────────────────────────────────────────────────
function photoCardHTML(photo, groupIdx, photoIdx, isBest) {
  const thumbSrc = photo.thumb || "";
  const date = photo.creationTime
    ? new Date(photo.creationTime).toLocaleDateString("it-IT")
    : "";
  const res = photo.width && photo.height ? `${photo.width}×${photo.height}` : "";
  const cardId = `card-dup-${groupIdx}-${photoIdx}`;

  return `
    <div class="photo-card" id="${cardId}" onclick="toggleCard('${photo.id}', '${cardId}')">
      <div class="card-check" onclick="event.stopPropagation()">
        <input type="checkbox" id="chk-${photo.id}"
               onchange="onCheckChange('${photo.id}', '${cardId}', this.checked)">
      </div>
      ${isBest ? '<span class="badge bg-success best-badge">⭐ Migliore</span>' : ""}
      <img src="${thumbSrc}" alt="${photo.filename}"
           onclick="event.stopPropagation(); openLightbox('${photo.thumb}', '${photo.filename}', '${photo.productUrl}')">
      <div class="card-info">
        <div class="text-truncate fw-medium" title="${photo.filename}">${photo.filename}</div>
        <div>${date}${res ? " · " + res : ""}</div>
      </div>
    </div>
  `;
}

function blurryCardHTML(photo) {
  const score = photo.blur_score;
  const scoreClass = score < 30 ? "score-low" : score < 70 ? "score-mid" : "score-ok";
  const date = photo.creationTime
    ? new Date(photo.creationTime).toLocaleDateString("it-IT")
    : "";
  const cardId = `card-blur-${photo.id}`;

  return `
    <div class="photo-card" id="${cardId}" onclick="toggleCard('${photo.id}', '${cardId}')">
      <div class="card-check" onclick="event.stopPropagation()">
        <input type="checkbox" id="chk-${photo.id}"
               onchange="onCheckChange('${photo.id}', '${cardId}', this.checked)">
      </div>
      <span class="badge bg-dark badge-blur ${scoreClass}">
        Nitidezza: ${score.toFixed(0)}
      </span>
      <img src="${photo.thumb}" alt="${photo.filename}"
           onclick="event.stopPropagation(); openLightbox('${photo.thumb}', '${photo.filename}', '${photo.productUrl}')">
      <div class="card-info">
        <div class="text-truncate fw-medium" title="${photo.filename}">${photo.filename}</div>
        <div>${date}</div>
      </div>
    </div>
  `;
}

// ─── Selection logic ──────────────────────────────────────────────────────────
function toggleCard(photoId, cardId) {
  const chk = document.getElementById(`chk-${photoId}`);
  chk.checked = !chk.checked;
  onCheckChange(photoId, cardId, chk.checked);
}

function onCheckChange(photoId, cardId, checked) {
  const card = document.getElementById(cardId);
  if (checked) {
    selectedIds.add(photoId);
    card.classList.add("selected");
  } else {
    selectedIds.delete(photoId);
    card.classList.remove("selected");
  }
  updateDeleteButton();
}

function selectAllButBest(groupIdx) {
  // Find all cards in this group, skip index 0 (best)
  const groups = RESULT.duplicates;
  const group = groups[groupIdx];
  group.forEach((photo, pi) => {
    if (pi === 0) return;
    const cardId = `card-dup-${groupIdx}-${pi}`;
    const chk = document.getElementById(`chk-${photo.id}`);
    if (chk && !chk.checked) {
      chk.checked = true;
      onCheckChange(photo.id, cardId, true);
    }
  });
}

function selectAllBlurry() {
  RESULT.blurry.forEach((photo) => {
    const cardId = `card-blur-${photo.id}`;
    const chk = document.getElementById(`chk-${photo.id}`);
    if (chk && !chk.checked) {
      chk.checked = true;
      onCheckChange(photo.id, cardId, true);
    }
  });
}

function updateDeleteButton() {
  const btn = document.getElementById("btn-delete");
  const count = selectedIds.size;
  document.getElementById("selected-count").textContent = `${count} selezionate`;
  btn.disabled = count === 0;
}

// ─── Delete flow ──────────────────────────────────────────────────────────────
function confirmDelete() {
  const count = selectedIds.size;
  const modal = new bootstrap.Modal(document.getElementById("confirmModal"));

  document.getElementById("confirm-body").innerHTML = `
    <p>Stai per eliminare <strong>${count} foto</strong>.</p>
    <div class="alert alert-warning small">
      <strong>Attenzione:</strong> L'API Google Photos permette di eliminare
      solo le foto create dall'app. Per le foto personali, verranno mostrati
      i link per eliminarle manualmente da Google Photos.
    </div>
    <p class="mb-0">Vuoi continuare?</p>
  `;

  document.getElementById("btn-confirm-delete").onclick = () => {
    modal.hide();
    doDelete();
  };

  modal.show();
}

async function doDelete() {
  const ids = Array.from(selectedIds);
  const btn = document.getElementById("btn-delete");
  btn.disabled = true;
  btn.textContent = "Eliminazione in corso...";

  try {
    const resp = await fetch("/api/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids }),
    });
    const data = await resp.json();

    if (data.errors && data.errors.length > 0) {
      // API can't delete user photos — show links instead
      showManualDeleteLinks(ids);
    } else {
      showToast(`✅ ${data.deleted} foto eliminate con successo!`, "success");
      removeDeletedCards(ids);
      selectedIds.clear();
      updateDeleteButton();
    }
  } catch (e) {
    showToast("❌ Errore durante l'eliminazione: " + e.message, "danger");
    btn.disabled = false;
    btn.textContent = "🗑️ Elimina selezionate";
  }
}

function removeDeletedCards(ids) {
  ids.forEach((id) => {
    // Remove from DOM — find by checkbox
    const chk = document.getElementById(`chk-${id}`);
    if (chk) {
      const card = chk.closest(".photo-card");
      if (card) card.closest(".col-6, .col-sm-4, .col-md-3, .col-lg-2")?.remove();
    }
  });
}

function showManualDeleteLinks(ids) {
  // Collect all photos with these ids
  const allPhotos = [
    ...RESULT.duplicates.flat(),
    ...RESULT.blurry,
  ];
  const photoMap = {};
  allPhotos.forEach((p) => (photoMap[p.id] = p));

  const links = ids
    .filter((id) => photoMap[id])
    .map((id) => {
      const p = photoMap[id];
      return `<li><a href="${p.productUrl}" target="_blank">${p.filename}</a></li>`;
    })
    .join("");

  const modal = new bootstrap.Modal(document.getElementById("confirmModal"));
  document.querySelector("#confirmModal .modal-title").textContent =
    "Elimina manualmente da Google Photos";
  document.getElementById("confirm-body").innerHTML = `
    <p>L'API Google Photos non permette di eliminare foto personali in modo automatico.
    Apri ciascuna foto e eliminala manualmente:</p>
    <ul class="small" style="max-height:300px;overflow-y:auto">${links}</ul>
  `;
  document.getElementById("btn-confirm-delete").style.display = "none";
  modal.show();
  modal._element.addEventListener("hidden.bs.modal", () => {
    document.getElementById("btn-confirm-delete").style.display = "";
    document.querySelector("#confirmModal .modal-title").textContent =
      "Conferma eliminazione";
  });
}

// ─── Lightbox ─────────────────────────────────────────────────────────────────
function openLightbox(src, filename, productUrl) {
  document.getElementById("lightbox-img").src = src;
  document.getElementById("lightbox-title").textContent = filename;
  document.getElementById("lightbox-link").href = productUrl || "#";
  new bootstrap.Modal(document.getElementById("lightboxModal")).show();
}

// ─── Toast ────────────────────────────────────────────────────────────────────
function showToast(message, type = "success") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `alert alert-${type} shadow`;
  toast.style.minWidth = "260px";
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function emptyState(icon, message) {
  return `<div class="empty-state"><div class="empty-icon">${icon}</div><p>${message}</p></div>`;
}
