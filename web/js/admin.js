import { state } from "./shared/state.js";
import { fetchJson } from "./api.js";
import { $, escapeHtml } from "./dom.js";
import { notify, notifyError } from "./toast.js";

const ROL_LABELS = {
  administrador: "Administrador",
  jefatura_laboratorio: "Jefatura de laboratorio",
  laboratorista_campo: "Laboratorista de campo",
  tecnico_laboratorio: "Tecnico de laboratorio",
  residente_obra: "Residente de obra",
  cliente_consulta: "Cliente consulta",
};

function rolLabel(rol) {
  return ROL_LABELS[rol] || rol;
}

async function loadUsers() {
  const rows = await fetchJson("/api/personal?include_inactive=true");
  state.adminUsers = rows;
  renderUsers();
}

function renderUsers() {
  const container = $("#adminUsersTable");
  if (!container) return;
  const rows = state.adminUsers || [];
  $("#adminUsersCount").textContent = `${rows.length} usuario(s)`;
  const resetSelect = $("#adminResetUser");
  if (resetSelect) {
    resetSelect.innerHTML = rows
      .filter((u) => u.is_active)
      .map((u) => `<option value="${escapeHtml(u.id)}">${escapeHtml(u.nombre)} · ${escapeHtml(u.email || "sin correo")}</option>`)
      .join("");
  }
  container.innerHTML = rows.length
    ? `<table>
        <thead>
          <tr>
            <th>Nombre</th>
            <th>Correo</th>
            <th>Rol</th>
            <th>Acceso</th>
            <th>Ultimo acceso</th>
            <th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (u) => `
                <tr class="${u.is_active ? "" : "row-muted"}">
                  <td>${escapeHtml(u.nombre)}</td>
                  <td>${escapeHtml(u.email || "—")}</td>
                  <td>${escapeHtml(rolLabel(u.rol))}</td>
                  <td>${u.has_login ? (u.must_change_password ? "pendiente cambio" : "activo") : "sin acceso"}</td>
                  <td>${u.last_login_at ? new Date(u.last_login_at).toLocaleString("es-MX") : "—"}</td>
                  <td class="row-actions">
                    <button type="button" data-toggle-user="${escapeHtml(u.id)}">${u.is_active ? "Dar de baja" : "Activar"}</button>
                  </td>
                </tr>`
            )
            .join("")}
        </tbody>
      </table>`
    : '<div class="empty-state">Sin usuarios registrados.</div>';
}

async function createUser(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const submitBtn = form.querySelector('button[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  try {
    await fetchJson("/api/personal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        nombre: data.nombre,
        email: data.email,
        rol: data.rol,
        telefono: data.telefono,
        password: data.password || undefined,
      }),
    });
    notify("Usuario creado", "success", "Listo");
    form.reset();
    await loadUsers();
  } catch (error) {
    notifyError(error);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

async function resetPassword(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const submitBtn = form.querySelector('button[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  try {
    await fetchJson(`/api/personal/${data.user}/password`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: data.password }),
    });
    notify("Contraseña restablecida", "success", "Listo");
    form.reset();
    await loadUsers();
  } catch (error) {
    notifyError(error);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

async function toggleUser(userId) {
  const user = (state.adminUsers || []).find((u) => u.id === userId);
  if (!user) return;
  if (user.is_active && !confirm(`Dar de baja a ${user.nombre}?`)) return;
  try {
    if (user.is_active) {
      await fetchJson(`/api/personal/${userId}`, { method: "DELETE" });
    } else {
      await fetchJson(`/api/personal/${userId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_active: true }),
      });
    }
    notify(user.is_active ? "Usuario dado de baja" : "Usuario activado", "success");
    await loadUsers();
  } catch (error) {
    notifyError(error);
  }
}

async function loadSettings() {
  const settings = await fetchJson("/api/settings");
  state.labSettings = settings;
  const form = $("#labSettingsForm");
  if (!form) return;
  Object.keys(settings).forEach((key) => {
    const input = form.elements[key];
    if (input) input.value = settings[key] || "";
  });
}

async function saveSettings(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const submitBtn = form.querySelector('button[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  try {
    await fetchJson("/api/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    notify("Identidad del laboratorio guardada", "success", "Listo");
    await loadSettings();
  } catch (error) {
    notifyError(error);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

async function loadAudit() {
  const rows = await fetchJson("/api/auditoria?limit=100");
  state.auditRows = rows;
  const container = $("#adminAuditTable");
  if (!container) return;
  $("#adminAuditCount").textContent = `${rows.length} evento(s)`;
  container.innerHTML = rows.length
    ? `<table>
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Entidad</th>
            <th>Accion</th>
            <th>Actor</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (a) => `
                <tr>
                  <td>${new Date(a.created_at).toLocaleString("es-MX")}</td>
                  <td>${escapeHtml(a.entidad)}</td>
                  <td>${escapeHtml(a.accion)}</td>
                  <td>${escapeHtml(a.actor_email || a.actor_id || "—")}</td>
                </tr>`
            )
            .join("")}
        </tbody>
      </table>`
    : '<div class="empty-state">Sin eventos de auditoria.</div>';
}

export function bindAdminUi() {
  $("#adminUserForm")?.addEventListener("submit", createUser);
  $("#adminResetPasswordForm")?.addEventListener("submit", resetPassword);
  $("#labSettingsForm")?.addEventListener("submit", saveSettings);
  $("#adminUsersTable")?.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-toggle-user]");
    if (button) toggleUser(button.dataset.toggleUser).catch(notifyError);
  });
}

export async function loadAdmin() {
  try {
    await Promise.all([loadUsers(), loadSettings(), loadAudit()]);
  } catch (error) {
    notifyError(error);
  }
}