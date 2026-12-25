/* ============================================================
   AVA — World Language Studio
   ============================================================ */

(() => {
  "use strict";

  const TOKEN = window.AVA_TOKEN || "";
  const VERSION = window.AVA_VERSION || "2.0";
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const VIEW_META = {
    learn: { title: "Studio", eyebrow: "WORLD LANGUAGE STUDIO" },
    chat: { title: "Coach", eyebrow: "YOUR LANGUAGE COACH" },
    speaking: { title: "Speaking", eyebrow: "SPEAKING PRACTICE" },
    progress: { title: "Profile", eyebrow: "YOUR LANGUAGE JOURNEY" },
    memory: { title: "Notebook", eyebrow: "VOCABULARY & FIXES" },
    settings: { title: "Settings", eyebrow: "COACH SETUP" },
  };

  const DEFAULT_LANGUAGE = {
    id: "eng",
    code: "en",
    alpha3: "eng",
    name: "English",
    native: "English",
    es: "Inglés",
    bcp47: "en-US",
  };

  const TOOL_ICONS = {
    web_search: "i-globe",
    fetch_url: "i-globe",
    remember: "i-book",
    recall: "i-book",
    forget: "i-book",
    task_add: "i-check-square",
    task_list: "i-list",
    task_done: "i-check",
    speak: "i-volume",
  };

  const state = {
    view: "learn",
    busy: false,
    voice: localStorage.getItem("ava.voice") !== "0",
    userName: localStorage.getItem("ava.name") || "",
    status: null,
    attachments: [],
    memoryQuery: "",
    currentTurn: null,
    busyPoll: null,
    challenges: [],
    categories: [],
    levelFilter: "all",
    categoryFilter: "all",
    session: null,
    timer: null,
    profileDirty: false,
    progress: null,
    learn: null,
    lesson: null,
    placementQuestions: null,
    placementIndex: 0,
    placementAnswers: [],
    placementSelection: null,
    placementBusy: false,
    language: null,
    languageBusy: false,
    languageMap: new Map(),
    languagesQueried: false,
    learnLoading: false,
    learnRequest: 0,
    challengesLoading: false,
    challengesError: "",
    challengesRequest: 0,
    lessonLoading: false,
    lessonRequest: 0,
    onboardingRetake: false,
  };

  // ------------------------------------------------------------ utils

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[char]));
  }

  function icon(symbol, className = "icon") {
    return `<svg class="${className}"><use href="#${symbol}"></use></svg>`;
  }

  function nowTime() {
    return new Date().toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
  }

  function formatDate(value, long = false) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    const today = new Date();
    const sameDay = date.toDateString() === today.toDateString();
    if (long) return date.toLocaleDateString("es-ES", { day: "2-digit", month: "short", year: "numeric" });
    if (sameDay) return date.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
    return date.toLocaleDateString("es-ES", { day: "2-digit", month: "2-digit" }) + " " +
      date.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
  }

  function formatUptime(seconds) {
    const s = Number(seconds) || 0;
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m`;
    return `${Math.floor(m / 60)}h ${m % 60}m`;
  }

  function capitalize(value) {
    const text = String(value || "").trim();
    return text ? text.charAt(0).toUpperCase() + text.slice(1) : "";
  }

  function toast(message, type = "info") {
    const stack = $("#toast-stack");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    const symbol = type === "success" ? "i-check" : type === "error" ? "i-x" : type === "warn" ? "i-alert" : "i-spark";
    el.innerHTML = `${icon(symbol)}<span></span>`;
    el.querySelector("span").textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      setTimeout(() => el.remove(), 220);
    }, 4200);
  }

  function words(text) {
    return String(text || "").trim().split(/\s+/).filter(Boolean).length;
  }

  function currentLanguage() {
    return state.language || state.status?.language || DEFAULT_LANGUAGE;
  }

  function isEnglish() {
    const language = currentLanguage();
    return language.id === "eng" || language.code === "en" || language.alpha3 === "eng";
  }

  function speechLocale() {
    const language = currentLanguage();
    return language.bcp47 || (language.code ? `${language.code}-${String(language.code).toUpperCase()}` : "en-US");
  }

  function languageTitle(language) {
    const lang = language || currentLanguage();
    const native = lang.native || lang.name || lang.id || "English";
    const name = lang.name && lang.name !== native ? ` · ${lang.name}` : "";
    return `${native}${name}`;
  }

  function updateLanguageUI(status) {
    const language = currentLanguage();
    const count = Number(status?.language_count || state.status?.language_count || 0);
    const title = languageTitle(language);
    const set = (selector, value) => {
      const el = $(selector);
      if (el) el.textContent = value;
    };
    set("#intro-language", title);
    set("#settings-language", title);
    set("#language-current", title);
    if (count) {
      set("#settings-language-hint", `${languageTitle(language)} (${language.code || language.id}) · ${count.toLocaleString("es-ES")} idiomas disponibles`);
      set("#language-count", `${count.toLocaleString("es-ES")} idiomas ISO 639-3 · práctica 100% en ${language.native || language.name}`);
    } else {
      set("#settings-language-hint", `${languageTitle(language)} (${language.code || language.id})`);
    }
  }

  // ------------------------------------------------------------ API

  async function api(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (options.body && typeof options.body === "string" && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    if (TOKEN) headers["X-Ava-Token"] = TOKEN;
    const response = await fetch(path, {
      ...options,
      headers,
      cache: "no-store",
      credentials: "omit",
    });
    const contentType = response.headers.get("content-type") || "";
    let data = null;
    if (contentType.includes("application/json")) data = await response.json().catch(() => null);
    else data = await response.text().catch(() => "");
    if (!response.ok) {
      const message = (data && data.error) || (typeof data === "string" && data) || `HTTP ${response.status}`;
      throw new Error(message);
    }
    return data;
  }

  // ------------------------------------------------------------ markdown

  function inlineFormat(text) {
    const codePieces = [];
    text = text.replace(/`([^`]+)`/g, (_, code) => {
      const index = codePieces.push(`<code>${code}</code>`) - 1;
      return `\u0000IC${index}\u0000`;
    });
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
    text = text.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    text = text.replace(
      /\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );
    text = text.replace(
      /(^|[\s(])(https?:\/\/[^\s<)]+)/g,
      '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>'
    );
    text = text.replace(/\u0000IC(\d+)\u0000/g, (_, index) => codePieces[Number(index)]);
    return text;
  }

  function renderTextSegment(escaped) {
    const lines = escaped.split("\n");
    let output = "";
    let list = null;
    let paragraph = [];
    const closeList = () => {
      if (list) {
        output += `</${list}>`;
        list = null;
      }
    };
    const flushParagraph = () => {
      if (paragraph.length) {
        output += `<p>${paragraph.join("<br>")}</p>`;
        paragraph = [];
      }
    };

    for (const rawLine of lines) {
      const line = rawLine.replace(/\s+$/, "");
      if (!line.trim()) {
        flushParagraph();
        closeList();
        continue;
      }
      const heading = line.match(/^(#{1,4})\s+(.*)$/);
      if (heading) {
        flushParagraph();
        closeList();
        const level = Math.min(heading[1].length + 1, 5);
        output += `<h${level}>${inlineFormat(heading[2])}</h${level}>`;
        continue;
      }
      if (/^>\s?/.test(line)) {
        flushParagraph();
        closeList();
        output += `<blockquote>${inlineFormat(line.replace(/^>\s?/, ""))}</blockquote>`;
        continue;
      }
      if (/^(-{3,}|\*{3,})$/.test(line.trim())) {
        flushParagraph();
        closeList();
        output += "<hr>";
        continue;
      }
      if (/^\s*[-*]\s+/.test(line)) {
        flushParagraph();
        if (list !== "ul") {
          closeList();
          output += "<ul>";
          list = "ul";
        }
        output += `<li>${inlineFormat(line.replace(/^\s*[-*]\s+/, ""))}</li>`;
        continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        flushParagraph();
        if (list !== "ol") {
          closeList();
          output += "<ol>";
          list = "ol";
        }
        output += `<li>${inlineFormat(line.replace(/^\s*\d+\.\s+/, ""))}</li>`;
        continue;
      }
      closeList();
      paragraph.push(inlineFormat(line));
    }
    flushParagraph();
    closeList();
    return output;
  }

  function renderMarkdown(markdown) {
    const parts = String(markdown || "").split(/```/);
    let output = "";
    parts.forEach((part, index) => {
      if (index % 2 === 1) {
        let code = part;
        let language = "code";
        const newline = part.indexOf("\n");
        if (newline >= 0) {
          const first = part.slice(0, newline).trim();
          if (first && first.length < 24 && !first.includes(" ")) {
            language = first;
            code = part.slice(newline + 1);
          }
        } else if (part.trim() && part.trim().length < 24) {
          language = part.trim();
          code = "";
        }
        output += `<div class="code-block"><div class="code-head"><span>${escapeHtml(language)}</span><button class="copy-code" type="button">Copiar</button></div><pre><code>${escapeHtml(code.replace(/\n$/, ""))}</code></pre></div>`;
      } else {
        output += renderTextSegment(escapeHtml(part));
      }
    });
    return output;
  }

  // ------------------------------------------------------------ status / greeting

  function updateGreeting() {
    const name = state.userName || capitalize(state.status?.user || "");
    const hour = new Date().getHours();
    const prefix = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    const dateEl = $("#studio-date");
    const language = currentLanguage();
    const studio = isEnglish() ? "REAL-ENGLISH STUDIO" : `${String(language.native || language.name || "WORLD LANGUAGE").toUpperCase()} STUDIO`;
    if (dateEl) {
      const date = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
      dateEl.textContent = `${studio} · ${date.toUpperCase()}`;
    }
    const chatGreeting = $("#greeting");
    if (chatGreeting) chatGreeting.textContent = name ? `${prefix}, ${name}.` : "Ready for C1?";
    const learnGreeting = $("#learn-greeting");
    if (learnGreeting) {
      learnGreeting.textContent = name
        ? `${prefix}, ${name}.`
        : (isEnglish() ? "Your real-English studio." : `Your ${language.native || language.name} studio.`);
    }
  }

  function updateConnection(online) {
    const badge = $("#conn-badge");
    const label = $("#conn-label");
    label.textContent = online ? "ONLINE" : "OFFLINE";
    badge.style.borderColor = online ? "" : "rgba(255,92,122,.3)";
    badge.style.background = online ? "" : "rgba(255,92,122,.07)";
    label.style.color = online ? "" : "#ffb5c2";
  }

  function scoreText(value) {
    return value ? Number(value).toFixed(1) : "—";
  }

  function syncLearningStats(learning) {
    if (!learning) return;
    const xp = Number(learning.total_xp || 0);
    const streak = Number(learning.streak || 0);
    const level = Number(learning.level || 1);
    const daily = Number(learning.today_xp || 0);
    const goal = Number(learning.daily_goal || 30);
    const percent = Math.min(100, Math.round((daily / Math.max(1, goal)) * 100));
    const set = (selector, value) => {
      const el = $(selector);
      if (el) el.textContent = value;
    };
    set("#top-streak", streak);
    set("#top-xp", xp);
    set("#top-level", level);
    set("#side-xp", xp);
    set("#side-streak", streak);
    set("#side-level-num", level);
    const cappedDaily = Math.min(daily, goal);
    set("#goal-text", `${cappedDaily} / ${goal} XP`);
    set("#goal-percent", `${percent}%`);
    const goalBar = $("#goal-bar");
    if (goalBar) goalBar.style.width = `${percent}%`;
    set("#side-rhythm-note", `${streak} ${streak === 1 ? "day" : "days"}`);
    set("#side-level-note", level);
    set("#info-attempts", `${learning.lessons_completed || 0} lecciones`);
    set("#profile-xp", xp);
    set("#profile-lessons", learning.lessons_completed || 0);
    set("#profile-level-stat", level);
    const profileDaily = $("#profile-daily");
    if (profileDaily) profileDaily.innerHTML = `${cappedDaily}<em>/${goal}</em>`;
    const ring = $("#goal-ring");
    if (ring) ring.style.setProperty("--p", percent);
    state.learning = learning;
  }

  function applyStatus(status) {
    state.status = status;
    if (status.language && typeof status.language === "object") state.language = status.language;
    updateLanguageUI(status);
    const speaking = status.speaking || {};
    const learning = status.learning || {};
    $("#side-level").textContent = status.level === "C1" ? "TARGET · C1" : "TARGET · B2 → C1";
    $("#side-version").textContent = `v${status.version || VERSION}`;
    $("#lab-attempts").textContent = speaking.total ?? 0;
    $("#lab-avg").textContent = scoreText(speaking.average);
    $("#lab-streak").textContent = speaking.streak ?? 0;
    syncLearningStats(learning);

    const voiceEngine = $("#voice-engine");
    if (voiceEngine) voiceEngine.textContent = `Motor de voz: ${status.voice_name || currentLanguage().native || "AvaNeural · en-US"}`;
    $("#info-version").textContent = `v${status.version || VERSION}`;
    $("#info-model").textContent = String(status.model || "").split("/").pop() || "—";
    $("#info-uptime").textContent = formatUptime(status.uptime);
    $("#info-user").textContent = status.user || "—";
    $("#info-host").textContent = status.hostname || "—";

    const sttStatus = $("#stt-status");
    const browserStt = browserSpeechAvailable();
    if (status.stt_available || browserStt) {
      sttStatus.innerHTML = `<span class="pulse-dot"></span> ${browserStt ? "Micrófono del navegador listo" : "Micrófono y transcriptor listos"}`;
      sttStatus.classList.remove("warn");
    } else {
      sttStatus.innerHTML = `<span class="pulse-dot"></span> Sin micrófono: usa el modo escritura`;
      sttStatus.classList.add("warn");
    }

    if (!state.userName && status.user) {
      state.userName = capitalize(status.user);
      localStorage.setItem("ava.name", state.userName);
    }
    $("#name-input").value = state.userName;
    updateGreeting();

    if (!state.profileDirty) {
      state.profile = {
        level: status.level || "B2",
        goal: status.goal || "",
        interests: status.interests || "",
      };
      $("#profile-level").value = state.profile.level;
      $("#profile-goal").value = state.profile.goal;
      $("#profile-interests").value = state.profile.interests;
    }

    if (!state.modelsLoaded && !$("#model-select").value) {
      const current = document.createElement("option");
      current.value = status.model;
      current.textContent = status.model;
      $("#model-select").appendChild(current);
      $("#model-select").value = status.model;
      $("#model-hint").textContent = `Activo: ${status.model}`;
    } else if (state.modelsLoaded) {
      $("#model-select").value = status.model;
      $("#model-hint").textContent = `Activo: ${status.model} · ${status.fallbacks?.length || 0} fallbacks`;
    }
  }

  async function refreshStatus() {
    try {
      const status = await api("/api/status");
      updateConnection(true);
      applyStatus(status);
      if (status.busy && !state.busy) {
        setBusy(true, "Ava está trabajando en otra ventana…");
        pollBusy();
      }
      return status;
    } catch (error) {
      updateConnection(false);
      return null;
    }
  }

  async function loadSecurityPanel() {
    const list = $("#security-checks");
    const box = $("#security-shield");
    const text = $("#security-shield-text");
    const warnings = $("#security-warnings");
    if (!list || !text) return;
    try {
      const data = await api("/api/security");
      const active = Boolean(data.ok);
      list.replaceChildren();
      box?.classList.toggle("ok", active);
      text.textContent = active
        ? `Escudo activo · ${data.shield || "protegido"}`
        : `Escudo con avisos · ${data.shield || "revisar"}`;
      (data.checks || []).forEach((check) => {
        const row = document.createElement("div");
        row.className = "setting-row";
        const label = document.createElement("span");
        label.textContent = check.label || check.id || "Comprobación";
        if (check.detail) label.title = check.detail;
        const value = document.createElement("strong");
        value.textContent = check.ok ? "Activo" : "Revisar";
        row.appendChild(label);
        row.appendChild(value);
        list.appendChild(row);
      });
      const notes = (data.warnings || []).filter(Boolean);
      warnings.textContent = notes.length ? `Avisos: ${notes.join(" · ")}` : "";
    } catch (error) {
      list.replaceChildren();
      text.textContent = "No pude leer el estado del escudo";
      warnings.textContent = error.message || "";
    }
  }

  async function pollBusy() {
    if (state.busyPoll) return;
    state.busyPoll = setInterval(async () => {
      const status = await refreshStatus().catch(() => null);
      if (!status || !status.busy) {
        clearInterval(state.busyPoll);
        state.busyPoll = null;
        if (!state.currentTurn?.done) {
          setBusy(false);
          await loadHistory();
        }
      }
    }, 2500);
  }

  // ------------------------------------------------------------ chat

  function updateEmptyVisibility() {
    const hasMessages = $("#messages").children.length > 0;
    $("#empty-state").classList.toggle("hidden", hasMessages);
  }

  function scrollToBottom(force = false) {
    const scroller = $("#chat-scroll");
    const nearBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 160;
    if (force || nearBottom) scroller.scrollTop = scroller.scrollHeight;
  }

  function userInitial() {
    const name = state.userName || "You";
    return name.trim().charAt(0).toUpperCase() || "Y";
  }

  function addUserMessage(text, attachments = []) {
    const el = document.createElement("div");
    el.className = "message user";
    el.innerHTML = `
      <div class="avatar user-avatar">${escapeHtml(userInitial())}</div>
      <div class="body">
        <div class="meta"><span class="name">YOU</span><span class="sep">·</span><span>${nowTime()}</span></div>
        <div class="bubble"></div>
      </div>`;
    el.querySelector(".bubble").textContent = text;
    if (attachments.length) {
      const files = document.createElement("div");
      files.className = "msg-files";
      files.innerHTML = attachments
        .map((file) => `<span>${icon("i-paperclip")}${escapeHtml(file.name)}</span>`)
        .join("");
      el.querySelector(".body").appendChild(files);
    }
    $("#messages").appendChild(el);
    updateEmptyVisibility();
    scrollToBottom(true);
  }

  function addAssistantMessage(content, createdAt) {
    const el = document.createElement("div");
    el.className = "message assistant";
    el.innerHTML = `
      <div class="avatar orb tiny"></div>
      <div class="body">
        <div class="meta"><span class="name">AVA</span><span class="sep">·</span><span>${formatDate(createdAt)}</span></div>
        <div class="bubble"></div>
      </div>`;
    el.querySelector(".bubble").innerHTML = renderMarkdown(content);
    $("#messages").appendChild(el);
    updateEmptyVisibility();
  }

  function createTurn() {
    const el = document.createElement("div");
    el.className = "message assistant";
    el.innerHTML = `
      <div class="avatar orb tiny"></div>
      <div class="body">
        <div class="meta"><span class="name">AVA</span><span class="sep">·</span><span>${nowTime()}</span><span class="sep">·</span><span class="turn-status">online</span></div>
        <div class="activity hidden">
          <div class="activity-head">${icon("i-spark")}<span>Coach activity</span><span class="activity-count"></span></div>
          <div class="activity-items"></div>
        </div>
        <div class="bubble"><div class="typing"><span class="typing-dots"><i></i><i></i><i></i></span><span class="typing-label">Thinking…</span></div></div>
      </div>`;
    $("#messages").appendChild(el);
    updateEmptyVisibility();
    scrollToBottom(true);

    const activity = el.querySelector(".activity");
    const activityItems = el.querySelector(".activity-items");
    const activityCount = el.querySelector(".activity-count");
    const typingLabel = el.querySelector(".typing-label");
    const bubble = el.querySelector(".bubble");
    const statusLabel = el.querySelector(".turn-status");
    let toolCount = 0;
    let done = false;

    return {
      el,
      get done() { return done; },
      setTyping(text) {
        if (!done) {
          typingLabel.textContent = text;
          statusLabel.textContent = text.toLowerCase();
        }
      },
      addTool(event) {
        if (done) return;
        activity.classList.remove("hidden");
        toolCount += 1;
        activityCount.textContent = `· ${toolCount}`;
        const row = document.createElement("div");
        row.className = "activity-item";
        row.dataset.id = event.id || `tool-${toolCount}`;
        row.innerHTML = `
          <span class="tool-icon">${icon(TOOL_ICONS[event.name] || "i-spark")}</span>
          <span class="activity-main"><span class="tool-name"></span><span class="tool-summary"></span></span>
          <span class="tool-state wait"><span class="pulse-dot"></span></span>`;
        row.querySelector(".tool-name").textContent = event.name || "tool";
        row.querySelector(".tool-summary").textContent = event.summary || "";
        activityItems.appendChild(row);
        scrollToBottom();
      },
      finishTool(event) {
        if (done) return;
        const rows = $$(".activity-item", activityItems);
        const row = rows.find((item) => item.dataset.id === event.id) || rows[rows.length - 1];
        if (!row) return;
        const stateEl = row.querySelector(".tool-state");
        stateEl.className = `tool-state ${event.ok ? "ok" : "fail"}`;
        stateEl.innerHTML = icon(event.ok ? "i-check" : "i-x");
        if (event.summary) row.querySelector(".tool-summary").textContent = event.summary;
        if (event.output) {
          const pre = document.createElement("pre");
          pre.className = "activity-output";
          pre.textContent = event.output;
          row.appendChild(pre);
        }
        scrollToBottom();
      },
      finish(content) {
        if (done) return;
        done = true;
        bubble.innerHTML = renderMarkdown(content || "(No answer)");
        statusLabel.textContent = "done";
        scrollToBottom(true);
      },
      fail(message) {
        if (done) return;
        done = true;
        bubble.classList.add("error");
        bubble.innerHTML = `<strong>Ava couldn't answer.</strong><br>${escapeHtml(message)}`;
        statusLabel.textContent = "error";
        scrollToBottom(true);
      },
    };
  }

  function handleEvent(event, turn) {
    if (!event || !event.type) return;
    switch (event.type) {
      case "thinking":
        turn.setTyping(event.step === 1 ? "Thinking…" : `Working · step ${event.step}`);
        break;
      case "tool_start":
        turn.addTool(event);
        break;
      case "tool_end":
        turn.finishTool(event);
        break;
      case "final":
        turn.finish(event.content);
        state.busy = false;
        setBusy(false);
        speak(event.content);
        refreshStatus();
        break;
      case "error":
        turn.fail(event.message || "Unknown error.");
        state.busy = false;
        setBusy(false);
        refreshStatus();
        break;
      default:
        break;
    }
  }

  function setBusy(busy, label = "Ava is working…") {
    state.busy = busy;
    $("#new-chat").disabled = busy;
    $(".composer-wrap").classList.toggle("busy", busy);
    $("#busy-hint").textContent = busy ? label : "";
    $("#input").disabled = busy;
    $("#attach-btn").disabled = busy;
    if (!busy) setTimeout(() => $("#input").focus(), 40);
    updateSendState();
  }

  function updateSendState() {
    const hasText = $("#input").value.trim().length > 0;
    $("#send-btn").disabled = state.busy || (!hasText && state.attachments.length === 0);
  }

  function autoGrow() {
    const input = $("#input");
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
  }

  async function sendMessage(rawText) {
    if (state.busy) return;
    let text = String(rawText || "").trim();
    if (!text && state.attachments.length === 0) return;
    if (text.startsWith("/")) {
      handleSlashCommand(text);
      return;
    }

    const attachments = state.attachments.slice();
    let payloadText = text;
    if (attachments.length) {
      const paths = attachments.map((file) => file.path).join("\n");
      const fallbackPrompt = isEnglish()
        ? "Please read these files and help me with my English."
        : `Please read these files and help me with my ${currentLanguage().native || currentLanguage().name}.`;
      payloadText = `[Attached files:\n${paths}]\n\n${text || fallbackPrompt}`;
    }
    const attachFallback = isEnglish()
      ? "Please read these files and help me with my English."
      : `Please read these files and help me with my ${currentLanguage().native || currentLanguage().name}.`;
    addUserMessage(text || attachFallback, attachments);
    $("#input").value = "";
    autoGrow();
    state.attachments = [];
    renderAttachments();
    setBusy(true, "Connecting to Ava…");

    const turn = createTurn();
    state.currentTurn = turn;
    turn.setTyping("Thinking…");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Ava-Token": TOKEN },
        body: JSON.stringify({ message: payloadText }),
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || `HTTP ${response.status}`);
      }
      if (!response.body) throw new Error("The server did not return a stream.");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let sawEnd = false;
      const processChunk = (chunk) => {
        for (const line of chunk.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const payload = line.slice(5).trim();
          if (!payload) continue;
          try {
            const event = JSON.parse(payload);
            if (event.type === "final" || event.type === "error") sawEnd = true;
            handleEvent(event, turn);
          } catch (error) { /* partial */ }
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let boundary;
        while ((boundary = buffer.indexOf("\n\n")) !== -1) {
          processChunk(buffer.slice(0, boundary));
          buffer = buffer.slice(boundary + 2);
        }
      }
      if (buffer.trim()) processChunk(buffer);
      if (!sawEnd && !turn.done) turn.fail("The connection ended without an answer.");
    } catch (error) {
      turn.fail(error.message || String(error));
      toast(error.message || "Connection error.", "error");
    } finally {
      if (state.busy) state.busy = false;
      setBusy(false);
      refreshStatus();
    }
  }

  function handleSlashCommand(text) {
    const command = text.trim().split(/\s+/)[0].toLowerCase();
    if (command === "/nueva" || command === "/new") return newConversation();
    if (command === "/speaking" || command === "/retos") return openView("speaking");
    if (command === "/progress" || command === "/progreso") return openView("progress");
    if (command === "/notebook" || command === "/cuaderno") return openView("memory");
    if (command === "/settings" || command === "/ajustes") return openView("settings");
    if (command === "/help" || command === "/ayuda") {
      toast("Coach, Speaking Lab, Progress, Notebook y Settings.", "info");
      return;
    }
    toast(`Unknown command: ${command}`, "warn");
  }

  async function loadHistory() {
    try {
      const data = await api("/api/history");
      const messages = data.messages || [];
      $("#messages").innerHTML = "";
      if (!messages.length) {
        updateEmptyVisibility();
        return;
      }
      for (const message of messages) {
        if (message.role === "user") addUserMessage(message.content);
        else addAssistantMessage(message.content, message.created_at);
      }
      updateEmptyVisibility();
      scrollToBottom(true);
    } catch (error) {
      toast(`Could not load history: ${error.message}`, "error");
    }
  }

  async function newConversation() {
    if (state.busy) {
      toast("Wait for Ava to finish the current answer.", "warn");
      return;
    }
    if ($("#messages").children.length && !window.confirm("Start a new conversation? The chat history will be cleared. Your notebook and progress stay.")) return;
    try {
      await api("/api/new", { method: "POST", body: "{}" });
      $("#messages").innerHTML = "";
      state.currentTurn = null;
      state.attachments = [];
      renderAttachments();
      updateEmptyVisibility();
      $("#chat-scroll").scrollTop = 0;
      $("#input").focus();
      toast("New conversation ready.", "success");
      refreshStatus();
    } catch (error) {
      toast(`Could not reset: ${error.message}`, "error");
    }
  }

  // ------------------------------------------------------------ attachments

  function renderAttachments() {
    const list = $("#attachment-list");
    list.innerHTML = "";
    for (const file of state.attachments) {
      const chip = document.createElement("span");
      chip.className = "attachment-chip";
      chip.innerHTML = `${icon("i-paperclip")}<span></span><button type="button" title="Remove">${icon("i-x")}</button>`;
      chip.querySelector("span").textContent = file.name;
      chip.querySelector("button").addEventListener("click", () => {
        state.attachments = state.attachments.filter((item) => item.path !== file.path);
        renderAttachments();
      });
      list.appendChild(chip);
    }
    updateSendState();
  }

  async function uploadFiles(files) {
    for (const file of Array.from(files)) {
      if (file.size > 40 * 1024 * 1024) {
        toast(`${file.name}: over the 40 MB limit.`, "warn");
        continue;
      }
      try {
        toast(`Uploading ${file.name}…`);
        const response = await fetch(`/api/upload?filename=${encodeURIComponent(file.name)}`, {
          method: "POST",
          headers: { "X-Ava-Token": TOKEN },
          body: file,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        state.attachments.push({ name: data.name || file.name, path: data.path, size: data.size });
        renderAttachments();
        toast(`${file.name} attached.`, "success");
      } catch (error) {
        toast(`Could not upload ${file.name}: ${error.message}`, "error");
      }
    }
  }

  // ------------------------------------------------------------ speaking lab

  async function loadChallenges(force = false) {
    if (state.challenges.length && !force) return;
    state.challengesLoading = true;
    state.challengesError = "";
    const requestId = (state.challengesRequest || 0) + 1;
    state.challengesRequest = requestId;
    renderChallenges();
    try {
      const data = await api("/api/speaking/challenges");
      if (state.challengesRequest !== requestId) return;
      state.challenges = data.challenges || [];
      state.categories = data.categories || [];
      if (data.language && typeof data.language === "object" && !state.language) {
        state.language = data.language;
      }
      renderCategories();
    } catch (error) {
      if (state.challengesRequest !== requestId) return;
      state.challengesError = error.message || "Error";
      toast(`Could not load challenges: ${error.message}`, "error");
    } finally {
      if (state.challengesRequest === requestId) {
        state.challengesLoading = false;
        renderChallenges();
      }
    }
  }

  function renderCategories() {
    const box = $("#category-filter");
    box.innerHTML = "";
    const all = document.createElement("button");
    all.dataset.category = "all";
    all.className = `chip${state.categoryFilter === "all" ? " active" : ""}`;
    all.textContent = isEnglish() ? "All" : "Todos";
    box.appendChild(all);
    for (const category of state.categories) {
      const button = document.createElement("button");
      button.dataset.category = category;
      button.className = `chip${state.categoryFilter === category ? " active" : ""}`;
      button.textContent = category;
      box.appendChild(button);
    }
    $$("button", box).forEach((button) => {
      button.addEventListener("click", () => {
        state.categoryFilter = button.dataset.category;
        $$("button", box).forEach((item) => item.classList.toggle("active", item === button));
        renderChallenges();
      });
    });
  }

  function challengeScore(challengeId) {
    const attempt = (state.progress?.attempts || []).find((item) => item.challenge_id === challengeId);
    if (!attempt) return null;
    const scores = attempt.scores || {};
    const values = Object.values(scores).filter((value) => Number(value) > 0);
    return values.length ? (values.reduce((a, b) => a + Number(b), 0) / values.length).toFixed(1) : null;
  }

  function renderChallenges() {
    const grid = $("#challenge-grid");
    const language = currentLanguage();
    if (state.challengesLoading) {
      grid.innerHTML = `<div class="empty-panel"><h3>Preparando retos en ${escapeHtml(language.native || language.name)}…</h3><p>La primera vez Ava genera los retos con IA y los guarda en caché.</p></div>`;
      return;
    }
    if (state.challengesError) {
      grid.innerHTML = `<div class="empty-panel"><h3>No se pudieron cargar los retos</h3><p>${escapeHtml(state.challengesError)}</p><button class="btn-ghost small" id="retry-challenges" type="button">Reintentar</button></div>`;
      const retry = $("#retry-challenges");
      if (retry) retry.addEventListener("click", () => loadChallenges(true));
      return;
    }
    if (!state.challenges.length) {
      grid.innerHTML = `<div class="empty-panel"><h3>Loading challenges…</h3></div>`;
      return;
    }
    grid.innerHTML = "";
    const filtered = state.challenges.filter((challenge) => {
      if (state.levelFilter !== "all" && challenge.level !== state.levelFilter) return false;
      if (state.categoryFilter !== "all" && challenge.category !== state.categoryFilter) return false;
      return true;
    });
    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-panel"><h3>No challenges with that filter</h3><p>Prueba con otro nivel o categoría.</p></div>`;
      return;
    }
    for (const challenge of filtered) {
      const score = challengeScore(challenge.id);
      const card = document.createElement("article");
      card.className = "challenge-card";
      card.innerHTML = `
        <div class="challenge-top">
          <span class="level-badge">${escapeHtml(challenge.level)}</span>
          <span class="category-badge">${escapeHtml(challenge.category)}</span>
          <span class="duration-badge">${icon("i-timer")}${challenge.seconds}s</span>
        </div>
        <h3></h3>
        <p class="challenge-prompt"></p>
        <div class="challenge-target">${icon("i-target")}<span></span></div>
        <div class="challenge-footer">
          <span class="challenge-score">${score ? `Last score ${score}/5` : "Not tried yet"}</span>
          <button class="btn-primary small start-challenge">${icon("i-play")} Start challenge</button>
        </div>`;
      card.querySelector("h3").textContent = challenge.title;
      card.querySelector(".challenge-prompt").textContent = challenge.prompt;
      card.querySelector(".challenge-target span").textContent = challenge.target;
      card.querySelector(".start-challenge").addEventListener("click", () => openSession(challenge));
      grid.appendChild(card);
    }
  }

  function setSpeakingStats(stats) {
    if (!stats) return;
    $("#lab-attempts").textContent = stats.total ?? 0;
    $("#lab-avg").textContent = scoreText(stats.average);
    $("#lab-streak").textContent = stats.streak ?? 0;
  }

  function openSession(challenge) {
    if (state.session?.recording || state.session?.finishing) stopRecording(true);
    clearLiveRecognition();
    state.session = {
      challenge,
      transcript: "",
      duration: 0,
      result: null,
      recording: false,
      finishing: false,
      mode: "",
      recognitionFinished: true,
      evaluating: false,
      startedAt: 0,
    };
    $("#speaking-session").classList.remove("hidden");
    $("#session-level").textContent = challenge.level;
    $("#session-category").textContent = challenge.category;
    $("#session-duration").textContent = `${challenge.seconds}s`;
    $("#session-title").textContent = challenge.title;
    $("#session-prompt").textContent = challenge.prompt;
    $("#session-task").textContent = challenge.task;
    $("#session-target").textContent = challenge.target;
    $("#transcript-input").value = "";
    $("#transcript-count").textContent = "0 words";
    $("#feedback-result").classList.add("hidden");
    $("#feedback-result").innerHTML = "";
    $("#record-status").textContent = challenge.tip || `Pulsa grabar y habla en ${currentLanguage().native || currentLanguage().name}.`;
    $("#record-status").classList.remove("recording");
    $("#record-btn").classList.remove("hidden");
    $("#record-stop").classList.add("hidden");
    $("#record-timer").textContent = "00:00";
    $("#evaluate-btn").disabled = true;
    setSessionRecording(false);
    $("#speaking-session").scrollIntoView({ behavior: "smooth", block: "start" });
    $("#transcript-input").focus();
  }

  function closeSession() {
    if (state.session?.recording || state.session?.finishing) stopRecording(true);
    clearLiveRecognition();
    state.session = null;
    $("#speaking-session").classList.add("hidden");
  }

  function setSessionRecording(recording) {
    if (state.session) state.session.recording = recording;
    $("#record-btn").classList.toggle("hidden", recording);
    $("#record-stop").classList.toggle("hidden", !recording);
    $("#record-timer").classList.toggle("live", recording);
    $("#record-status").classList.toggle("recording", recording);
  }

  function updateTranscriptCount() {
    const count = words($("#transcript-input").value);
    $("#transcript-count").textContent = `${count} word${count === 1 ? "" : "s"}`;
    $("#evaluate-btn").disabled = count < 3 || Boolean(state.session?.evaluating);
  }

  let liveRecognition = null;
  let liveRecognitionSession = null;
  let liveFinalText = "";
  let liveInterimText = "";
  let liveStopTimer = null;
  let liveRecognitionError = "";

  function browserSpeechAvailable() {
    return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  }

  function clearLiveRecognition() {
    if (liveStopTimer) {
      clearTimeout(liveStopTimer);
      liveStopTimer = null;
    }
    const recognition = liveRecognition;
    liveRecognition = null;
    liveRecognitionSession = null;
    liveFinalText = "";
    liveInterimText = "";
    liveRecognitionError = "";
    if (recognition) {
      try { recognition.abort(); } catch (error) { /* noop */ }
    }
  }

  function finishBrowserRecording(session) {
    if (!session || session !== state.session || session.recognitionFinished) return;
    session.recognitionFinished = true;
    session.recording = false;
    session.finishing = false;
    session.mode = "";
    if (liveStopTimer) {
      clearTimeout(liveStopTimer);
      liveStopTimer = null;
    }
    if (state.timer) {
      clearInterval(state.timer);
      state.timer = null;
    }
    setSessionRecording(false);
    const elapsed = session.startedAt
      ? Math.max(1, Math.round((Date.now() - session.startedAt) / 1000))
      : 0;
    const text = (liveFinalText || liveInterimText || $("#transcript-input").value || "").trim();
    session.duration = elapsed;
    session.transcript = text;
    $("#transcript-input").value = text;
    $("#transcript-count").textContent = `${words(text)} word${words(text) === 1 ? "" : "s"}`;
    $("#evaluate-btn").disabled = words(text) < 3;
    if (liveRecognitionError && !text) {
      $("#record-status").textContent = liveRecognitionError;
    } else if (text) {
      $("#record-status").textContent = `Dictado en ${elapsed}s. Revísalo y pide feedback.`;
      $("#transcript-input").focus();
    } else {
      $("#record-status").textContent = "No se transcribió nada. Intenta de nuevo o usa “Type instead”.";
    }
    liveRecognition = null;
    liveRecognitionSession = null;
    liveFinalText = "";
    liveInterimText = "";
  }

  function startBrowserRecording(session) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition;
    try {
      recognition = new Recognition();
    } catch (error) {
      $("#record-status").textContent = `No pude abrir el micrófono: ${error.message}. Usa “Type instead”.`;
      toast("No pude abrir el micrófono del navegador.", "error");
      return false;
    }
    session.mode = "browser";
    session.recognitionFinished = false;
    session.finishing = false;
    liveRecognition = recognition;
    liveRecognitionSession = session;
    liveFinalText = "";
    liveInterimText = "";
    liveRecognitionError = "";
    recognition.lang = speechLocale();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      if (state.session !== session) return;
      session.recording = true;
      session.startedAt = Date.now();
      setSessionRecording(true);
      $("#record-status").textContent = "Recording… speak clearly. Your browser will transcribe when you stop.";
      if (state.timer) clearInterval(state.timer);
      state.timer = setInterval(() => {
        if (state.session !== session) return;
        const seconds = Math.floor((Date.now() - session.startedAt) / 1000);
        $("#record-timer").textContent = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
        const limit = session.challenge.seconds + 15;
        if (seconds >= limit) {
          $("#record-status").textContent = "Time's up — finishing…";
          stopRecording();
        }
      }, 250);
    };

    recognition.onresult = (event) => {
      if (state.session !== session) return;
      let finalText = "";
      let interimText = "";
      for (let i = 0; i < event.results.length; i += 1) {
        const result = event.results[i];
        if (result.isFinal) finalText += result[0].transcript;
        else interimText += result[0].transcript;
      }
      liveFinalText = finalText;
      liveInterimText = interimText;
      const live = `${finalText} ${interimText}`.replace(/\s+/g, " ").trim();
      $("#transcript-input").value = live;
      $("#transcript-count").textContent = `${words(live)} word${words(live) === 1 ? "" : "s"}`;
      if (words(finalText) >= 3) $("#evaluate-btn").disabled = false;
    };

    recognition.onerror = (event) => {
      if (state.session !== session) return;
      const code = event.error || "unknown";
      const messages = {
        "not-allowed": "Permiso de micrófono denegado. Permite el micrófono en el navegador y vuelve a intentar.",
        "service-not-allowed": "El navegador bloqueó el dictado. Usa “Type instead”.",
        "audio-capture": "No encontré un micrófono en este dispositivo.",
        "network": "El dictado del navegador necesita conexión a Internet.",
        "no-speech": "No escuché nada. Sigue hablando o pulsa Stop.",
        "aborted": "",
      };
      const message = Object.prototype.hasOwnProperty.call(messages, code)
        ? messages[code]
        : `No pude usar el micrófono (${code}).`;
      if (code === "no-speech") {
        $("#record-status").textContent = message;
        return;
      }
      liveRecognitionError = message;
      if (message) {
        $("#record-status").textContent = message;
        toast(message, "error");
      }
      if (code !== "aborted") {
        setTimeout(() => finishBrowserRecording(session), 400);
      }
    };

    recognition.onend = () => {
      if (state.session !== session) return;
      finishBrowserRecording(session);
    };

    try {
      recognition.start();
      return true;
    } catch (error) {
      clearLiveRecognition();
      $("#record-status").textContent = `No pude empezar a grabar: ${error.message}. Usa “Type instead”.`;
      toast("No pude empezar a grabar con el micrófono.", "error");
      return false;
    }
  }

  async function startServerRecording(session) {
    session.mode = "server";
    $("#record-status").textContent = "Requesting microphone…";
    try {
      const data = await api("/api/speaking/start", { method: "POST", body: "{}" });
      if (!data.ok) throw new Error(data.message || "Could not start recording.");
      session.recording = true;
      session.startedAt = Date.now();
      setSessionRecording(true);
      $("#record-status").textContent = "Recording… speak clearly. Ava will transcribe when you stop.";
      if (state.timer) clearInterval(state.timer);
      state.timer = setInterval(() => {
        if (state.session !== session) return;
        const seconds = Math.floor((Date.now() - session.startedAt) / 1000);
        $("#record-timer").textContent = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
        const limit = session.challenge.seconds + 15;
        if (seconds >= limit) {
          $("#record-status").textContent = "Time's up — transcribing…";
          stopRecording();
        }
      }, 250);
    } catch (error) {
      $("#record-status").textContent = `No pude grabar: ${error.message} Usa “Type instead”.`;
      toast(`Recording error: ${error.message}`, "error");
    }
  }

  async function startRecording() {
    if (!state.session || state.session.recording || state.session.finishing) return;
    const session = state.session;
    liveRecognitionError = "";
    $("#transcript-input").value = "";
    $("#transcript-count").textContent = "0 words";
    $("#evaluate-btn").disabled = true;
    if (browserSpeechAvailable()) {
      startBrowserRecording(session);
      return;
    }
    if (state.status?.stt_available) {
      await startServerRecording(session);
      return;
    }
    $("#record-status").textContent = "Este navegador no permite dictado. Usa “Type instead”.";
    toast("Este navegador no soporta dictado por voz. Usa Type instead.", "warn");
  }

  async function stopRecording(cancel = false) {
    const session = state.session;
    if (!session) return;
    if (session.mode === "server") {
      if (!session.recording) return;
      session.recording = false;
      if (state.timer) {
        clearInterval(state.timer);
        state.timer = null;
      }
      setSessionRecording(false);
      if (cancel) {
        await api("/api/speaking/cancel", { method: "POST", body: "{}" }).catch(() => {});
        return;
      }
      $("#record-status").textContent = "Transcribing your answer…";
      try {
        const data = await api("/api/speaking/stop", { method: "POST", body: "{}" });
        if (state.session !== session) return;
        if (!data.ok) {
          $("#record-status").textContent = `${data.error || "Transcription failed."} Puedes escribir tu respuesta.`;
          $("#transcript-input").focus();
          toast(data.error || "Transcription failed.", "warn");
          return;
        }
        session.duration = data.duration || 0;
        session.transcript = data.transcript || "";
        $("#transcript-input").value = session.transcript;
        $("#transcript-count").textContent = `${words(data.transcript)} words`;
        $("#record-status").textContent = `Transcribed in ${Math.round(data.duration)}s. Edit it if you need, then get feedback.`;
        $("#evaluate-btn").disabled = words(data.transcript) < 3;
        $("#transcript-input").focus();
      } catch (error) {
        $("#record-status").textContent = `No pude transcribir: ${error.message}. Escribe tu respuesta.`;
        toast(`Transcription error: ${error.message}`, "error");
      }
      return;
    }

    if (!session.recording && !session.finishing) return;
    if (cancel) {
      session.finishing = true;
      session.recognitionFinished = true;
      clearLiveRecognition();
      session.recording = false;
      if (state.timer) {
        clearInterval(state.timer);
        state.timer = null;
      }
      setSessionRecording(false);
      return;
    }
    session.finishing = true;
    if (state.timer) {
      clearInterval(state.timer);
      state.timer = null;
    }
    setSessionRecording(false);
    $("#record-status").textContent = "Finishing transcription…";
    if (liveRecognition) {
      try { liveRecognition.stop(); } catch (error) { /* noop */ }
    }
    if (liveStopTimer) clearTimeout(liveStopTimer);
    liveStopTimer = setTimeout(() => finishBrowserRecording(session), 1800);
  }

  function renderFeedback(result) {
    const box = $("#feedback-result");
    box.classList.remove("hidden");
    const scores = result.scores || {};
    const scoreKeys = [
      ["task", "Task achievement"],
      ["fluency", "Fluency"],
      ["vocabulary", "Vocabulary"],
      ["grammar", "Grammar"],
    ];
    const bars = scoreKeys.map(([key, label]) => `
      <div class="feedback-skill">
        <span>${label}</span>
        <div class="bar"><i style="width:${((scores[key] || 0) / 5) * 100}%"></i></div>
        <strong>${scores[key] || "—"}</strong>
      </div>`).join("");

    const strengths = (result.strengths || []).map((item) => `<span class="strength-chip">${escapeHtml(item)}</span>`).join("");
    const corrections = (result.corrections || []).map((item) => `
      <div class="correction">
        <div class="correction-line"><span>You said</span><p>${escapeHtml(item.you || "—")}</p></div>
        <div class="correction-line better"><span>Better</span><p>${escapeHtml(item.better || "")}</p></div>
        ${item.why ? `<p class="correction-why">${escapeHtml(item.why)}</p>` : ""}
      </div>`).join("") || `<p class="muted">No major corrections this time. Nice control.</p>`;

    box.innerHTML = `
      <div class="feedback-head">
        <div class="score-orb"><strong>${result.overall ?? "—"}</strong><span>/5</span></div>
        <div class="feedback-title">
          <span class="level-badge">${escapeHtml(result.level || "")} · feedback</span>
          <h3>${escapeHtml(result.challenge_title || "")}</h3>
          <p class="coach-note">${escapeHtml(result.coach_note || "")}</p>
          <div class="strength-list">${strengths}</div>
        </div>
      </div>
      <div class="feedback-skills">${bars}</div>
      <div class="feedback-meta">
        <span>${result.words || 0} words</span>
        <span>${result.wpm || 0} wpm</span>
        <span>${result.duration || 0}s</span>
      </div>
      <div class="feedback-columns">
        <section>
          <h4>Quick fixes</h4>
          ${corrections}
        </section>
        <section>
          <div class="upgrade-card">
            <span class="upgrade-label">C1 UPGRADE</span>
            <p>${escapeHtml(result.upgrade || "Keep stretching your sentences.")}</p>
          </div>
          ${result.model_answer ? `<div class="model-answer"><div class="model-head"><h4>Model answer</h4><button class="btn-ghost small speak-model">${icon("i-volume")} Listen</button></div><p>${escapeHtml(result.model_answer)}</p></div>` : ""}
        </section>
      </div>
      <div class="feedback-next">
        <div><span class="eyebrow">KEEP GOING</span><p>${escapeHtml(result.next_question || "")}</p></div>
        <div class="feedback-actions">
          <button class="btn-ghost small" id="retry-challenge">Try again</button>
          <button class="btn-primary small" id="next-challenge">Next challenge ${icon("i-arrow-right")}</button>
        </div>
      </div>`;
    const modelButton = $(".speak-model", box);
    if (modelButton) modelButton.addEventListener("click", () => speak(result.model_answer, true));
    $("#retry-challenge").addEventListener("click", () => {
      if (!state.session) return;
      state.session.result = null;
      $("#feedback-result").classList.add("hidden");
      $("#transcript-input").value = "";
      $("#transcript-count").textContent = "0 words";
      $("#evaluate-btn").disabled = true;
      $("#transcript-input").focus();
      $("#speaking-session").scrollIntoView({ behavior: "smooth", block: "start" });
    });
    $("#next-challenge").addEventListener("click", () => {
      if (!state.session) return;
      const current = state.session.challenge;
      const list = state.challenges.filter((challenge) => {
        if (challenge.id === current.id) return false;
        if (state.levelFilter !== "all" && challenge.level !== state.levelFilter) return false;
        if (state.categoryFilter !== "all" && challenge.category !== state.categoryFilter) return false;
        return true;
      });
      const next = list[0] || current;
      openSession(next);
      renderChallenges();
    });
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function evaluateSession() {
    if (!state.session) return;
    const transcript = $("#transcript-input").value.trim();
    if (words(transcript) < 3) {
      toast("Escribe o graba al menos 3 palabras.", "warn");
      return;
    }
    state.session.evaluating = true;
    state.session.transcript = transcript;
    const button = $("#evaluate-btn");
    button.disabled = true;
    button.textContent = `Evaluating your ${currentLanguage().native || currentLanguage().name}…`;
    try {
      const data = await api("/api/speaking/evaluate", {
        method: "POST",
        body: JSON.stringify({
          challenge_id: state.session.challenge.id,
          transcript,
          duration: state.session.duration,
        }),
      });
      state.session.result = data.result;
      renderFeedback(data.result);
      setSpeakingStats(data.stats);
      if (state.status) state.status.speaking = data.stats;
      toast("Feedback ready. Check your quick fixes and C1 upgrade.", "success");
      speak(data.result.coach_note || "");
      loadProgress();
    } catch (error) {
      toast(`Evaluation failed: ${error.message}`, "error");
    } finally {
      state.session.evaluating = false;
      button.disabled = false;
      button.innerHTML = `${icon("i-spark")} Get CEFR feedback`;
      updateTranscriptCount();
    }
  }

  // ------------------------------------------------------------ progress

  async function loadProgress() {
    try {
      const data = await api("/api/speaking/stats");
      state.progress = data;
      const stats = data.stats || {};
      setSpeakingStats(stats);
      $("#progress-total").textContent = stats.total ?? 0;
      $("#progress-average").innerHTML = `${scoreText(stats.average)}<em>/5</em>`;
      $("#progress-streak").textContent = stats.streak ?? 0;
      $("#progress-minutes").innerHTML = `${Math.round(stats.minutes || 0)}<em>m</em>`;
      $("#progress-best").textContent = `best ${scoreText(stats.best)}`;
      $("#level-b2").textContent = stats.by_level?.B2 ?? 0;
      $("#level-c1").textContent = stats.by_level?.C1 ?? 0;
      const skills = stats.skills || {};
      for (const key of ["task", "fluency", "vocabulary", "grammar"]) {
        $(`#skill-${key}`).textContent = scoreText(skills[key]);
        $(`#bar-${key}`).style.width = `${((skills[key] || 0) / 5) * 100}%`;
      }

      const list = $("#progress-attempts");
      list.innerHTML = "";
      const attempts = data.attempts || [];
      $("#progress-empty").classList.toggle("hidden", attempts.length > 0);
      for (const attempt of attempts) {
        const scores = attempt.scores || {};
        const values = Object.values(scores).filter((value) => Number(value) > 0);
        const overall = values.length ? (values.reduce((a, b) => a + Number(b), 0) / values.length).toFixed(1) : "—";
        const row = document.createElement("div");
        row.className = "attempt-row";
        row.innerHTML = `
          <div><span class="level-badge">${escapeHtml(attempt.level)}</span><strong></strong><small></small></div>
          <span class="attempt-score">${overall}<em>/5</em></span>`;
        row.querySelector("strong").textContent = attempt.challenge_title;
        row.querySelector("small").textContent = `${formatDate(attempt.created_at, true)} · ${attempt.words || 0} words`;
        list.appendChild(row);
      }
      if (state.challenges.length) renderChallenges();
    } catch (error) {
      toast(`Could not load progress: ${error.message}`, "error");
    }
  }

  // ------------------------------------------------------------ notebook

  async function loadMemory() {
    try {
      const query = encodeURIComponent(state.memoryQuery.trim());
      const data = await api(`/api/memory?q=${query}`);
      renderMemory(data.memories || []);
    } catch (error) {
      toast(`Could not load the notebook: ${error.message}`, "error");
    }
  }

  function renderMemory(memories) {
    const list = $("#memory-list");
    list.innerHTML = "";
    const count = memories.length;
    $("#memory-count").textContent = `${count} entr${count === 1 ? "y" : "ies"}`;
    $("#memory-empty").classList.toggle("hidden", count > 0);
    for (const memory of memories) {
      const card = document.createElement("article");
      card.className = "memory-card";
      card.innerHTML = `
        <div class="memory-key">${icon("i-book")}<span></span></div>
        <div class="memory-value"></div>
        <div class="memory-foot">
          <span class="memory-date"></span>
          <div class="memory-actions"><button class="mini-icon-btn" type="button" title="Delete">${icon("i-trash")}</button></div>
        </div>`;
      card.querySelector(".memory-key span").textContent = memory.key;
      card.querySelector(".memory-value").textContent = memory.value;
      card.querySelector(".memory-date").textContent = formatDate(memory.updated_at, true);
      card.querySelector(".mini-icon-btn").addEventListener("click", async () => {
        if (!window.confirm(`Delete "${memory.key}" from your notebook?`)) return;
        try {
          await api(`/api/memory?key=${encodeURIComponent(memory.key)}`, { method: "DELETE" });
          toast("Entry deleted.", "success");
          loadMemory();
          refreshStatus();
        } catch (error) {
          toast(`Could not delete: ${error.message}`, "error");
        }
      });
      list.appendChild(card);
    }
  }

  async function submitMemory(event) {
    event.preventDefault();
    const key = $("#memory-key").value.trim();
    const value = $("#memory-value").value.trim();
    if (!key || !value) return;
    try {
      await api("/api/memory", { method: "POST", body: JSON.stringify({ key, value }) });
      $("#memory-form").classList.add("hidden");
      $("#memory-key").value = "";
      $("#memory-value").value = "";
      toast("Saved to your notebook.", "success");
      loadMemory();
      refreshStatus();
    } catch (error) {
      toast(`Could not save: ${error.message}`, "error");
    }
  }

  // ------------------------------------------------------------ settings / profile

  async function ensureModelsLoaded() {
    if (state.modelsLoaded) return;
    const select = $("#model-select");
    select.innerHTML = `<option value="">Cargando modelos…</option>`;
    try {
      const data = await api("/api/models");
      state.models = data.models || [];
      state.modelsLoaded = true;
      const current = data.current || state.status?.model;
      select.innerHTML = "";
      if (current && !state.models.includes(current)) state.models.unshift(current);
      for (const model of state.models) {
        const option = document.createElement("option");
        option.value = model;
        option.textContent = model;
        select.appendChild(option);
      }
      select.value = current;
      $("#model-hint").textContent = `Activo: ${current} · ${state.status?.fallbacks?.length || 0} fallbacks`;
    } catch (error) {
      state.modelsLoaded = true;
      const fallback = [state.status?.model, ...(state.status?.fallbacks || [])].filter(Boolean);
      select.innerHTML = "";
      for (const model of fallback) {
        const option = document.createElement("option");
        option.value = model;
        option.textContent = model;
        select.appendChild(option);
      }
      select.value = state.status?.model || "";
      $("#model-hint").textContent = `No pude listar modelos (${error.message}). Mostrando los conocidos.`;
    }
  }

  async function changeModel() {
    const select = $("#model-select");
    const model = select.value;
    if (!model) return;
    const previous = state.status?.model;
    try {
      const data = await api("/api/model", { method: "POST", body: JSON.stringify({ model }) });
      if (state.status) state.status.model = data.model;
      $("#model-hint").textContent = `Activo: ${data.model}`;
      toast(`Model changed to ${data.model.split("/").pop()}.`, "success");
      refreshStatus();
    } catch (error) {
      select.value = previous || "";
      toast(`Could not change model: ${error.message}`, "error");
    }
  }

  async function saveProfile() {
    const level = $("#profile-level").value;
    const goal = $("#profile-goal").value.trim();
    const interests = $("#profile-interests").value.trim();
    $("#profile-status").textContent = "Saving…";
    try {
      const data = await api("/api/profile", {
        method: "POST",
        body: JSON.stringify({ level, goal, interests }),
      });
      state.profile = data;
      state.profileDirty = false;
      $("#profile-status").textContent = "Saved. Ava will use this in your next lesson.";
      toast("Learner profile saved.", "success");
      refreshStatus();
    } catch (error) {
      $("#profile-status").textContent = `Error: ${error.message}`;
      toast(`Could not save profile: ${error.message}`, "error");
    }
  }

  // ------------------------------------------------------------ language picker

  function languageChoiceButton(item, className) {
    const current = currentLanguage();
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.dataset.languageId = item.id;
    if (item.id === current.id) button.classList.add("active");
    const native = document.createElement("strong");
    native.textContent = item.native || item.name || item.id;
    button.appendChild(native);
    if (className === "language-result") {
      const extra = document.createElement("span");
      const names = [item.name, item.es].filter((value, index, list) => value && value !== native.textContent && list.indexOf(value) === index);
      extra.textContent = names.join(" · ") || item.code || item.id;
      button.appendChild(extra);
      const code = document.createElement("small");
      code.textContent = `${item.code || item.id}${item.voice ? " · voz IA" : ""}`;
      button.appendChild(code);
    }
    button.addEventListener("click", () => selectLanguage(item));
    return button;
  }

  function renderLanguageChoices(container, items, className) {
    if (!container) return;
    container.innerHTML = "";
    for (const item of items) {
      state.languageMap.set(item.id, item);
      container.appendChild(languageChoiceButton(item, className));
    }
  }

  async function loadLanguages(query = "") {
    const results = $("#language-results");
    const popular = $("#language-popular");
    const label = $("#language-results-label");
    const requestId = (state.languageRequest || 0) + 1;
    state.languageRequest = requestId;
    if (results) results.innerHTML = `<p class="language-empty">Buscando…</p>`;
    try {
      const data = await api(`/api/languages?q=${encodeURIComponent(query)}`);
      if (state.languageRequest !== requestId) return;
      const current = currentLanguage();
      const popularItems = data.popular || [];
      const resultItems = data.results || [];
      for (const item of [...popularItems, ...resultItems]) state.languageMap.set(item.id, item);
      renderLanguageChoices(popular, popularItems, "language-chip");
      if (label) {
        label.textContent = query
          ? `RESULTADOS · RESULTS (${resultItems.length})`
          : "BUSCAR · SEARCH";
      }
      if (!results) return;
      if (!query) {
        const count = Number(data.count || 0);
        results.innerHTML = `<p class="language-empty">Escribe arriba para buscar entre ${count ? count.toLocaleString("es-ES") : "miles de"} idiomas, o toca uno de los populares. Idioma activo: <strong>${escapeHtml(languageTitle(current))}</strong>.</p>`;
      } else if (!resultItems.length) {
        results.innerHTML = `<p class="language-empty">No encontré ese idioma. Prueba con su nombre en inglés, español o su código ISO (por ejemplo: bel, ru, be).</p>`;
      } else {
        renderLanguageChoices(results, resultItems, "language-result");
      }
    } catch (error) {
      if (state.languageRequest !== requestId) return;
      if (results) results.innerHTML = `<p class="language-empty">No se pudo buscar: ${escapeHtml(error.message)}</p>`;
    }
  }

  function openLanguageModal() {
    const modal = $("#language-modal");
    if (!modal) return;
    modal.classList.remove("hidden");
    updateLanguageUI(state.status);
    const input = $("#language-search");
    if (input) input.value = "";
    loadLanguages("");
    setTimeout(() => { if (input) input.focus(); }, 60);
  }

  function closeLanguageModal() {
    const modal = $("#language-modal");
    if (modal) modal.classList.add("hidden");
  }

  async function selectLanguage(language) {
    if (!language || state.languageBusy) return;
    const id = language.id || language.code;
    if (!id) return;
    const current = currentLanguage();
    if (id === current.id) {
      closeLanguageModal();
      return;
    }
    state.languageBusy = true;
    try {
      const data = await api("/api/language", {
        method: "POST",
        body: JSON.stringify({ id }),
      });
      state.language = data.language || language;
      if (state.status) state.status.language = state.language;
      state.learn = null;
      state.learnLoading = false;
      state.learnRequest += 1;
      state.challenges = [];
      state.categories = [];
      state.challengesError = "";
      state.challengesLoading = false;
      state.challengesRequest += 1;
      state.progress = null;
      state.placementQuestions = null;
      state.placementIndex = 0;
      state.placementAnswers = [];
      state.placementSelection = null;
      state.placementBusy = false;
      state.session = null;
      state.lesson = null;
      state.lessonRequest += 1;
      state.lessonLoading = false;
      $("#speaking-session")?.classList.add("hidden");
      closeLanguageModal();
      updateLanguageUI(state.status);
      updateGreeting();
      const active = state.language;
      toast(`Idioma activo: ${languageTitle(active)}. Práctica 100% en ${active.native || active.name}.`, "success");
      await refreshStatus();
      if (state.view === "learn" || !state.view) await loadLearn(true);
      else if (state.view === "speaking") {
        await loadChallenges(true);
        loadProgress();
      }
    } catch (error) {
      toast(`No se pudo cambiar el idioma: ${error.message}`, "error");
    } finally {
      state.languageBusy = false;
    }
  }

  // ------------------------------------------------------------ voice

  function updateVoiceUI() {
    const button = $("#voice-toggle");
    button.classList.toggle("active", state.voice);
    button.querySelector("use").setAttribute("href", state.voice ? "#i-volume" : "#i-volume-off");
    button.title = state.voice ? "Disable voice" : "Enable voice";
    $("#voice-switch").setAttribute("aria-checked", String(state.voice));
  }

  function setVoice(enabled) {
    state.voice = Boolean(enabled);
    localStorage.setItem("ava.voice", state.voice ? "1" : "0");
    updateVoiceUI();
    if (!state.voice) stopAudio();
    if (state.voice) speak("Voice enabled. Let's practise.", true);
    else toast("Voice disabled.");
  }

  function stripForSpeech(text) {
    return String(text || "")
      .replace(/```[\s\S]*?```/g, " code block on screen. ")
      .replace(/`([^`]*)`/g, "$1")
      .replace(/https?:\/\/\S+/g, " link ")
      .replace(/[*_#>|~]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 900);
  }

  let currentAudio = null;
  let audioRequest = 0;

  function stopAudio() {
    if (currentAudio) {
      try { currentAudio.pause(); } catch (error) { /* noop */ }
      currentAudio = null;
    }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    document.body.classList.remove("speaking");
  }

  async function speak(text, force = false) {
    if (!force && !state.voice) return;
    const clean = stripForSpeech(text);
    if (!clean) return;
    stopAudio();
    document.body.classList.add("speaking");
    const requestId = ++audioRequest;
    const language = currentLanguage();
    try {
      const response = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Ava-Token": TOKEN },
        body: JSON.stringify({ text: clean, language: language.id || language.code }),
      });
      if (!response.ok) throw new Error(`TTS ${response.status}`);
      const blob = await response.blob();
      if (requestId !== audioRequest) return;
      if (!blob.size) throw new Error("TTS vacío");
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      currentAudio = audio;
      const cleanup = () => {
        URL.revokeObjectURL(url);
        if (currentAudio === audio) currentAudio = null;
        document.body.classList.remove("speaking");
      };
      audio.onended = cleanup;
      audio.onerror = cleanup;
      await audio.play();
    } catch (error) {
      if (requestId !== audioRequest) return;
      document.body.classList.remove("speaking");
      browserSpeak(clean);
    }
  }

  function browserSpeak(clean) {
    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(clean);
      const locale = speechLocale();
      utterance.lang = locale;
      utterance.rate = 1.02;
      utterance.pitch = 1;
      const voices = window.speechSynthesis.getVoices();
      const target = String(locale).toLowerCase();
      const prefix = target.split("-")[0];
      const match = voices.find((voice) => String(voice.lang || "").toLowerCase() === target) ||
        voices.find((voice) => String(voice.lang || "").toLowerCase().startsWith(`${prefix}-`) || String(voice.lang || "").toLowerCase() === prefix);
      if (match) utterance.voice = match;
      utterance.onstart = () => document.body.classList.add("speaking");
      utterance.onend = () => document.body.classList.remove("speaking");
      utterance.onerror = () => document.body.classList.remove("speaking");
      window.speechSynthesis.speak(utterance);
    } catch (error) { /* no voice */ }
  }

  function initMic() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const button = $("#mic-btn");
    if (!Recognition) {
      button.title = "Dictation is not available in this browser";
      button.style.opacity = "0.4";
      return;
    }
    let recognition = null;
    let listening = false;
    button.addEventListener("click", () => {
      if (listening && recognition) {
        recognition.stop();
        return;
      }
      try {
        recognition = new Recognition();
        recognition.lang = speechLocale();
        recognition.interimResults = true;
        recognition.continuous = false;
        recognition.onstart = () => {
          listening = true;
          button.classList.add("active");
          toast(`Listening in ${currentLanguage().native || currentLanguage().name}…`);
        };
        recognition.onresult = (event) => {
          let transcript = "";
          for (let i = event.resultIndex; i < event.results.length; i += 1) {
            transcript += event.results[i][0].transcript;
          }
          $("#input").value = transcript;
          autoGrow();
          updateSendState();
        };
        recognition.onerror = (event) => {
          if (event.error !== "no-speech" && event.error !== "aborted") toast(`Dictation: ${event.error}`, "warn");
        };
        recognition.onend = () => {
          listening = false;
          button.classList.remove("active");
          $("#input").focus();
        };
        recognition.start();
      } catch (error) {
        toast(`Could not start dictation: ${error.message}`, "error");
      }
    });
  }


  // ------------------------------------------------------------ learn / path

  function setText(selector, value) {
    const el = $(selector);
    if (el) el.textContent = value;
  }

  function allLessons() {
    if (!state.learn) return [];
    return state.learn.units.flatMap((unit) =>
      unit.lessons.map((lesson) => ({ ...lesson, unit }))
    );
  }

  async function loadLearn(force = false) {
    if (state.learn && !force) {
      renderLearn();
      return;
    }
    state.learnLoading = true;
    const requestId = (state.learnRequest || 0) + 1;
    state.learnRequest = requestId;
    const lang = currentLanguage();
    const container = $("#path-units");
    if (container) {
      container.innerHTML = `<div class="empty-panel"><h3>Creando tu ruta en ${escapeHtml(lang.native || lang.name)}…</h3><p>La primera vez Ava prepara las unidades, lecciones y frases con IA y las guarda en caché.</p></div>`;
    }
    try {
      const data = await api("/api/learn");
      if (state.learnRequest !== requestId) return;
      state.learn = data;
      state.learnLoading = false;
      syncLearningStats(data.stats);
      renderLearn();
    } catch (error) {
      if (state.learnRequest !== requestId) return;
      state.learnLoading = false;
      toast(`Could not load your path: ${error.message}`, "error");
      if (state.learn) {
        renderLearn();
      } else if (container) {
        container.innerHTML = `<div class="empty-panel"><h3>No se pudo crear tu ruta</h3><p>${escapeHtml(error.message)}</p><button class="btn-ghost small" id="retry-learn" type="button">Reintentar</button></div>`;
        const retry = $("#retry-learn");
        if (retry) retry.addEventListener("click", () => loadLearn(true));
      }
    }
  }

  function renderLearn() {
    if (!state.learn) return;
    const data = state.learn;
    syncLearningStats(data.stats);
    updateGreeting();

    const daily = data.daily_phrase || {};
    setText("#daily-phrase", daily.phrase || "I'm swamped.");
    setText("#daily-meaning", daily.meaning || "I'm extremely busy.");
    setText("#daily-example", daily.example || "Can we talk later? I'm swamped right now.");

    const lessons = allLessons();
    const completedCount = lessons.filter((lesson) => lesson.completed).length;
    setText("#path-progress", `${completedCount} / ${lessons.length} sessions`);
    const active = lessons.find((lesson) => !lesson.completed && !lesson.locked) || null;

    const container = $("#path-units");
    container.innerHTML = "";
    for (const unit of data.units) {
      const unitDone = unit.lessons.filter((lesson) => lesson.completed).length;
      const isCurrent = Boolean(active && active.unit.id === unit.id);
      const allDone = unitDone === unit.lessons.length;
      const chapter = document.createElement("article");
      chapter.className = `chapter-card${isCurrent ? " current" : ""}${allDone ? " complete" : ""}`;
      chapter.style.setProperty("--accent", unit.color);
      chapter.innerHTML = `
        <div class="chapter-head">
          <div class="chapter-labels">
            <span class="chapter-kicker">CHAPTER ${String(unit.number).padStart(2, "0")}</span>
            <span class="chapter-state">${allDone ? "COMPLETE" : isCurrent ? "CURRENT" : unitDone ? "IN PROGRESS" : "LOCKED"}</span>
          </div>
          <span class="chapter-count">${unitDone}/${unit.lessons.length}</span>
        </div>
        <h3></h3>
        <p class="chapter-sub"></p>
        <div class="chapter-meter"><i></i></div>
        <div class="session-list"></div>`;
      chapter.querySelector("h3").textContent = unit.title;
      chapter.querySelector(".chapter-sub").textContent = unit.subtitle;
      chapter.querySelector(".chapter-meter i").style.width = `${(unitDone / unit.lessons.length) * 100}%`;

      const list = chapter.querySelector(".session-list");
      unit.lessons.forEach((lesson, index) => {
        const status = lesson.completed ? "completed" : lesson.locked ? "locked" : lesson.id === active?.id ? "current" : "available";
        const row = document.createElement("button");
        row.type = "button";
        row.className = `session-row ${status}`;
        row.disabled = lesson.locked;
        const mark = lesson.completed
          ? '<span class="session-mark done">✓</span>'
          : lesson.locked
            ? '<span class="session-mark">⌁</span>'
            : '<span class="session-mark arrow">→</span>';
        row.innerHTML = `
          <span class="session-index">${String(index + 1).padStart(2, "0")}</span>
          <span class="session-copy"><strong></strong><small></small></span>
          ${mark}`;
        row.querySelector("strong").textContent = lesson.title;
        const small = row.querySelector("small");
        if (lesson.locked) small.textContent = "Locked";
        else if (lesson.completed) small.textContent = `Review${lesson.best ? ` · ${lesson.best}% best` : ""}`;
        else if (status === "current") small.textContent = "Start this session";
        else small.textContent = `${lesson.xp || 18} XP · ${lesson.subtitle}`;
        if (!lesson.locked) row.addEventListener("click", () => startLesson(lesson, unit));
        list.appendChild(row);
      });
      container.appendChild(chapter);
    }
  }

  function continueLearning() {
    if (!state.learn) {
      loadLearn();
      return;
    }
    const next = allLessons().find((lesson) => !lesson.completed && !lesson.locked);
    if (!next) {
      toast("You finished the whole path! Keep it alive with a speaking challenge.", "success");
      openView("speaking");
      return;
    }
    startLesson(next, next.unit);
  }

  function openLesson(lesson, unit) {
    state.lessonLoading = false;
    state.lesson = {
      lesson,
      unit,
      index: 0,
      correct: 0,
      selection: null,
      built: [],
      answered: false,
      done: false,
      saving: false,
    };
    $("#lesson-overlay").classList.remove("hidden");
    document.body.classList.add("lesson-open");
    renderExercise();
  }

  async function startLesson(lesson, unit) {
    if (lesson.locked) {
      toast("Complete the previous lesson first.", "warn");
      return;
    }
    if (Array.isArray(lesson.exercises) && lesson.exercises.length) {
      openLesson(lesson, unit);
      return;
    }
    const requestId = (state.lessonRequest || 0) + 1;
    state.lessonRequest = requestId;
    state.lessonLoading = true;
    state.lesson = null;
    const lang = currentLanguage();
    $("#lesson-overlay").classList.remove("hidden");
    document.body.classList.add("lesson-open");
    $("#lesson-question").classList.add("hidden");
    $("#lesson-context").classList.add("hidden");
    $(".lesson-main").classList.remove("is-complete");
    $("#lesson-feedback").className = "lesson-feedback hidden";
    $("#lesson-feedback").innerHTML = "";
    setText("#lesson-unit", `CHAPTER ${String(unit.number).padStart(2, "0")} · ${unit.title}`);
    setText("#lesson-counter", "…");
    $("#lesson-progress-bar").style.width = "0%";
    $(".lesson-footer").classList.add("hidden");
    $("#lesson-body").innerHTML = `<div class="empty-panel lesson-loading"><h3>Preparando la sesión en ${escapeHtml(lang.native || lang.name)}…</h3><p>Creando 4 ejercicios 100% en ${escapeHtml(lang.native || lang.name)}. Solo la primera vez tarda unos segundos.</p></div>`;
    try {
      const data = await api(`/api/lesson?lesson_id=${encodeURIComponent(lesson.id)}`);
      if (state.lessonRequest !== requestId) return;
      const full = data.lesson;
      if (!full || !Array.isArray(full.exercises) || !full.exercises.length) {
        throw new Error("La sesión no trajo ejercicios.");
      }
      if (state.learn?.units) {
        state.learn = {
          ...state.learn,
          units: state.learn.units.map((item) => ({
            ...item,
            lessons: item.lessons.map((entry) => (entry.id === full.id ? { ...entry, ...full } : entry)),
          })),
        };
      }
      openLesson(full, unit);
    } catch (error) {
      if (state.lessonRequest !== requestId) return;
      state.lessonLoading = false;
      state.lesson = null;
      $("#lesson-check").classList.add("hidden");
      $("#lesson-continue").classList.add("hidden");
      $("#lesson-question").classList.add("hidden");
      $("#lesson-context").classList.add("hidden");
      $("#lesson-body").innerHTML = `<div class="empty-panel"><h3>No se pudo preparar la sesión</h3><p>${escapeHtml(error.message)}</p></div>`;
      toast(`Could not load the lesson: ${error.message}`, "error");
    }
  }

  function currentExercise() {
    return state.lesson.lesson.exercises[state.lesson.index];
  }

  function renderExercise() {
    const lesson = state.lesson;
    const exercise = currentExercise();
    const total = lesson.lesson.exercises.length;
    const number = lesson.index + 1;

    $("#lesson-question").classList.remove("hidden");
    $("#lesson-context").classList.remove("hidden");
    $(".lesson-main").classList.remove("is-complete");
    const lang = currentLanguage();
    const fallbackPrompt = isEnglish()
      ? (exercise.type === "order" ? "Build the most natural sentence." : exercise.prompt || "")
      : (exercise.type === "order" ? "Ordena las palabras para formar la frase más natural." : exercise.prompt || "");
    setText("#lesson-unit", `CHAPTER ${String(lesson.unit.number).padStart(2, "0")} · ${lesson.unit.title}`);
    setText("#lesson-question", exercise.prompt || fallbackPrompt);
    setText("#lesson-counter", `${number} / ${total}`);
    $("#lesson-progress-bar").style.width = `${((number - 1) / total) * 100}%`;
    $("#lesson-feedback").className = "lesson-feedback hidden";
    $("#lesson-feedback").innerHTML = "";
    $(".lesson-footer").classList.remove("hidden");
    $("#lesson-check").classList.remove("hidden");
    $("#lesson-check").disabled = true;
    $("#lesson-continue").classList.add("hidden");

    const body = $("#lesson-body");
    body.innerHTML = "";
    $("#lesson-context").textContent = isEnglish()
      ? "Notice what makes it sound natural in real life."
      : `Practica ${lang.native || lang.name} real, no de libro. Fíjate en lo que suena natural.`;

    if (exercise.type === "choice" || exercise.type === "fill" || exercise.type === "listen") {
      if (exercise.type === "fill") {
        const sentence = document.createElement("div");
        sentence.className = "fill-sentence";
        sentence.id = "fill-sentence";
        const parts = exercise.sentence.split("___");
        sentence.appendChild(document.createTextNode(parts[0] || ""));
        const blank = document.createElement("span");
        blank.className = "blank";
        blank.textContent = "___";
        sentence.appendChild(blank);
        sentence.appendChild(document.createTextNode(parts[1] || ""));
        body.appendChild(sentence);
      }

      if (exercise.type === "listen") {
        const box = document.createElement("div");
        box.className = "listen-box";
        const listenCopy = isEnglish()
          ? "Tap to hear the phrase. Listen once, then choose the meaning."
          : "Toca para escuchar la frase. Escucha una vez y elige el significado.";
        const listenReveal = isEnglish()
          ? "Show text (only if you can't listen)"
          : "Mostrar texto (solo si no puedes escuchar)";
        box.innerHTML = `
          <button class="listen-btn" id="listen-play" type="button">${icon("i-volume")}</button>
          <div class="listen-copy">
            <span id="listen-copy-text">${escapeHtml(listenCopy)}</span>
            <small><button class="listen-reveal" id="listen-reveal" type="button">${escapeHtml(listenReveal)}</button></small>
          </div>`;
        body.appendChild(box);
        $("#listen-play").addEventListener("click", () => speak(exercise.phrase, true));
        $("#listen-reveal").addEventListener("click", () => {
          $("#listen-copy-text").textContent = exercise.phrase;
          $("#listen-reveal").classList.add("hidden");
        });
      }

      const list = document.createElement("div");
      list.className = "option-list";
      exercise.options.forEach((option, index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "option";
        button.dataset.index = index;
        button.textContent = option;
        button.addEventListener("click", () => selectOption(index));
        list.appendChild(button);
      });
      body.appendChild(list);
    } else if (exercise.type === "order") {
      body.innerHTML = `
        <div class="answer-area" id="answer-area"></div>
        <div class="word-bank" id="word-bank"></div>`;
      renderOrderState();
    }

    $("#lesson-check").onclick = checkExercise;
    $("#lesson-continue").onclick = continueLesson;
  }

  function selectOption(index) {
    const lesson = state.lesson;
    if (!lesson || lesson.answered) return;
    lesson.selection = index;
    $$(".option", $("#lesson-body")).forEach((option) => {
      option.classList.toggle("selected", Number(option.dataset.index) === index);
    });
    if (currentExercise().type === "fill") {
      const blank = $("#fill-sentence .blank");
      if (blank) blank.textContent = currentExercise().options[index];
    }
    $("#lesson-check").disabled = false;
  }

  function renderOrderState() {
    const lesson = state.lesson;
    const exercise = currentExercise();
    const answerArea = $("#answer-area");
    const bank = $("#word-bank");
    if (!answerArea || !bank) return;
    answerArea.innerHTML = "";
    bank.innerHTML = "";
    if (!lesson.built.length) {
      const hint = document.createElement("span");
      hint.className = "muted";
      hint.textContent = isEnglish()
        ? "Tap the words below in the right order."
        : "Toca las palabras en el orden correcto.";
      answerArea.appendChild(hint);
    }
    exercise.words.forEach((word, index) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "word-chip";
      chip.textContent = word;
      chip.dataset.index = index;
      if (lesson.built.includes(index)) {
        chip.classList.add("used");
        bank.appendChild(chip);
        const answerChip = document.createElement("button");
        answerChip.type = "button";
        answerChip.className = "word-chip";
        answerChip.textContent = word;
        answerChip.addEventListener("click", () => {
          lesson.built = lesson.built.filter((item) => item !== index);
          renderOrderState();
          updateLessonCheck();
        });
        answerArea.appendChild(answerChip);
      } else {
        chip.addEventListener("click", () => {
          if (lesson.answered) return;
          lesson.built.push(index);
          renderOrderState();
          updateLessonCheck();
        });
        bank.appendChild(chip);
      }
    });
    updateLessonCheck();
  }

  function updateLessonCheck() {
    const lesson = state.lesson;
    if (!lesson || lesson.answered) return;
    const exercise = currentExercise();
    const ready = exercise.type === "order"
      ? lesson.built.length === exercise.words.length
      : lesson.selection !== null;
    $("#lesson-check").disabled = !ready;
  }

  function correctAnswerText(exercise) {
    if (exercise.type === "order") return exercise.answer;
    if (exercise.type === "listen") return `${exercise.phrase} — ${exercise.options[exercise.answer]}`;
    return exercise.options[exercise.answer];
  }

  function checkExercise() {
    const lesson = state.lesson;
    if (!lesson || lesson.answered) return;
    const exercise = currentExercise();
    const isCorrect = exercise.type === "order"
      ? lesson.built.map((index) => exercise.words[index]).join(" ") === exercise.answer
      : lesson.selection === exercise.answer;

    lesson.answered = true;
    if (isCorrect) lesson.correct += 1;

    if (exercise.type === "order") {
      const area = $("#answer-area");
      if (area) area.classList.add(isCorrect ? "correct" : "wrong");
    } else {
      $$(".option", $("#lesson-body")).forEach((option) => {
        const index = Number(option.dataset.index);
        option.disabled = true;
        if (index === exercise.answer) option.classList.add("correct");
        if (!isCorrect && index === lesson.selection) option.classList.add("wrong");
      });
    }

    const feedback = $("#lesson-feedback");
    feedback.className = `lesson-feedback ${isCorrect ? "good" : "bad"}`;
    const rightAnswer = correctAnswerText(exercise);
    const rightPunctuation = /[.!?]$/.test(rightAnswer) ? "" : ".";
    feedback.innerHTML = isCorrect
      ? (isEnglish()
        ? `<strong>Nice!</strong> ${escapeHtml(exercise.explanation)}`
        : `<strong>¡Bien!</strong> ${escapeHtml(exercise.explanation)}`)
      : (isEnglish()
        ? `<strong>Not quite.</strong> The natural answer is <strong>${escapeHtml(rightAnswer)}</strong>${rightPunctuation} ${escapeHtml(exercise.explanation)}`
        : `<strong>Casi.</strong> La respuesta natural es <strong>${escapeHtml(rightAnswer)}</strong>${rightPunctuation} ${escapeHtml(exercise.explanation)}`);
    $("#lesson-progress-bar").style.width = `${((lesson.index + 1) / lesson.lesson.exercises.length) * 100}%`;
    $("#lesson-check").classList.add("hidden");
    const next = $("#lesson-continue");
    next.classList.remove("hidden");
    next.textContent = lesson.index + 1 >= lesson.lesson.exercises.length ? "See results" : "Continue";
  }

  async function continueLesson() {
    const lesson = state.lesson;
    if (!lesson) return;
    if (lesson.done) {
      closeLesson();
      return;
    }
    if (!lesson.answered) return;
    if (lesson.index + 1 >= lesson.lesson.exercises.length) {
      await finishLesson();
      return;
    }
    lesson.index += 1;
    lesson.selection = null;
    lesson.built = [];
    lesson.answered = false;
    renderExercise();
  }

  async function finishLesson() {
    const lesson = state.lesson;
    if (!lesson || lesson.saving) return;
    lesson.saving = true;
    const total = lesson.lesson.exercises.length;
    try {
      const data = await api("/api/learn/complete", {
        method: "POST",
        body: JSON.stringify({ lesson_id: lesson.lesson.id, correct: lesson.correct, total }),
      });
      state.learn = data;
      state.lesson.done = true;
      state.lesson.awardedXp = data.awarded_xp || 0;
      syncLearningStats(data.stats);
      renderLearn();
      renderLessonComplete(data);
    } catch (error) {
      toast(`Could not save this lesson: ${error.message}`, "error");
      lesson.saving = false;
    }
  }

  function renderLessonComplete(data) {
    const lesson = state.lesson;
    const total = lesson.lesson.exercises.length;
    const accuracy = Math.round((lesson.correct / total) * 100);
    setText("#lesson-counter", `${total} / ${total}`);
    $("#lesson-progress-bar").style.width = "100%";
    $("#lesson-feedback").className = "lesson-feedback hidden";
    $("#lesson-check").classList.add("hidden");
    $("#lesson-question").classList.add("hidden");
    $("#lesson-context").classList.add("hidden");
    $(".lesson-main").classList.add("is-complete");
    $("#lesson-continue").classList.add("hidden");
    $(".lesson-footer").classList.add("hidden");
    const body = $("#lesson-body");
    const doneCopy = isEnglish()
      ? "You've added a little more real English to your active memory. Make it stick: use one phrase in your next conversation with Ava."
      : `Has sumado práctica real de ${escapeHtml(currentLanguage().native || currentLanguage().name)} a tu memoria activa. Úsala en tu próxima conversación con Ava.`;
    body.innerHTML = `
      <div class="lesson-complete">
        <div class="completion-seal"><span>A</span><small>session<br>complete</small></div>
        <h2>Session complete.</h2>
        <p>${doneCopy}</p>
        <div class="complete-stats">
          <div class="complete-stat"><strong>+${lesson.awardedXp || 10}</strong><span>XP earned</span></div>
          <div class="complete-stat"><strong>${accuracy}%</strong><span>accuracy</span></div>
          <div class="complete-stat"><strong>${data.stats?.streak ?? 0}</strong><span>day streak</span></div>
        </div>
        <div class="complete-actions">
          <button class="btn-primary" id="lesson-practice">Practise speaking</button>
          <button class="btn-ghost" id="lesson-back">Back to path</button>
        </div>
      </div>`;
    $("#lesson-practice").addEventListener("click", () => {
      closeLesson();
      openView("speaking");
    });
    $("#lesson-back").addEventListener("click", closeLesson);
    body.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function closeLesson() {
    const lesson = state.lesson;
    if (lesson && !lesson.done && !lesson.saving && (lesson.index > 0 || lesson.answered)) {
      if (!window.confirm("Leave this lesson? Your progress won't be saved.")) return;
    }
    state.lessonRequest += 1;
    state.lessonLoading = false;
    $("#lesson-overlay").classList.add("hidden");
    document.body.classList.remove("lesson-open");
    state.lesson = null;
    if (state.learn) {
      renderLearn();
      setTimeout(() => {
        const active = $(".lesson-bubble.active");
        if (active) active.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 120);
    }
  }


  // ------------------------------------------------------------ onboarding / placement

  function placementStartLabel(retake) {
    return retake
      ? 'Retake the placement test · Repetir el test de nivel <span class="btn-arrow">→</span>'
      : 'Take the placement test · Hacer el test de nivel <span class="btn-arrow">→</span>';
  }

  function placementNextLabel(last) {
    if (isEnglish()) {
      return last
        ? 'See my level <span class="btn-arrow">→</span>'
        : 'Next <span class="btn-arrow">→</span>';
    }
    return last
      ? 'Ver mi nivel <span class="btn-arrow">→</span>'
      : 'Siguiente <span class="btn-arrow">→</span>';
  }

  function openOnboarding(retake = false) {
    state.onboardingRetake = Boolean(retake);
    $("#onboarding-overlay").classList.remove("hidden");
    document.body.classList.add("onboarding-open");
    $("#onboarding-intro").classList.remove("hidden");
    $("#onboarding-test").classList.add("hidden");
    $("#onboarding-result").classList.add("hidden");
    const start = $("#start-placement");
    start.disabled = false;
    start.innerHTML = placementStartLabel(state.onboardingRetake);
    updateLanguageUI(state.status);
  }

  function closeOnboarding() {
    $("#onboarding-overlay").classList.add("hidden");
    document.body.classList.remove("onboarding-open");
  }

  async function skipOnboarding() {
    try {
      await api("/api/placement/skip", { method: "POST", body: "{}" });
      if (state.status) state.status.onboarding_complete = true;
      toast("Puedes hacer el test de nivel desde Settings cuando quieras.");
    } catch (error) {
      toast(`No pude guardar la elección: ${error.message}`, "warn");
    }
    closeOnboarding();
  }

  async function startPlacement() {
    if (state.placementBusy) return;
    const start = $("#start-placement");
    try {
      if (!state.placementQuestions) {
        if (start) {
          start.disabled = true;
          start.textContent = `Preparando tu test en ${currentLanguage().native || currentLanguage().name}…`;
        }
        try {
          const data = await api("/api/placement");
          state.placementQuestions = data.questions || [];
        } finally {
          if (start) {
            start.disabled = false;
            start.innerHTML = placementStartLabel(state.onboardingRetake);
          }
        }
      }
      if (!state.placementQuestions.length) throw new Error("No questions available.");
      state.placementIndex = 0;
      state.placementAnswers = [];
      state.placementSelection = null;
      state.placementBusy = false;
      $("#onboarding-intro").classList.add("hidden");
      $("#onboarding-result").classList.add("hidden");
      $("#onboarding-test").classList.remove("hidden");
      renderPlacementQuestion();
    } catch (error) {
      if (start) {
        start.disabled = false;
        start.innerHTML = placementStartLabel(state.onboardingRetake);
      }
      toast(`Could not start the test: ${error.message}`, "error");
    }
  }

  function renderPlacementQuestion() {
    const questions = state.placementQuestions || [];
    const question = questions[state.placementIndex];
    if (!question) return;
    state.placementSelection = null;
    state.placementBusy = false;
    const total = questions.length;
    setText("#placement-focus", question.focus || currentLanguage().native || currentLanguage().name);
    setText("#placement-counter", `${state.placementIndex + 1} / ${total}`);
    $("#placement-bar").style.width = `${((state.placementIndex) / total) * 100}%`;
    setText("#placement-question", question.question);
    const options = $("#placement-options");
    options.innerHTML = "";
    question.options.forEach((option, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "option";
      button.dataset.index = index;
      button.textContent = option;
      button.addEventListener("click", () => {
        state.placementSelection = index;
        $$(".option", options).forEach((item) => item.classList.toggle("selected", Number(item.dataset.index) === index));
        $("#placement-next").disabled = false;
      });
      options.appendChild(button);
    });
    const next = $("#placement-next");
    next.disabled = true;
    next.innerHTML = placementNextLabel(state.placementIndex + 1 >= total);
  }

  async function nextPlacement() {
    if (state.placementBusy || state.placementSelection === null) return;
    state.placementAnswers.push(state.placementSelection);
    const total = (state.placementQuestions || []).length;
    if (state.placementIndex + 1 >= total) {
      await submitPlacement();
      return;
    }
    state.placementIndex += 1;
    renderPlacementQuestion();
  }

  async function submitPlacement() {
    if (state.placementBusy) return;
    state.placementBusy = true;
    const next = $("#placement-next");
    next.disabled = true;
    next.textContent = isEnglish()
      ? "Checking your English…"
      : `Evaluando tu ${currentLanguage().native || currentLanguage().name}…`;
    try {
      const data = await api("/api/placement/submit", {
        method: "POST",
        body: JSON.stringify({ answers: state.placementAnswers }),
      });
      const result = data.result;
      setText("#placement-level", result.level);
      setText("#placement-label", result.label || "");
      setText("#placement-score", `${result.score} / ${result.total}`);
      setText("#placement-message", result.message || "");
      $("#onboarding-test").classList.add("hidden");
      $("#onboarding-result").classList.remove("hidden");
      if (state.status) {
        state.status.onboarding_complete = true;
        state.status.placement = result;
        state.status.level = result.level;
      }
      if (state.profile) state.profile.level = result.level;
      $("#profile-level").value = result.level;
      refreshStatus();
    } catch (error) {
      toast(`Could not score the test: ${error.message}`, "error");
      next.disabled = false;
      next.innerHTML = placementNextLabel(true);
      state.placementBusy = false;
    }
  }

  function enterStudio() {
    closeOnboarding();
    openView("learn");
    refreshStatus();
    toast("Your studio is ready.");
  }

  // ------------------------------------------------------------ navigation

  function openView(name) {
    if (!VIEW_META[name]) return;
    state.view = name;
    $$(".nav-item").forEach((button) => button.classList.toggle("active", button.dataset.view === name));
    $$(".view").forEach((view) => view.classList.toggle("active", view.id === `view-${name}`));
    $("#view-title").textContent = VIEW_META[name].title;
    $("#view-eyebrow").textContent = VIEW_META[name].eyebrow;
    if (name === "learn") loadLearn();
    if (name === "memory") loadMemory();
    if (name === "settings") {
      ensureModelsLoaded();
      refreshStatus();
      loadSecurityPanel();
    }
    if (name === "speaking") {
      loadChallenges();
      loadProgress();
    }
    if (name === "progress") loadProgress();
    if (name === "chat") setTimeout(() => $("#input").focus(), 60);
  }

  // ------------------------------------------------------------ events

  function bindEvents() {
    $$(".nav-item").forEach((button) => {
      button.addEventListener("click", () => openView(button.dataset.view));
    });
    $("#settings-shortcut").addEventListener("click", () => openView("settings"));
    $("#new-chat").addEventListener("click", newConversation);
    $("#continue-learning").addEventListener("click", continueLearning);
    $("#side-continue").addEventListener("click", continueLearning);
    $("#jump-chapters").addEventListener("click", () => {
      document.querySelector(".studio-section-head")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    $("#daily-listen").addEventListener("click", () => {
      const phrase = state.learn?.daily_phrase?.phrase;
      if (phrase) speak(phrase, true);
    });
    $("#lesson-close").addEventListener("click", closeLesson);
    $("#onboarding-close").addEventListener("click", skipOnboarding);
    $("#onboarding-skip").addEventListener("click", skipOnboarding);
    $("#start-placement").addEventListener("click", startPlacement);
    $("#placement-exit").addEventListener("click", closeOnboarding);
    $("#placement-next").addEventListener("click", nextPlacement);
    $("#placement-enter").addEventListener("click", enterStudio);
    $("#placement-retry").addEventListener("click", startPlacement);
    $("#retake-placement").addEventListener("click", () => openOnboarding(true));
    $("#onboarding-language").addEventListener("click", openLanguageModal);
    $("#open-language-settings").addEventListener("click", openLanguageModal);
    $("#language-close").addEventListener("click", closeLanguageModal);
    $("#language-modal").addEventListener("click", (event) => {
      if (event.target === $("#language-modal")) closeLanguageModal();
    });
    let languageSearchTimer = null;
    $("#language-search").addEventListener("input", (event) => {
      const query = event.target.value.trim();
      clearTimeout(languageSearchTimer);
      languageSearchTimer = setTimeout(() => loadLanguages(query), 220);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      if (!$("#language-modal").classList.contains("hidden")) {
        closeLanguageModal();
        return;
      }
      if (!$("#lesson-overlay").classList.contains("hidden")) closeLesson();
    });
    $("#progress-refresh").addEventListener("click", loadProgress);
    $("#go-speaking").addEventListener("click", () => openView("speaking"));

    $("#composer").addEventListener("submit", (event) => {
      event.preventDefault();
      sendMessage($("#input").value);
    });
    $("#input").addEventListener("input", () => {
      autoGrow();
      updateSendState();
    });
    $("#input").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage($("#input").value);
      }
    });
    $$(".suggestion").forEach((button) => {
      button.addEventListener("click", () => sendMessage(button.dataset.prompt || ""));
    });

    $("#voice-toggle").addEventListener("click", () => setVoice(!state.voice));
    $("#voice-switch").addEventListener("click", () => setVoice(!state.voice));
    $("#voice-test").addEventListener("click", () => {
      const line = isEnglish()
        ? "Hello, I'm Ava. Let's improve your English together. Ready for a speaking challenge?"
        : (currentLanguage().native || currentLanguage().name);
      speak(line, true);
    });
    $("#hear-ava").addEventListener("click", () => {
      stopAudio();
      if (!isEnglish()) {
        speak(currentLanguage().native || currentLanguage().name, true);
        return;
      }
      const audio = new Audio("/static/ava_welcome.mp3");
      currentAudio = audio;
      document.body.classList.add("speaking");
      const done = () => {
        if (currentAudio === audio) currentAudio = null;
        document.body.classList.remove("speaking");
      };
      audio.onended = done;
      audio.onerror = done;
      audio.play().catch(() => {
        done();
        speak("Hi, I'm Ava. Welcome to your real-English studio. Take ten quick questions, then we'll build a path around you.", true);
      });
    });

    $("#attach-btn").addEventListener("click", () => $("#file-input").click());
    $("#file-input").addEventListener("change", (event) => {
      uploadFiles(event.target.files);
      event.target.value = "";
    });

    $("#memory-add-toggle").addEventListener("click", () => {
      $("#memory-form").classList.toggle("hidden");
      if (!$("#memory-form").classList.contains("hidden")) $("#memory-key").focus();
    });
    $("#memory-cancel").addEventListener("click", () => $("#memory-form").classList.add("hidden"));
    $("#memory-form").addEventListener("submit", submitMemory);
    let memoryTimer = null;
    $("#memory-search").addEventListener("input", (event) => {
      state.memoryQuery = event.target.value;
      clearTimeout(memoryTimer);
      memoryTimer = setTimeout(loadMemory, 260);
    });

    $$("#level-filter button").forEach((button) => {
      button.addEventListener("click", () => {
        state.levelFilter = button.dataset.level;
        $$("#level-filter button").forEach((item) => item.classList.toggle("active", item === button));
        renderChallenges();
      });
    });

    $("#close-session").addEventListener("click", closeSession);
    $("#record-btn").addEventListener("click", startRecording);
    $("#record-stop").addEventListener("click", () => stopRecording(false));
    $("#use-text").addEventListener("click", () => {
      $("#transcript-input").focus();
      const lang = currentLanguage();
      $("#record-status").textContent = isEnglish()
        ? "Escribe tu respuesta en inglés. Ava la evaluará igual."
        : `Escribe tu respuesta en ${lang.native || lang.name}. Ava la evaluará igual.`;
    });
    $("#listen-prompt").addEventListener("click", () => {
      if (state.session) speak(`${state.session.challenge.prompt} ${state.session.challenge.task}`, true);
    });
    $("#transcript-input").addEventListener("input", updateTranscriptCount);
    $("#evaluate-btn").addEventListener("click", evaluateSession);

    $("#model-select").addEventListener("change", changeModel);
    $("#profile-save").addEventListener("click", saveProfile);
    ["profile-level", "profile-goal", "profile-interests"].forEach((id) => {
      $(`#${id}`).addEventListener("input", () => { state.profileDirty = true; });
      $(`#${id}`).addEventListener("change", () => { state.profileDirty = true; });
    });
    $("#name-input").addEventListener("input", (event) => {
      state.userName = event.target.value.trim();
      localStorage.setItem("ava.name", state.userName);
      updateGreeting();
    });
    $("#clear-history").addEventListener("click", newConversation);

    $("#messages").addEventListener("click", (event) => {
      const copyButton = event.target.closest(".copy-code");
      if (copyButton) {
        const code = copyButton.closest(".code-block")?.querySelector("code");
        if (!code) return;
        const text = code.textContent || "";
        const done = () => {
          copyButton.textContent = "Copiado";
          setTimeout(() => { copyButton.textContent = "Copiar"; }, 1500);
        };
        if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done).catch(() => toast("Could not copy.", "error"));
        else toast("Clipboard unavailable.", "warn");
        return;
      }
      const item = event.target.closest(".activity-item");
      if (item && item.querySelector(".activity-output")) item.classList.toggle("open");
    });

    window.addEventListener("resize", () => scrollToBottom());
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) refreshStatus();
    });
  }

  // ------------------------------------------------------------ boot

  async function boot() {
    bindEvents();
    updateVoiceUI();
    initMic();
    $("#side-version").textContent = `v${VERSION}`;
    updateGreeting();
    await refreshStatus();
    await loadHistory();
    await loadLearn();
    updateSendState();
    autoGrow();
    const requested = new URLSearchParams(window.location.search).get("view");
    if (requested && VIEW_META[requested]) openView(requested);
    else openView("learn");
    if (state.status && !state.status.onboarding_complete) openOnboarding(false);
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
