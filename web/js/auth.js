import { $ } from "./dom.js";
import { notify, notifyError } from "./toast.js";

const sessionKey = "lims.session";

export function getSession() {
  try {
    return JSON.parse(localStorage.getItem(sessionKey) || "null");
  } catch {
    return null;
  }
}

export function getUser() {
  return getSession()?.user || null;
}

export function getToken() {
  return getSession()?.access_token || null;
}

export function setSession(payload) {
  localStorage.setItem(sessionKey, JSON.stringify(payload));
  document.body.classList.add("authenticated");
  updateUserBadge();
}

export function clearSession() {
  localStorage.removeItem(sessionKey);
  document.body.classList.remove("authenticated");
  updateUserBadge();
}

export function updateUserBadge() {
  const badge = $("#userBadge");
  if (!badge) return;
  const user = getUser();
  badge.textContent = user ? `${user.nombre} · ${user.rol}` : "";
  badge.title = user?.email || "";
}

export function showLogin() {
  const overlay = $("#loginOverlay");
  if (overlay) overlay.classList.add("open");
  document.body.classList.remove("authenticated");
  const email = $("#loginEmail");
  if (email) email.focus();
}

export function hideLogin() {
  const overlay = $("#loginOverlay");
  if (overlay) overlay.classList.remove("open");
}

export async function login(email, password) {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail || "Credenciales inválidas");
  }
  setSession({ access_token: data.access_token, token_type: data.token_type, user: data.user });
  hideLogin();
  return data.user;
}

export async function logout() {
  const token = getToken();
  if (token) {
    try {
      await fetch("/api/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${token}` } });
    } catch {
      // sin conexión: la sesión local se invalida igualmente
    }
  }
  clearSession();
  showLogin();
}

export async function changePassword(currentPassword, newPassword) {
  const response = await fetch("/api/auth/change-password", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` },
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail || "No se pudo cambiar la contraseña");
  }
  const session = getSession();
  if (session) {
    session.user.must_change_password = false;
    localStorage.setItem(sessionKey, JSON.stringify(session));
    updateUserBadge();
  }
  return data;
}

export async function requireAuth() {
  const session = getSession();
  if (!session?.access_token || !session?.user) {
    showLogin();
    return false;
  }
  setSession(session);
  try {
    const response = await fetch("/api/auth/me", { headers: { Authorization: `Bearer ${session.access_token}` } });
    if (!response.ok) {
      clearSession();
      showLogin();
      return false;
    }
    const user = await response.json();
    setSession({ ...session, user });
    return true;
  } catch {
    notify("Sin conexion: se continua con la sesion guardada.", "info", "Modo offline");
    return true;
  }
}

export function handleUnauthorized() {
  clearSession();
  showLogin();
  notifyError("Tu sesión expiró. Inicia sesión de nuevo.");
}

export function bindAuthUi() {
  const loginForm = $("#loginForm");
  loginForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitBtn = loginForm.querySelector('button[type="submit"]');
    const email = $("#loginEmail")?.value.trim();
    const password = $("#loginPassword")?.value;
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Entrando...";
    }
    try {
      const user = await login(email, password);
      const message = user.must_change_password
        ? "Primera sesión: define una contraseña nueva."
        : `Bienvenido, ${user.nombre}`;
      const modal = $("#changePasswordModal");
      if (user.must_change_password && modal) {
        modal.classList.add("open");
      }
      window.dispatchEvent(new CustomEvent("lims:auth", { detail: { user } }));
      if (!user.must_change_password) {
        window.dispatchEvent(new CustomEvent("lims:authenticated"));
      }
      if (loginForm.querySelector("#loginError")) {
        loginForm.querySelector("#loginError").textContent = message;
        loginForm.querySelector("#loginError").classList.add("success");
      }
    } catch (error) {
      const errorBox = $("#loginError");
      if (errorBox) {
        errorBox.textContent = error.message;
        errorBox.classList.remove("success");
      }
      notifyError(error);
    } finally {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Entrar";
      }
    }
  });

  $("#logoutBtn")?.addEventListener("click", () => logout().catch(notifyError));

  const changeForm = $("#changePasswordForm");
  changeForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitBtn = changeForm.querySelector('button[type="submit"]');
    const current = $("#changeCurrentPassword")?.value;
    const next = $("#changeNewPassword")?.value;
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Guardando...";
    }
    try {
      await changePassword(current, next);
      $("#changePasswordModal")?.classList.remove("open");
      notify("Contraseña actualizada", "success", "Listo");
      window.dispatchEvent(new CustomEvent("lims:authenticated"));
    } catch (error) {
      notifyError(error);
    } finally {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Guardar";
      }
    }
  });

  $("#skipChangePassword")?.addEventListener("click", () => {
    $("#changePasswordModal")?.classList.remove("open");
    window.dispatchEvent(new CustomEvent("lims:authenticated"));
    notify("Recuerda cambiar tu contraseña pronto desde Administracion.", "info", "Cambio de contraseña pendiente");
  });
  $("#closeChangePassword")?.addEventListener("click", () => {
    $("#changePasswordModal")?.classList.remove("open");
  });

  $("#loginForm")?.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      const modal = $("#changePasswordModal");
      if (modal) modal.classList.remove("open");
    }
  });
}