// SPDX-License-Identifier: MIT
// Copyright (c) 2026 SMS Web UI Contributors.

/**
 * SMS Web UI Client-Side Controller
 * Handles REST interactions, WebSocket live events, i18n, and responsive UI rendering.
 */

(function () {
  "use strict";

  const I18N = {
    en: {
      wsConnecting: "Connecting...",
      wsConnected: "Connected",
      wsDisconnected: "Disconnected",
      logout: "Lock",
      newSms: "New SMS",
      modemTitle: "MODEM",
      simTitle: "SIM",
      signalTitle: "SIGNAL",
      checking: "● Checking...",
      modemOffline: "● Offline",
      modemNotFound: "No modem detected",
      modemOnline: "● Online",
      simMissing: "No SIM inserted",
      simReady: "● Ready",
      operatorUnknown: "Unknown Operator",
      cellularNetwork: "Cellular Network",
      tabAll: "All",
      tabIncoming: "Incoming",
      tabOutgoing: "Outgoing",
      tabUnread: "Unread",
      searchPlaceholder: "Search messages or numbers...",
      loadingMessages: "Loading messages...",
      loadFailed: "Failed to load messages:",
      noMessages: "No messages yet.",
      unknownSender: "Unknown",
      recipientFallback: "Recipient",
      dirInBadge: "IN",
      dirOutBadge: "OUT",
      today: "Today",
      composeTitle: "Send New SMS",
      recipientLabel: "Recipient Phone Number",
      messageBodyLabel: "Message Content",
      messagePlaceholder: "Write your message here...",
      charsWord: "chars",
      cancel: "Cancel",
      send: "Send",
      sending: "Sending...",
      detailIncoming: "Incoming SMS",
      detailOutgoing: "Outgoing SMS",
      dirIncoming: "Incoming",
      dirOutgoing: "Outgoing",
      metaDirection: "Direction:",
      metaNumber: "Number:",
      metaStatus: "Status:",
      metaDate: "Date:",
      metaSmsc: "SMSC:",
      metaMessage: "Message:",
      smscUnknown: "Not specified",
      modemObjectPrefix: "Modem object:",
      errorLabel: "Error:",
      delete: "Delete",
      markRead: "Mark Read",
      markUnread: "Mark Unread",
      reply: "Reply",
      deleteConfirmTitle: "Delete SMS?",
      deleteConfirmDesc: "This SMS record will be permanently removed from the SQLite database.",
      deleteModemLabel: "Also delete from SIM / modem storage",
      deleteForever: "Delete Permanently",
      authTitle: "Locked Panel",
      authDesc: "Enter administrator password to access SMS Web UI.",
      passwordPlaceholder: "Password",
      signIn: "Sign In",
      invalidPassword: "Invalid password!",
      connectionError: "Connection error:",
      sessionExpired: "Session expired or unauthorized.",
      statusUpdateFailed: "Could not update status:",
      smsDeleted: "Message deleted",
      deleteError: "Delete failed:",
      smsSentSuccess: "SMS sent successfully!",
      smsSendFailed: "Failed to send SMS:",
      smsSendError: "SMS send error:",
      unknownError: "Unknown error",
      wsNewSms: "New SMS received from",
      wsSmsSent: "SMS sent to",
      wsSmsFailed: "SMS delivery failed:",
    },
    tr: {
      wsConnecting: "Bağlanıyor...",
      wsConnected: "Bağlı",
      wsDisconnected: "Bağlantı koptu",
      logout: "Kilitle",
      newSms: "Yeni SMS",
      modemTitle: "MODEM",
      simTitle: "SIM",
      signalTitle: "SİNYAL",
      checking: "● Kontrol...",
      modemOffline: "● Çevrimdışı",
      modemNotFound: "Modem bulunamadı",
      modemOnline: "● Çevrimiçi",
      simMissing: "SIM takılı değil",
      simReady: "● Hazır",
      operatorUnknown: "Operatör Bilinmiyor",
      cellularNetwork: "Hücresel Ağ",
      tabAll: "Tümü",
      tabIncoming: "Gelen",
      tabOutgoing: "Gönderilen",
      tabUnread: "Okunmamış",
      searchPlaceholder: "SMS veya numara ara...",
      loadingMessages: "Mesajlar yükleniyor...",
      loadFailed: "Mesajlar yüklenemedi:",
      noMessages: "Henüz mesaj bulunmuyor.",
      unknownSender: "Bilinmeyen",
      recipientFallback: "Alıcı",
      dirInBadge: "GELEN",
      dirOutBadge: "GİDEN",
      today: "Bugün",
      composeTitle: "Yeni SMS Gönder",
      recipientLabel: "Alıcı Telefon Numarası",
      messageBodyLabel: "Mesaj İçeriği",
      messagePlaceholder: "Mesajınızı buraya yazın...",
      charsWord: "karakter",
      cancel: "İptal",
      send: "Gönder",
      sending: "Gönderiliyor...",
      detailIncoming: "Gelen SMS",
      detailOutgoing: "Gönderilen SMS",
      dirIncoming: "Gelen",
      dirOutgoing: "Gönderilen",
      metaDirection: "Yön:",
      metaNumber: "Numara:",
      metaStatus: "Durum:",
      metaDate: "Tarih:",
      metaSmsc: "SMSC:",
      metaMessage: "Mesaj:",
      smscUnknown: "Belirtilmemiş",
      modemObjectPrefix: "Modem Nesnesi:",
      errorLabel: "Hata:",
      delete: "Sil",
      markRead: "Okundu İşaretle",
      markUnread: "Okunmadı İşaretle",
      reply: "Yanıtla",
      deleteConfirmTitle: "SMS Silinsin mi?",
      deleteConfirmDesc: "Bu SMS kaydı SQLite veritabanından kalıcı olarak silinecektir.",
      deleteModemLabel: "SIM / Modem donanım hafızasından da sil",
      deleteForever: "Kalıcı Olarak Sil",
      authTitle: "Kilitli Panel",
      authDesc: "SMS Web UI paneline erişmek için yönetici şifresini girin.",
      passwordPlaceholder: "Şifre",
      signIn: "Giriş Yap",
      invalidPassword: "Geçersiz şifre!",
      connectionError: "Bağlantı hatası:",
      sessionExpired: "Oturum süresi doldu veya yetkisiz erişim.",
      statusUpdateFailed: "Durum güncellenemedi:",
      smsDeleted: "Mesaj başarıyla silindi",
      deleteError: "Silme hatası:",
      smsSentSuccess: "SMS başarıyla gönderildi!",
      smsSendFailed: "SMS gönderilemedi:",
      smsSendError: "SMS gönderme hatası:",
      unknownError: "Bilinmeyen hata",
      wsNewSms: "Yeni SMS geldi:",
      wsSmsSent: "SMS gönderildi:",
      wsSmsFailed: "SMS gönderilemedi:",
    },
  };

  function detectInitialLang() {
    const saved = localStorage.getItem("sms_ui_lang");
    if (saved === "tr" || saved === "en") return saved;
    return (navigator.language || "en").toLowerCase().startsWith("tr") ? "tr" : "en";
  }

  const state = {
    lang: detectInitialLang(),
    filter: "all",
    search: "",
    token: localStorage.getItem("sms_token") || "",
    authRequired: true,
    messages: [],
    selectedMsg: null,
    ws: null,
    wsReconnectTimeout: null,
    pingInterval: null,
    telemetryInterval: null,
  };

  function t(key) {
    return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
  }

  const el = {
    deviceSubtitle: document.getElementById("device-subtitle"),
    wsIndicator: document.getElementById("ws-indicator"),
    btnLang: document.getElementById("btn-lang"),
    btnLogout: document.getElementById("btn-logout"),
    modemState: document.getElementById("modem-state-badge"),
    modemDesc: document.getElementById("modem-desc"),
    simState: document.getElementById("sim-state-badge"),
    simOperator: document.getElementById("sim-operator"),
    signalText: document.getElementById("signal-text"),
    signalBar: document.getElementById("signal-bar-fill"),
    signalOperator: document.getElementById("signal-operator"),
    messageList: document.getElementById("message-list-container"),
    searchInput: document.getElementById("search-input"),
    btnClearSearch: document.getElementById("btn-clear-search"),
    btnCompose: document.getElementById("btn-compose"),
    countAll: document.getElementById("count-all"),
    countIncoming: document.getElementById("count-incoming"),
    countOutgoing: document.getElementById("count-outgoing"),
    countUnread: document.getElementById("count-unread"),
    composeModal: document.getElementById("compose-modal"),
    formCompose: document.getElementById("form-compose"),
    composeRecipient: document.getElementById("compose-recipient"),
    composeText: document.getElementById("compose-text"),
    charCount: document.getElementById("char-count"),
    smsParts: document.getElementById("sms-parts"),
    btnCloseCompose: document.getElementById("btn-close-compose"),
    btnCancelCompose: document.getElementById("btn-cancel-compose"),
    btnSubmitSend: document.getElementById("btn-submit-send"),
    detailModal: document.getElementById("detail-modal"),
    detailTitle: document.getElementById("detail-title"),
    detailDirection: document.getElementById("detail-direction"),
    detailNumber: document.getElementById("detail-number"),
    detailStatus: document.getElementById("detail-status"),
    detailDate: document.getElementById("detail-date"),
    detailSmsc: document.getElementById("detail-smsc"),
    detailText: document.getElementById("detail-text"),
    detailErrorBox: document.getElementById("detail-error-box"),
    detailErrorText: document.getElementById("detail-error-text"),
    detailModemPath: document.getElementById("detail-modem-path"),
    btnCloseDetail: document.getElementById("btn-close-detail"),
    btnDeleteMsg: document.getElementById("btn-delete-msg"),
    btnToggleRead: document.getElementById("btn-toggle-read"),
    btnReplyMsg: document.getElementById("btn-reply-msg"),
    deleteModal: document.getElementById("delete-modal"),
    chkDeleteModem: document.getElementById("chk-delete-modem"),
    lblDeleteModem: document.getElementById("lbl-delete-modem"),
    btnCloseDelete: document.getElementById("btn-close-delete"),
    btnCancelDelete: document.getElementById("btn-cancel-delete"),
    btnConfirmDelete: document.getElementById("btn-confirm-delete"),
    authModal: document.getElementById("auth-modal"),
    formAuth: document.getElementById("form-auth"),
    authPassword: document.getElementById("auth-password"),
    authError: document.getElementById("auth-error"),
    toastContainer: document.getElementById("toast-container"),
  };

  function applyTranslations() {
    document.documentElement.lang = state.lang;
    el.btnLang.textContent = state.lang.toUpperCase();

    document.querySelectorAll("[data-i18n]").forEach((node) => {
      const key = node.getAttribute("data-i18n");
      if (key) node.textContent = t(key);
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
      const key = node.getAttribute("data-i18n-placeholder");
      if (key) node.setAttribute("placeholder", t(key));
    });

    if (el.wsIndicator.classList.contains("online")) {
      el.wsIndicator.querySelector(".label").textContent = t("wsConnected");
    } else {
      el.wsIndicator.querySelector(".label").textContent = t("wsDisconnected");
    }

    if (state.messages.length) {
      renderMessageList();
    }
  }

  el.btnLang.addEventListener("click", () => {
    state.lang = state.lang === "tr" ? "en" : "tr";
    localStorage.setItem("sms_ui_lang", state.lang);
    applyTranslations();
  });

  function setSessionCookie(token, maxAgeSeconds) {
    const secureFlag = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `sms_token=${token}; path=/; max-age=${maxAgeSeconds}; SameSite=Lax${secureFlag}`;
  }

  async function apiFetch(url, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (state.token) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }
    options.headers = headers;

    const res = await fetch(url, options);
    if (res.status === 401) {
      showAuthModal();
      throw new Error(t("sessionExpired"));
    }
    return res;
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    el.toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(10px)";
      setTimeout(() => toast.remove(), 250);
    }, 3500);
  }

  function formatDate(isoStr) {
    if (!isoStr) return "-";
    try {
      const d = new Date(isoStr);
      if (isNaN(d.getTime())) return isoStr;
      const now = new Date();
      const locale = state.lang === "tr" ? "tr-TR" : "en-US";
      const timeStr = d.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
      if (d.toDateString() === now.toDateString()) {
        return `${t("today")} ${timeStr}`;
      }
      return `${d.toLocaleDateString(locale, { day: "2-digit", month: "short" })} ${timeStr}`;
    } catch {
      return isoStr;
    }
  }

  function escapeHtml(text) {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }

  async function checkAuthStatus() {
    try {
      const res = await apiFetch("/api/auth/status");
      const data = await res.json();
      state.authRequired = Boolean(data.auth_required);
      el.btnLogout.style.display = state.authRequired ? "inline-flex" : "none";
      if (state.authRequired && !data.authenticated) {
        showAuthModal();
      } else {
        hideAuthModal();
        initializeApp();
      }
    } catch {
      showAuthModal();
    }
  }

  function showAuthModal() {
    el.authModal.style.display = "flex";
  }

  function hideAuthModal() {
    el.authModal.style.display = "none";
  }

  function logout() {
    state.token = "";
    localStorage.removeItem("sms_token");
    setSessionCookie("", 0);
    clearInterval(state.telemetryInterval);
    clearInterval(state.pingInterval);
    clearTimeout(state.wsReconnectTimeout);
    if (state.ws) {
      try {
        state.ws.onclose = null;
        state.ws.close();
      } catch {}
      state.ws = null;
    }
    el.authPassword.value = "";
    showAuthModal();
  }

  el.btnLogout.addEventListener("click", logout);

  el.formAuth.addEventListener("submit", async (e) => {
    e.preventDefault();
    el.authError.style.display = "none";
    const password = el.authPassword.value.trim();
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        state.token = data.token || "";
        localStorage.setItem("sms_token", state.token);
        setSessionCookie(state.token, 2592000);
        hideAuthModal();
        initializeApp();
      } else {
        el.authError.textContent = data.detail || t("invalidPassword");
        el.authError.style.display = "block";
      }
    } catch (err) {
      el.authError.textContent = `${t("connectionError")} ${err.message}`;
      el.authError.style.display = "block";
    }
  });

  async function fetchDeviceInfo() {
    try {
      const res = await apiFetch("/api/device");
      const data = await res.json();
      if (data.label) {
        el.deviceSubtitle.textContent = data.label;
        el.deviceSubtitle.title = `${data.model} • ${data.os} • ${data.arch} (${data.backend})`;
      }
    } catch (err) {
      console.warn("Device info fetch error:", err);
    }
  }

  async function fetchTelemetry() {
    try {
      const [modemRes, simRes, signalRes] = await Promise.all([
        apiFetch("/api/modem").then((r) => r.json()),
        apiFetch("/api/sim").then((r) => r.json()),
        apiFetch("/api/signal").then((r) => r.json()),
      ]);
      renderModem(modemRes);
      renderSim(simRes);
      renderSignal(signalRes);
    } catch (err) {
      console.warn("Telemetry fetch error:", err);
    }
  }

  function renderModem(data) {
    if (!data.available) {
      el.modemState.textContent = t("modemOffline");
      el.modemState.className = "badge badge-danger";
      el.modemDesc.textContent = t("modemNotFound");
      return;
    }
    const isOnline = ["registered", "connected", "enabled"].includes(data.state);
    el.modemState.textContent = isOnline ? t("modemOnline") : `● ${data.state}`;
    el.modemState.className = isOnline ? "badge badge-success" : "badge badge-warning";
    el.modemDesc.textContent = `${data.manufacturer || ""} ${data.model || ""}`.trim() || data.path;
  }

  function renderSim(data) {
    if (!data.ready) {
      el.simState.textContent = `● ${data.status || "Missing"}`;
      el.simState.className = "badge badge-danger";
      el.simOperator.textContent = t("simMissing");
      return;
    }
    el.simState.textContent = t("simReady");
    el.simState.className = "badge badge-success";
    el.simOperator.textContent = data.operator_name || t("operatorUnknown");
  }

  function renderSignal(data) {
    const pct = data.signal_percent || 0;
    el.signalText.textContent = `${pct}%`;
    el.signalBar.style.width = `${pct}%`;
    if (pct > 60) {
      el.signalBar.style.background = "var(--success)";
    } else if (pct > 25) {
      el.signalBar.style.background = "var(--warning)";
    } else {
      el.signalBar.style.background = "var(--danger)";
    }
    el.signalOperator.textContent = data.operator || t("cellularNetwork");
  }

  async function fetchMessages() {
    try {
      const params = new URLSearchParams();
      if (state.search) params.set("search", state.search);
      if (state.filter === "incoming") params.set("direction", "incoming");
      if (state.filter === "outgoing") params.set("direction", "outgoing");
      if (state.filter === "unread") params.set("read", "0");

      const res = await apiFetch(`/api/sms?${params.toString()}`);
      const data = await res.json();
      state.messages = data.messages || [];
      renderStats(data.stats || {});
      renderMessageList();
    } catch (err) {
      console.error("Failed to load messages:", err);
      el.messageList.innerHTML = `<div class="empty-state">${escapeHtml(t("loadFailed"))} ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderStats(stats) {
    el.countAll.textContent = stats.total || 0;
    el.countIncoming.textContent = stats.incoming || 0;
    el.countOutgoing.textContent = stats.outgoing || 0;
    el.countUnread.textContent = stats.unread || 0;
  }

  function renderMessageList() {
    if (!state.messages.length) {
      el.messageList.innerHTML = `<div class="empty-state">${escapeHtml(t("noMessages"))}</div>`;
      return;
    }

    el.messageList.innerHTML = "";
    state.messages.forEach((msg) => {
      const card = document.createElement("div");
      card.className = `message-item ${msg.read ? "read" : "unread"}`;
      card.onclick = () => openMessageDetail(msg);

      const isIncoming = msg.direction === "incoming";
      const number = isIncoming
        ? msg.sender || t("unknownSender")
        : msg.recipient || t("recipientFallback");
      const dirBadgeClass = isIncoming ? "direction-incoming" : "direction-outgoing";
      const dirText = isIncoming ? t("dirInBadge") : t("dirOutBadge");

      let statusBadge = "";
      if (!isIncoming) {
        const safeStatus = escapeHtml(msg.status || "unknown");
        statusBadge = `<span class="msg-status-badge status-${safeStatus}">${safeStatus}</span>`;
      }

      card.innerHTML = `
        <div class="message-item-header">
          <div class="sender-block">
            <span class="direction-badge ${dirBadgeClass}">${escapeHtml(dirText)}</span>
            <span>${escapeHtml(number)}</span>
          </div>
          <span class="msg-date">${escapeHtml(formatDate(msg.timestamp || msg.created_at))}</span>
        </div>
        <div class="msg-snippet">${escapeHtml(msg.text || "")}</div>
        ${statusBadge}
      `;
      el.messageList.appendChild(card);
    });
  }

  async function openMessageDetail(msg) {
    state.selectedMsg = msg;
    const isIncoming = msg.direction === "incoming";
    const num = isIncoming ? msg.sender : msg.recipient;

    el.detailTitle.textContent = isIncoming ? t("detailIncoming") : t("detailOutgoing");
    el.detailDirection.textContent = isIncoming ? t("dirIncoming") : t("dirOutgoing");
    el.detailNumber.textContent = num || "-";
    el.detailStatus.textContent = msg.status || "-";
    el.detailDate.textContent = formatDate(msg.timestamp || msg.created_at);
    el.detailSmsc.textContent = msg.smsc || t("smscUnknown");
    el.detailText.textContent = msg.text || "";
    el.detailModemPath.textContent = msg.modem_sms_id
      ? `${t("modemObjectPrefix")} ${msg.modem_sms_id}`
      : "";

    if (msg.error) {
      el.detailErrorBox.style.display = "block";
      el.detailErrorText.textContent = msg.error;
    } else {
      el.detailErrorBox.style.display = "none";
    }

    el.btnToggleRead.textContent = msg.read ? t("markUnread") : t("markRead");
    el.detailModal.style.display = "flex";

    if (isIncoming && !msg.read) {
      await updateReadStatus(msg.id, true);
      msg.read = 1;
      el.btnToggleRead.textContent = t("markUnread");
    }
  }

  function closeDetailModal() {
    el.detailModal.style.display = "none";
    state.selectedMsg = null;
  }

  async function updateReadStatus(msgId, isRead) {
    try {
      await apiFetch(`/api/sms/${msgId}/read`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ read: isRead }),
      });
      fetchMessages();
    } catch (err) {
      showToast(`${t("statusUpdateFailed")} ${err.message}`, "error");
    }
  }

  el.btnToggleRead.addEventListener("click", async () => {
    if (!state.selectedMsg) return;
    const newStatus = !state.selectedMsg.read;
    await updateReadStatus(state.selectedMsg.id, newStatus);
    state.selectedMsg.read = newStatus ? 1 : 0;
    el.btnToggleRead.textContent = newStatus ? t("markUnread") : t("markRead");
  });

  el.btnReplyMsg.addEventListener("click", () => {
    if (!state.selectedMsg) return;
    const recipient =
      state.selectedMsg.direction === "incoming"
        ? state.selectedMsg.sender
        : state.selectedMsg.recipient;
    closeDetailModal();
    openComposeModal(recipient || "");
  });

  el.btnCloseDetail.addEventListener("click", closeDetailModal);

  el.btnDeleteMsg.addEventListener("click", () => {
    if (!state.selectedMsg) return;
    const hasModemId = Boolean(state.selectedMsg.modem_sms_id);
    el.lblDeleteModem.style.display = hasModemId ? "flex" : "none";
    el.chkDeleteModem.checked = hasModemId;
    el.deleteModal.style.display = "flex";
  });

  el.btnCloseDelete.addEventListener("click", () => (el.deleteModal.style.display = "none"));
  el.btnCancelDelete.addEventListener("click", () => (el.deleteModal.style.display = "none"));

  el.btnConfirmDelete.addEventListener("click", async () => {
    if (!state.selectedMsg) return;
    const deleteFromModem =
      el.chkDeleteModem.checked && Boolean(state.selectedMsg.modem_sms_id);
    try {
      await apiFetch(
        `/api/sms/${state.selectedMsg.id}?delete_from_modem=${deleteFromModem}`,
        { method: "DELETE" }
      );
      showToast(t("smsDeleted"), "success");
      el.deleteModal.style.display = "none";
      closeDetailModal();
      fetchMessages();
    } catch (err) {
      showToast(`${t("deleteError")} ${err.message}`, "error");
    }
  });

  function openComposeModal(prefillNumber = "") {
    el.composeRecipient.value = prefillNumber;
    el.composeText.value = "";
    updateCharCounter();
    el.composeModal.style.display = "flex";
    setTimeout(() => {
      if (prefillNumber) {
        el.composeText.focus();
      } else {
        el.composeRecipient.focus();
      }
    }, 100);
  }

  function closeComposeModal() {
    el.composeModal.style.display = "none";
  }

  function isGsm7Text(str) {
    return /^[\x20-\x7E\r\n£¥èéùìòÇØøÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ€@§¤¡¿ÄÖÑÜäöñüà^{}\[~\]|\\]*$/.test(
      str
    );
  }

  function updateCharCounter() {
    const val = el.composeText.value;
    const len = val.length;
    el.charCount.textContent = len;
    if (len === 0) {
      el.smsParts.textContent = "1";
      return;
    }
    const gsm7 = isGsm7Text(val);
    const singleLimit = gsm7 ? 160 : 70;
    const multiLimit = gsm7 ? 153 : 67;
    const parts = len <= singleLimit ? 1 : Math.ceil(len / multiLimit);
    el.smsParts.textContent = String(parts);
  }

  el.composeText.addEventListener("input", updateCharCounter);
  el.btnCompose.addEventListener("click", () => openComposeModal());
  el.btnCloseCompose.addEventListener("click", closeComposeModal);
  el.btnCancelCompose.addEventListener("click", closeComposeModal);

  el.formCompose.addEventListener("submit", async (e) => {
    e.preventDefault();
    const recipient = el.composeRecipient.value.trim();
    const text = el.composeText.value.trim();
    if (!recipient || !text) return;

    el.btnSubmitSend.disabled = true;
    el.btnSubmitSend.querySelector(".btn-text").textContent = t("sending");

    try {
      const res = await apiFetch("/api/sms/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ recipient, text }),
      });
      const data = await res.json();
      if (data.success) {
        showToast(t("smsSentSuccess"), "success");
        closeComposeModal();
        fetchMessages();
      } else {
        showToast(`${t("smsSendFailed")} ${data.error || t("unknownError")}`, "error");
      }
    } catch (err) {
      showToast(`${t("smsSendError")} ${err.message}`, "error");
    } finally {
      el.btnSubmitSend.disabled = false;
      el.btnSubmitSend.querySelector(".btn-text").textContent = t("send");
    }
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
      tab.classList.add("active");
      state.filter = tab.dataset.filter;
      fetchMessages();
    });
  });

  let searchTimeout = null;
  el.searchInput.addEventListener("input", () => {
    const val = el.searchInput.value.trim();
    el.btnClearSearch.style.display = val ? "block" : "none";
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
      state.search = val;
      fetchMessages();
    }, 300);
  });

  el.btnClearSearch.addEventListener("click", () => {
    el.searchInput.value = "";
    el.btnClearSearch.style.display = "none";
    state.search = "";
    fetchMessages();
  });

  function setupWebSocket() {
    if (state.ws) {
      try {
        state.ws.onclose = null;
        state.ws.close();
      } catch {}
    }

    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const tokenQuery = state.token ? `?token=${encodeURIComponent(state.token)}` : "";
    const wsUrl = `${protocol}//${location.host}/ws${tokenQuery}`;

    state.ws = new WebSocket(wsUrl);

    state.ws.onopen = () => {
      el.wsIndicator.className = "status-indicator online";
      el.wsIndicator.querySelector(".label").textContent = t("wsConnected");
      clearInterval(state.pingInterval);
      state.pingInterval = setInterval(() => {
        if (state.ws && state.ws.readyState === WebSocket.OPEN) {
          state.ws.send("ping");
        }
      }, 25000);
    };

    state.ws.onclose = () => {
      el.wsIndicator.className = "status-indicator offline";
      el.wsIndicator.querySelector(".label").textContent = t("wsDisconnected");
      clearInterval(state.pingInterval);
      clearTimeout(state.wsReconnectTimeout);
      state.wsReconnectTimeout = setTimeout(setupWebSocket, 3000);
    };

    state.ws.onerror = (err) => {
      console.warn("WebSocket error:", err);
    };

    state.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleWsEvent(msg);
      } catch (err) {
        console.error("Failed to parse WebSocket message:", err);
      }
    };
  }

  function handleWsEvent(event) {
    const type = event.type;
    const data = event.data;

    switch (type) {
      case "sms_received":
        showToast(`${t("wsNewSms")} ${data.sender || t("unknownSender")}`, "success");
        fetchMessages();
        break;
      case "sms_sent":
        showToast(`${t("wsSmsSent")} ${data.recipient}`, "success");
        fetchMessages();
        break;
      case "sms_failed":
        showToast(`${t("wsSmsFailed")} ${data.error || t("unknownError")}`, "error");
        fetchMessages();
        break;
      case "sms_deleted":
      case "sms_updated":
        fetchMessages();
        break;
      case "modem_status_changed":
        renderModem(data);
        break;
      case "signal_changed":
        renderSignal(data);
        break;
      case "sim_status_changed":
        renderSim(data);
        break;
      default:
        break;
    }
  }

  function initializeApp() {
    clearInterval(state.telemetryInterval);
    fetchDeviceInfo();
    fetchTelemetry();
    fetchMessages();
    setupWebSocket();
    state.telemetryInterval = setInterval(fetchTelemetry, 30000);
  }

  applyTranslations();
  checkAuthStatus();
})();
