import { $, $$, escapeHtml } from "../dom.js";
import { state } from "../shared/state.js";
import { renderQueue } from "../shared/sync.js";
import { updateMuestreoSummary } from "./resumen.js";

export function specimenCompleteness(rows) {
  const specimens = Array.isArray(rows) ? rows : [];
  const assigned = specimens.filter((item) => item.inventario_item_codigo).length;
  return {
    total: specimens.length,
    assigned,
    complete: specimens.length > 0 && assigned === specimens.length,
    defaultCount: specimens.length === 4,
  };
}

export function currentSpecimenDrafts() {
  return $$(".specimen-row").map((row) => ({
    tipo_molde_codigo: row.querySelector('[name="tipo_molde_codigo"]')?.value || "",
    inventario_item_codigo: row.querySelector('[name="inventario_item_codigo"]')?.value || "",
    edad_programada_dias: Number(row.querySelector('[name="edad_programada_dias"]')?.value || 0),
  }));
}

export function inventoryOptions(mold, selected = "") {
  const inventory = Array.isArray(state.catalogCache.inventario_disponible) ? state.catalogCache.inventario_disponible : [];
  const available = inventory.filter((item) => item.tipo_molde_codigo === mold);
  const options = ['<option value="">Seleccione</option>']
    .concat(available.map((item) => `<option value="${escapeHtml(item.codigo)}">${escapeHtml(item.codigo)}</option>`))
    .join("");
  if (selected && !available.some((item) => item.codigo === selected)) {
    return `${options}<option value="${escapeHtml(selected)}" selected>${escapeHtml(selected)}</option>`;
  }
  return options;
}

export function refreshInventorySelect(row) {
  const mold = row.querySelector('[name="tipo_molde_codigo"]').value;
  const select = row.querySelector('[name="inventario_item_codigo"]');
  const selected = select.value;
  select.innerHTML = inventoryOptions(mold, selected);
  select.value = selected;
}

function syncAgeChip(row) {
  const input = row.querySelector('[name="edad_programada_dias"]');
  const value = input.value;
  row.querySelectorAll(".age-chip").forEach((chip) => chip.classList.toggle("is-active", chip.dataset.age === value));
  row.classList.toggle("is-assigned", Boolean(row.querySelector('[name="inventario_item_codigo"]')?.value));
}

export function refreshAllSpecimenSelects() {
  $$(".specimen-row").forEach((row) => {
    refreshInventorySelect(row);
    syncAgeChip(row);
  });
  updateMuestreoSummary();
}

export function addSpecimen(days = 28, mold = "E-15x30", inventoryCode = "") {
  const row = document.createElement("div");
  row.className = "specimen-row";
  row.innerHTML = `
    <label class="mold-field">Molde
      <select name="tipo_molde_codigo">
        <option value="E-15x30">E-15x30</option>
        <option value="e-10x20">e-10x20</option>
        <option value="V-50">V-50</option>
      </select>
    </label>
    <div class="age-field">
      <span class="age-label">Edad dias</span>
      <div class="age-chips">
        <button type="button" class="age-chip" data-age="7">7</button>
        <button type="button" class="age-chip" data-age="14">14</button>
        <button type="button" class="age-chip" data-age="28">28</button>
      </div>
      <input name="edad_programada_dias" type="number" min="1" value="${Number(days) || 28}" />
    </div>
    <label>Cilindro fisico
      <select name="inventario_item_codigo">${inventoryOptions(mold, inventoryCode)}</select>
    </label>
    <button type="button" class="remove" title="Eliminar">x</button>
  `;
  row.querySelector('[name="tipo_molde_codigo"]').value = mold;
  row.querySelector('[name="inventario_item_codigo"]').value = inventoryCode;
  row.querySelector('[name="tipo_molde_codigo"]').addEventListener("change", () => refreshInventorySelect(row));
  row.querySelector('[name="edad_programada_dias"]').addEventListener("input", () => {
    syncAgeChip(row);
    updateMuestreoSummary();
  });
  row.querySelector('[name="inventario_item_codigo"]').addEventListener("change", refreshAllSpecimenSelects);
  row.querySelectorAll(".age-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      row.querySelector('[name="edad_programada_dias"]').value = chip.dataset.age;
      syncAgeChip(row);
      updateMuestreoSummary();
    });
  });
  row.querySelector(".remove").addEventListener("click", () => {
    if ($("#specimens").children.length > 1) row.remove();
    refreshAllSpecimenSelects();
    renderQueue();
  });
  syncAgeChip(row);
  $("#specimens").appendChild(row);
  updateMuestreoSummary();
}

export function readSpecimens() {
  const specimens = $$(".specimen-row").map((row, index) => ({
    numero_consecutivo: index + 1,
    tipo_molde_codigo: row.querySelector('[name="tipo_molde_codigo"]').value,
    inventario_item_codigo: row.querySelector('[name="inventario_item_codigo"]').value,
    edad_programada_dias: Number(row.querySelector('[name="edad_programada_dias"]').value),
  }));
  const codes = specimens.map((item) => item.inventario_item_codigo).filter(Boolean);
  if (codes.length !== specimens.length) throw new Error("Cada especimen requiere un cilindro fisico.");
  if (new Set(codes).size !== codes.length) throw new Error("No se puede repetir el mismo cilindro fisico en la muestra.");
  return specimens;
}