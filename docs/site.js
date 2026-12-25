(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const POPULAR = ["eng", "spa", "rus", "bel", "ukr", "fra", "deu", "por", "ara", "zho", "jpn", "hin"];
  const AUTH_USERS_KEY = "ava.pages.users.v1";
  const AUTH_SESSION_KEY = "ava.pages.session.v1";
  const REMEMBER_KEY = "ava.pages.remember.v1";
  const PBKDF2_ITERATIONS = 120000;
  const LOGIN_MAX_FAILS = 5;
  const LOGIN_LOCK_MS = 30000;
  const loginAttempts = new Map();
  const DEFAULT_ADMIN = {
    username: "admin",
    role: "admin",
    salt: "Q8709ks7c7s5wK9f5oY29Q==",
    hash: "s39gr/8iIu5Es77f2D/pGnX7TQYnuoUPt2BCMQdvnx4=",
  };
  // Hash del admin de demostración antiguo: se migra al nuevo en navegadores existentes.
  const LEGACY_ADMIN = {
    salt: "3OW9E/rN03aOP2lk5Y8vNQ==",
    hash: "mBCNlM2vvH5BPZ9jwQnK70hgGDuS470ILMK4/qhy8oc=",
  };
  let catalog = [];
  let byId = new Map();
  let activeChip = "";
  let authMode = "login";

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[char]));
  }

  function bytesToBase64(bytes) {
    let binary = "";
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return btoa(binary);
  }

  async function derivePassword(password, saltB64) {
    if (!window.crypto || !window.crypto.subtle) {
      throw new Error("Este navegador no soporta WebCrypto.");
    }
    const encoder = new TextEncoder();
    const keyMaterial = await crypto.subtle.importKey(
      "raw", encoder.encode(password), "PBKDF2", false, ["deriveBits"]
    );
    const salt = Uint8Array.from(atob(saltB64), (char) => char.charCodeAt(0));
    const bits = await crypto.subtle.deriveBits(
      { name: "PBKDF2", salt, iterations: PBKDF2_ITERATIONS, hash: "SHA-256" },
      keyMaterial,
      256
    );
    return bytesToBase64(new Uint8Array(bits));
  }

  function randomSalt() {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return bytesToBase64(bytes);
  }

  function loadUsers() {
    try {
      const raw = localStorage.getItem(AUTH_USERS_KEY);
      const parsed = raw ? JSON.parse(raw) : null;
      if (Array.isArray(parsed) && parsed.length) {
        let migrated = false;
        const users = parsed.map((user) => {
          if (
            user &&
            String(user.username).toLowerCase() === "admin" &&
            user.salt === LEGACY_ADMIN.salt &&
            user.hash === LEGACY_ADMIN.hash
          ) {
            migrated = true;
            return { ...user, salt: DEFAULT_ADMIN.salt, hash: DEFAULT_ADMIN.hash };
          }
          return user;
        });
        if (migrated) saveUsers(users);
        return users;
      }
    } catch (error) {
      /* storage corrupto: se regenera */
    }
    const seeded = [{ ...DEFAULT_ADMIN, createdAt: new Date().toISOString(), lastLogin: null }];
    saveUsers(seeded);
    return seeded;
  }

  function saveUsers(users) {
    try {
      localStorage.setItem(AUTH_USERS_KEY, JSON.stringify(users));
    } catch (error) {
      /* almacenamiento no disponible */
    }
  }

  function findUser(users, username) {
    const normalized = String(username || "").trim().toLowerCase();
    return users.find((user) => String(user.username).toLowerCase() === normalized) || null;
  }

  function currentSession() {
    try {
      // Migración: las sesiones antiguas en localStorage ya no se aceptan.
      localStorage.removeItem(AUTH_SESSION_KEY);
      const raw = sessionStorage.getItem(AUTH_SESSION_KEY);
      if (!raw) return null;
      const session = JSON.parse(raw);
      if (!session || !session.username) return null;
      return findUser(loadUsers(), session.username);
    } catch (error) {
      return null;
    }
  }

  function setSession(user) {
    try {
      localStorage.removeItem(AUTH_SESSION_KEY);
      if (user) sessionStorage.setItem(AUTH_SESSION_KEY, JSON.stringify({ username: user.username }));
      else sessionStorage.removeItem(AUTH_SESSION_KEY);
    } catch (error) {
      /* noop */
    }
  }

  function applySessionUI(user) {
    const locked = !user;
    document.body.classList.toggle("auth-locked", locked);
    const authScreen = $("#auth-screen");
    if (authScreen) authScreen.classList.toggle("hidden", !locked);
    const chip = $("#user-chip");
    const name = $("#user-name");
    const adminButton = $("#open-admin");
    const logout = $("#logout-btn");
    if (chip) chip.hidden = locked;
    if (name) name.textContent = user ? user.username : "—";
    if (adminButton) adminButton.hidden = locked || !user || user.role !== "admin";
    if (logout) logout.hidden = locked;
  }

  function setAuthMode(mode) {
    authMode = mode;
    const register = mode === "register";
    const title = $("#auth-title");
    const lead = $("#auth-lead");
    const confirmRow = $("#auth-confirm-row");
    const confirm = $("#auth-confirm");
    const rememberRow = $("#auth-remember-row");
    const options = $("#auth-options");
    const submit = $("#auth-submit");
    const switcher = $("#auth-switch");
    const switchLabel = $("#auth-switch-label");
    const forgot = $("#auth-forgot");
    const loginTab = $("#auth-tab-login");
    const registerTab = $("#auth-tab-register");
    const pass = $("#auth-pass");
    if (title) title.textContent = register ? "Crea tu cuenta" : "Inicia sesión en tu cuenta";
    if (lead) lead.textContent = register
      ? "Únete y empieza a explorar 7.923 idiomas."
      : "Tu próximo idioma empieza aquí.";
    if (confirmRow) confirmRow.classList.toggle("hidden", !register);
    if (confirm) confirm.required = register;
    if (options) options.classList.toggle("hidden", register);
    if (rememberRow) rememberRow.classList.toggle("hidden", register);
    if (forgot) forgot.classList.toggle("hidden", register);
    if (loginTab) {
      loginTab.classList.toggle("active", !register);
      loginTab.setAttribute("aria-selected", String(!register));
    }
    if (registerTab) {
      registerTab.classList.toggle("active", register);
      registerTab.setAttribute("aria-selected", String(register));
    }
    if (pass) pass.autocomplete = register ? "new-password" : "current-password";
    if (submit) submit.textContent = register ? "Crear cuenta" : "Acceso";
    if (switchLabel) switchLabel.textContent = register ? "¿Ya tienes una cuenta?" : "¿No tienes una cuenta?";
    if (switcher) switcher.textContent = register ? "Inicia sesión" : "Crear cuenta";
    showAuthError("");
  }

  function showAuthError(message, info = false) {
    const box = $("#auth-error");
    if (!box) return;
    box.textContent = message || "";
    box.classList.toggle("info", Boolean(message) && info);
    box.classList.toggle("hidden", !message);
  }

  function applyRememberedUser() {
    try {
      const saved = localStorage.getItem(REMEMBER_KEY);
      const input = $("#auth-user");
      const checkbox = $("#auth-remember");
      if (saved && input) input.value = saved;
      if (saved && checkbox) checkbox.checked = true;
    } catch (error) {
      /* almacenamiento no disponible */
    }
  }

  function rememberUsername(username, remember) {
    try {
      if (remember && username) localStorage.setItem(REMEMBER_KEY, username);
      else if (!remember) localStorage.removeItem(REMEMBER_KEY);
    } catch (error) {
      /* almacenamiento no disponible */
    }
  }

  function loginLockRemaining(username) {
    const entry = loginAttempts.get(username);
    if (!entry || !entry.lockedUntil) return 0;
    const remaining = Math.ceil((entry.lockedUntil - Date.now()) / 1000);
    if (remaining <= 0) {
      loginAttempts.delete(username);
      return 0;
    }
    return remaining;
  }

  function recordLoginFailure(username) {
    const entry = loginAttempts.get(username) || { fails: 0, lockedUntil: 0 };
    entry.fails += 1;
    if (entry.fails >= LOGIN_MAX_FAILS) {
      entry.lockedUntil = Date.now() + LOGIN_LOCK_MS;
      entry.fails = 0;
    }
    loginAttempts.set(username, entry);
  }

  function clearLoginFailures(username) {
    loginAttempts.delete(username);
  }

  async function handleAuthSubmit(event) {
    event.preventDefault();
    const username = $("#auth-user").value.trim().toLowerCase();
    const password = $("#auth-pass").value;
    const users = loadUsers();
    showAuthError("");
    if (!username || !password) {
      showAuthError("Escribe tu usuario y contraseña.");
      return;
    }
    if (authMode === "register") {
      const confirm = $("#auth-confirm").value;
      if (!/^[a-z0-9._-]{3,24}$/.test(username)) {
        showAuthError("El usuario debe tener 3–24 caracteres (minúsculas, números, . _ -).");
        return;
      }
      if (password.length < 8) {
        showAuthError("La contraseña debe tener al menos 8 caracteres.");
        return;
      }
      if (password !== confirm) {
        showAuthError("Las contraseñas no coinciden.");
        return;
      }
      if (findUser(users, username)) {
        showAuthError("Ese usuario ya existe.");
        return;
      }
      try {
        const salt = randomSalt();
        const hash = await derivePassword(password, salt);
        const user = {
          username,
          role: "user",
          salt,
          hash,
          createdAt: new Date().toISOString(),
          lastLogin: new Date().toISOString(),
        };
        users.push(user);
        saveUsers(users);
        setSession(user);
        if (authMode === "login") rememberUsername(username, Boolean($("#auth-remember")?.checked));
        $("#auth-form").reset();
        applySessionUI(user);
      } catch (error) {
        showAuthError(error.message || "No se pudo crear la cuenta.");
      }
      return;
    }
    const lockRemaining = loginLockRemaining(username);
    if (lockRemaining > 0) {
      showAuthError(`Demasiados intentos fallidos. Espera ${lockRemaining}s antes de reintentar.`);
      return;
    }
    const user = findUser(users, username);
    if (!user) {
      recordLoginFailure(username);
      showAuthError("Usuario o contraseña incorrectos.");
      return;
    }
    try {
      const hash = await derivePassword(password, user.salt);
      if (hash !== user.hash) {
        recordLoginFailure(username);
        showAuthError("Usuario o contraseña incorrectos.");
        return;
      }
      clearLoginFailures(username);
      user.lastLogin = new Date().toISOString();
      saveUsers(users);
      setSession(user);
      rememberUsername(username, Boolean($("#auth-remember")?.checked));
      $("#auth-form").reset();
      applySessionUI(user);
    } catch (error) {
      showAuthError(error.message || "No se pudo iniciar sesión.");
    }
  }

  function formatAdminDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";
    return date.toLocaleString("es-ES", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  function renderAdmin() {
    const session = currentSession();
    if (!session || session.role !== "admin") return;
    const users = loadUsers();
    const adminCount = users.filter((user) => user.role === "admin").length;
    const languageCount = catalog.length || 7923;
    const stats = $("#admin-stats");
    if (stats) {
      stats.innerHTML = [
        ["Usuarios", users.length.toLocaleString("es-ES")],
        ["Admins", adminCount.toLocaleString("es-ES")],
        ["Idiomas", languageCount.toLocaleString("es-ES")],
        ["Tu último acceso", formatAdminDate(session.lastLogin)],
      ].map(([label, value]) => `<div class="admin-stat"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join("");
    }
    const list = $("#admin-users");
    if (!list) return;
    const ordered = users.slice().sort((a, b) => (a.role === b.role ? a.username.localeCompare(b.username) : a.role === "admin" ? -1 : 1));
    list.innerHTML = ordered.map((user) => {
      const canDelete = user.username !== session.username && !(user.role === "admin" && adminCount <= 1);
      const badgeClass = user.role === "admin" ? "" : " user";
      const meta = `Creado ${formatAdminDate(user.createdAt)} · Último acceso ${formatAdminDate(user.lastLogin)}`;
      return `<div class="admin-user">
        <div>
          <strong>${escapeHtml(user.username)}<span class="role-badge${badgeClass}">${user.role === "admin" ? "ADMIN" : "USUARIO"}</span></strong>
          <small>${escapeHtml(meta)}</small>
        </div>
        ${canDelete ? `<button class="admin-delete" type="button" data-user="${escapeHtml(user.username)}">Eliminar</button>` : ""}
      </div>`;
    }).join("");
  }

  function openAdmin() {
    const session = currentSession();
    if (!session || session.role !== "admin") return;
    renderAdmin();
    const modal = $("#admin-modal");
    if (modal) modal.classList.remove("hidden");
  }

  function closeAdmin() {
    const modal = $("#admin-modal");
    if (modal) modal.classList.add("hidden");
  }

  function setFormMessage(selector, message, isError = false) {
    const box = $(selector);
    if (!box) return;
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
    box.classList.toggle("error", Boolean(isError));
  }

  async function handleCreateUser(event) {
    event.preventDefault();
    const username = $("#admin-new-user").value.trim().toLowerCase();
    const password = $("#admin-new-pass").value;
    const role = $("#admin-new-role").value === "admin" ? "admin" : "user";
    setFormMessage("#admin-create-msg", "");
    if (!/^[a-z0-9._-]{3,24}$/.test(username)) {
      setFormMessage("#admin-create-msg", "Usuario inválido: usa 3–24 caracteres (a-z, 0-9, . _ -).", true);
      return;
    }
    if (password.length < 6) {
      setFormMessage("#admin-create-msg", "La contraseña debe tener al menos 6 caracteres.", true);
      return;
    }
    const users = loadUsers();
    if (findUser(users, username)) {
      setFormMessage("#admin-create-msg", "Ese usuario ya existe.", true);
      return;
    }
    try {
      const salt = randomSalt();
      const hash = await derivePassword(password, salt);
      users.push({
        username,
        role,
        salt,
        hash,
        createdAt: new Date().toISOString(),
        lastLogin: null,
      });
      saveUsers(users);
      $("#admin-create-form").reset();
      setFormMessage("#admin-create-msg", `Usuario “${username}” creado como ${role === "admin" ? "admin" : "usuario"}.`);
      renderAdmin();
    } catch (error) {
      setFormMessage("#admin-create-msg", error.message || "No se pudo crear el usuario.", true);
    }
  }

  async function handleChangePassword(event) {
    event.preventDefault();
    const session = currentSession();
    if (!session) return;
    const current = $("#admin-old-pass").value;
    const next = $("#admin-new-pass2").value;
    setFormMessage("#admin-pass-msg", "");
    if (next.length < 6) {
      setFormMessage("#admin-pass-msg", "La nueva contraseña debe tener al menos 6 caracteres.", true);
      return;
    }
    try {
      const users = loadUsers();
      const user = findUser(users, session.username);
      if (!user) return;
      const oldHash = await derivePassword(current, user.salt);
      if (oldHash !== user.hash) {
        setFormMessage("#admin-pass-msg", "La contraseña actual no es correcta.", true);
        return;
      }
      const salt = randomSalt();
      user.salt = salt;
      user.hash = await derivePassword(next, salt);
      saveUsers(users);
      $("#admin-pass-form").reset();
      setFormMessage("#admin-pass-msg", "Contraseña actualizada en este navegador.");
    } catch (error) {
      setFormMessage("#admin-pass-msg", error.message || "No se pudo actualizar la contraseña.", true);
    }
  }

  function initAuth() {
    loadUsers();
    applyRememberedUser();
    setAuthMode("login");
    applySessionUI(currentSession());
    const form = $("#auth-form");
    if (form) form.addEventListener("submit", handleAuthSubmit);
    const switcher = $("#auth-switch");
    if (switcher) switcher.addEventListener("click", () => setAuthMode(authMode === "login" ? "register" : "login"));
    const loginTab = $("#auth-tab-login");
    if (loginTab) loginTab.addEventListener("click", () => setAuthMode("login"));
    const registerTab = $("#auth-tab-register");
    if (registerTab) registerTab.addEventListener("click", () => setAuthMode("register"));
    const forgot = $("#auth-forgot");
    if (forgot) forgot.addEventListener("click", () => {
      showAuthError("Esta demo guarda las cuentas solo en este navegador. Pide al admin que te asigne una contraseña nueva o crea otra cuenta.", true);
    });
    const logout = $("#logout-btn");
    if (logout) logout.addEventListener("click", () => {
      setSession(null);
      closeAdmin();
      setAuthMode("login");
      applySessionUI(null);
      applyRememberedUser();
      window.scrollTo({ top: 0, behavior: "instant" });
      const userInput = $("#auth-user");
      if (userInput) userInput.focus();
    });
    const adminButton = $("#open-admin");
    if (adminButton) adminButton.addEventListener("click", openAdmin);
    const adminClose = $("#admin-close");
    if (adminClose) adminClose.addEventListener("click", closeAdmin);
    const adminModal = $("#admin-modal");
    if (adminModal) adminModal.addEventListener("click", (event) => {
      if (event.target === adminModal) closeAdmin();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeAdmin();
    });
    const createForm = $("#admin-create-form");
    if (createForm) createForm.addEventListener("submit", handleCreateUser);
    const passForm = $("#admin-pass-form");
    if (passForm) passForm.addEventListener("submit", handleChangePassword);
    const usersList = $("#admin-users");
    if (usersList) usersList.addEventListener("click", (event) => {
      const button = event.target.closest(".admin-delete");
      if (!button) return;
      const target = button.dataset.user;
      const session = currentSession();
      if (!session || session.role !== "admin" || target === session.username) return;
      const users = loadUsers();
      const user = findUser(users, target);
      if (!user) return;
      if (user.role === "admin" && users.filter((item) => item.role === "admin").length <= 1) return;
      if (!window.confirm(`¿Eliminar al usuario “${target}”?`)) return;
      saveUsers(users.filter((item) => item.username.toLowerCase() !== target.toLowerCase()));
      renderAdmin();
    });
  }

  function fold(value) {
    return String(value || "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLocaleLowerCase()
      .trim();
  }

  function label(item) {
    if (item.id === "eng") return "English · Inglés";
    if (item.id === "spa") return "Español · Spanish";
    if (item.id === "rus") return "Русский · Ruso · Russian";
    if (item.id === "bel") return "Беларуская · Bielorruso · Belarusian";
    if (item.id === "ukr") return "Українська · Ucraniano · Ukrainian";
    if (item.native && item.native !== item.name) return `${item.native} · ${item.name}`;
    return item.name;
  }

  function itemHtml(item) {
    const names = [];
    if (item.native && item.native !== item.name) names.push(item.name);
    if (item.es && item.es !== item.name && item.es !== item.native) names.push(item.es);
    if (!names.length && item.bcp47) names.push(item.bcp47);
    const sub = names.join(" · ");
    const safe = (text) => String(text).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
    return `<div class="lang-item"><strong>${safe(label(item))}</strong>${sub ? `<span>${safe(sub)}</span>` : ""}<small>${safe((item.code || item.id).toUpperCase())}${item.popular ? " · POPULAR" : ""}</small></div>`;
  }

  function render(items, total) {
    const box = $("#lang-results");
    const more = $("#lang-more");
    if (!box) return;
    if (!items.length) {
      box.innerHTML = `<p class="lang-more">No encontré ese idioma. Prueba con su nombre en inglés, su nombre nativo o su código ISO (ej. bel, ru, be).</p>`;
      if (more) more.textContent = "";
      return;
    }
    const shown = items.slice(0, 40);
    box.innerHTML = shown.map(itemHtml).join("");
    if (more) {
      more.textContent = total > shown.length
        ? `Mostrando ${shown.length} de ${total.toLocaleString("es-ES")} coincidencias. Afina la búsqueda para ver más.`
        : `${total.toLocaleString("es-ES")} coincidencia${total === 1 ? "" : "s"}.`;
    }
  }

  function doSearch() {
    const input = $("#lang-search");
    const query = fold(input ? input.value : "");
    if (!catalog.length) return;
    if (!query) {
      const items = POPULAR.map((id) => byId.get(id)).filter(Boolean);
      render(items, items.length);
      return;
    }
    const terms = query.split(/\s+/).filter(Boolean);
    const matches = catalog.filter((item) => {
      const haystack = fold(`${item.name} ${item.native} ${item.es} ${item.code} ${item.id}`);
      return terms.every((term) => haystack.includes(term));
    });
    render(matches, matches.length);
  }

  function renderChips() {
    const box = $("#lang-chips");
    if (!box) return;
    box.innerHTML = "";
    for (const id of POPULAR) {
      const item = byId.get(id);
      if (!item) continue;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.textContent = item.native || item.name;
      button.title = item.name;
      button.addEventListener("click", () => {
        activeChip = activeChip === id ? "" : id;
        const input = $("#lang-search");
        if (input) input.value = activeChip ? (item.native || item.name) : "";
        document.querySelectorAll(".chip").forEach((chip) => chip.classList.toggle("active", activeChip && chip === button));
        doSearch();
      });
      if (activeChip === id) button.classList.add("active");
      box.appendChild(button);
    }
  }

  async function init() {
    const count = $("#catalog-count");
    try {
      const response = await fetch("languages.json");
      catalog = await response.json();
      byId = new Map(catalog.map((item) => [item.id, item]));
      if (count) count.textContent = catalog.length.toLocaleString("es-ES");
      const input = $("#lang-search");
      if (input) {
        let timer = null;
        input.addEventListener("input", () => {
          activeChip = "";
          document.querySelectorAll(".chip").forEach((chip) => chip.classList.remove("active"));
          clearTimeout(timer);
          timer = setTimeout(doSearch, 80);
        });
      }
      renderChips();
      const items = POPULAR.map((id) => byId.get(id)).filter(Boolean);
      render(items, items.length);
    } catch (error) {
      if (count) count.textContent = "7.923";
      const box = $("#lang-results");
      if (box) box.innerHTML = `<p class="lang-more">El buscador necesita servirse por HTTP (GitHub Pages). Abre la página publicada para probarlo.</p>`;
    }
  }

  function initPwa() {
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => {
        navigator.serviceWorker.register("sw.js").catch(() => {});
      });
    }
    const button = $("#install-app");
    if (!button) return;
    let deferredPrompt = null;
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferredPrompt = event;
      button.hidden = false;
    });
    button.addEventListener("click", async () => {
      if (!deferredPrompt) {
        button.hidden = true;
        return;
      }
      deferredPrompt.prompt();
      try {
        await deferredPrompt.userChoice;
      } catch (error) {
        /* noop */
      }
      deferredPrompt = null;
      button.hidden = true;
    });
    window.addEventListener("appinstalled", () => {
      deferredPrompt = null;
      button.hidden = true;
    });
  }

  // ------------------------------------------------------------ support (NVIDIA NIM via local backend)

  const SUPPORT_ENDPOINT = /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(window.location.origin)
    ? "/api/support"
    : "http://127.0.0.1:8777/api/support";
  let supportHistory = [];
  let supportBusy = false;

  function addSupportMessage(text, role = "bot", isError = false, extraClass = "") {
    const chat = $("#support-chat");
    if (!chat) return null;
    const bubble = document.createElement("div");
    bubble.className = `support-msg ${role}${isError ? " error" : ""}${extraClass ? ` ${extraClass}` : ""}`;
    const label = document.createElement("span");
    label.className = "support-role";
    label.textContent = role === "user" ? "Tú" : "Ava Support";
    const body = document.createElement("p");
    body.textContent = text;
    bubble.append(label, body);
    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight;
    return bubble;
  }

  function setSupportStatus(connected, text) {
    const dot = $("#support-dot");
    const status = $("#support-status-text");
    if (dot) dot.classList.toggle("off", !connected);
    if (status && text) status.textContent = text;
  }

  async function askSupport(rawQuestion) {
    const question = String(rawQuestion || "").trim();
    if (!question || supportBusy) return;
    const input = $("#support-input");
    const button = $("#support-send");
    if (question.length < 2) return;
    supportBusy = true;
    if (button) button.disabled = true;
    if (input) input.value = "";
    addSupportMessage(question, "user");
    const typing = addSupportMessage("Pensando con NVIDIA NIM…", "bot", false, "typing");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 75000);
    try {
      const response = await fetch(SUPPORT_ENDPOINT, {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: question,
          history: supportHistory.slice(-6),
        }),
        signal: controller.signal,
      });
      let data = null;
      try {
        data = await response.json();
      } catch (error) {
        data = null;
      }
      if (!response.ok) {
        throw new Error((data && data.error) || `HTTP ${response.status}`);
      }
      const answer = String((data && data.answer) || "").trim();
      if (!answer) throw new Error("Ava no devolvió respuesta.");
      if (typing) typing.remove();
      addSupportMessage(answer, "bot");
      supportHistory.push({ role: "user", content: question });
      supportHistory.push({ role: "assistant", content: answer });
      supportHistory = supportHistory.slice(-10);
      setSupportStatus(true, "Conectado a Ava local · respuestas con NVIDIA NIM");
    } catch (error) {
      if (typing) typing.remove();
      const timedOut = error && error.name === "AbortError";
      const offline = error instanceof TypeError || timedOut;
      const message = offline
        ? (timedOut
          ? "Ava local tardó demasiado en responder. Revisa tu conexión/modelo o vuelve a intentar; también puedes abrir un issue en GitHub."
          : "No pude conectar con Ava local en http://127.0.0.1:8777. Abre Ava en tu compu con `cd ~/ava && ./web.sh` y vuelve a intentar. Si estás en otro dispositivo, este navegador bloquea localhost o quieres reportar algo, abre un issue en GitHub.")
        : (error.message || "No se pudo obtener respuesta.");
      addSupportMessage(message, "bot", true);
      setSupportStatus(false, "Sin conexión con el soporte IA local · abre un issue para ayuda");
    } finally {
      clearTimeout(timer);
      supportBusy = false;
      if (button) button.disabled = false;
    }
  }

  function initSupport() {
    const form = $("#support-form");
    const input = $("#support-input");
    if (form) {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        if (input) askSupport(input.value);
      });
    }
    if (input) {
      input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          askSupport(input.value);
        }
      });
    }
    const suggestions = $("#support-suggestions");
    if (suggestions) {
      suggestions.addEventListener("click", (event) => {
        const button = event.target.closest("button[data-question]");
        if (!button) return;
        askSupport(button.dataset.question);
      });
    }
  }

  function ready() {
    init();
    initPwa();
    initAuth();
    initSupport();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
  else ready();
})();
