/* ICMP Innovations: Command Palette, Dark Mode, PWA, Notifications */
(function () {
  'use strict';
  const isRtl = document.documentElement.dir === 'rtl';
  const T = (ar, en) => isRtl ? ar : en;

  // ============ TOAST ============
  function ensureToastStack() {
    let s = document.getElementById('icmpToastStack');
    if (!s) {
      s = document.createElement('div');
      s.id = 'icmpToastStack';
      s.className = 'icmp-toast-stack';
      document.body.appendChild(s);
    }
    return s;
  }
  window.icmpToast = function (title, message, opts) {
    opts = opts || {};
    const stack = ensureToastStack();
    const t = document.createElement('div');
    t.className = 'icmp-toast';
    t.innerHTML = `<div class="toast-icon"><i class="fas fa-${opts.icon || 'bell'}"></i></div>
      <div class="toast-body"><div class="toast-title">${title}</div><div class="toast-message">${message}</div></div>`;
    if (opts.onClick) t.addEventListener('click', opts.onClick);
    stack.appendChild(t);
    setTimeout(() => { t.style.opacity = '0'; t.style.transform = 'translateX(40px)'; setTimeout(() => t.remove(), 300); }, opts.duration || 4500);
  };

  // ============ DARK MODE ============
  const STORAGE_DARK = 'icmp_dark_mode';
  function applyDarkMode() {
    const stored = localStorage.getItem(STORAGE_DARK);
    let dark = false;
    if (stored === 'on') dark = true;
    else dark = false; // Default OFF — user must explicitly enable via toggle
    document.body.classList.toggle('dark-mode', dark);
    document.querySelectorAll('.darkmode-toggle i').forEach(i => i.className = dark ? 'fas fa-sun' : 'fas fa-moon');
  }
  window.toggleDarkMode = function () {
    const isDark = document.body.classList.contains('dark-mode');
    localStorage.setItem(STORAGE_DARK, isDark ? 'off' : 'on');
    applyDarkMode();
  };
  applyDarkMode();

  // ============ COMMAND PALETTE ============
  const COMMANDS = [
    { section: T('التنقل', 'Navigate'), title: T('لوحة التحكم', 'Dashboard'), icon: 'gauge', url: '/auth/dashboard-redirect', shortcut: 'G D' },
    { section: T('التنقل', 'Navigate'), title: T('المحادثات', 'Chat'), icon: 'comments', url: '/chat', shortcut: 'G C' },
    { section: T('التنقل', 'Navigate'), title: T('الاستشارات', 'Consultations'), icon: 'briefcase', url: '/client/consultations' },
    { section: T('التنقل', 'Navigate'), title: T('المواعيد', 'Appointments'), icon: 'calendar', url: '/client/appointments' },
    { section: T('التنقل', 'Navigate'), title: T('استشارة جديدة', 'New Consultation'), icon: 'plus', url: '/client/new-consultation', shortcut: 'N' },
    { section: T('التنقل', 'Navigate'), title: T('الملف الشخصي', 'Profile'), icon: 'user', url: '/auth/profile' },
    { section: T('الإدارة', 'Admin'), title: T('لوحة الأدمن', 'Admin Dashboard'), icon: 'user-shield', url: '/admin/dashboard' },
    { section: T('الإدارة', 'Admin'), title: T('التحليلات المتقدمة', 'Advanced Analytics'), icon: 'chart-line', url: '/admin/analytics' },
    { section: T('الإدارة', 'Admin'), title: T('المستخدمون', 'Users'), icon: 'users', url: '/admin/users' },
    { section: T('الإدارة', 'Admin'), title: T('إدارة المواعيد', 'Appointments Admin'), icon: 'calendar-check', url: '/admin/appointments' },
    { section: T('الإدارة', 'Admin'), title: T('الموافقات', 'Approvals'), icon: 'user-check', url: '/admin/users?role=consultant&approved=0' },
    { section: T('الإدارة', 'Admin'), title: T('سجلات الذكاء الاصطناعي', 'AI Logs'), icon: 'robot', url: '/admin/ai-logs' },
    { section: T('الإدارة', 'Admin'), title: T('التقارير والمالية', 'Reports & Finance'), icon: 'file-invoice-dollar', url: '/admin/reports' },
    { section: T('النظام', 'System'), title: T('الهوية البصرية', 'Theme Settings'), icon: 'palette', url: '/settings/theme', shortcut: 'T' },
    { section: T('النظام', 'System'), title: T('تبديل الوضع الليلي', 'Toggle Dark Mode'), icon: 'moon', action: 'darkmode', shortcut: '⇧ D' },
    { section: T('النظام', 'System'), title: T('تثبيت التطبيق', 'Install App'), icon: 'download', action: 'pwa-install' },
    { section: T('النظام', 'System'), title: T('تفعيل الإشعارات', 'Enable Notifications'), icon: 'bell', action: 'notif-enable' },
    { section: T('النظام', 'System'), title: T('تسجيل خروج', 'Logout'), icon: 'right-from-bracket', url: '/auth/logout' },
    { section: T('اللغة', 'Language'), title: T('English', 'العربية'), icon: 'globe', url: isRtl ? '/auth/set-language/en' : '/auth/set-language/ar' },
  ];

  let activeIdx = 0;
  let filteredCmds = [];

  function isAuthOrGuestPage() {
    return !window.ICMP_AUTH || Boolean(document.querySelector('.auth-page, .auth-simple'));
  }

  function buildPalette() {
    if (isAuthOrGuestPage()) return;
    if (document.getElementById('cmdkOverlay')) return;
    const html = `
      <div class="cmdk-overlay" id="cmdkOverlay">
        <div class="cmdk-modal" onclick="event.stopPropagation()">
          <div class="cmdk-header">
            <i class="fas fa-magnifying-glass"></i>
            <input type="text" class="cmdk-input" id="cmdkInput" placeholder="${T('ابحث عن أي شيء... (اكتب للبحث)', 'Search for anything...')}" autocomplete="off">
            <span class="cmdk-kbd">ESC</span>
          </div>
          <div class="cmdk-results" id="cmdkResults"></div>
        </div>
      </div>
      <button class="cmdk-trigger" id="cmdkTrigger" title="${T('فتح لوحة الأوامر (Ctrl+K)', 'Open command palette (Ctrl+K)')}">
        <i class="fas fa-bolt"></i>
      </button>`;
    const div = document.createElement('div');
    div.innerHTML = html;
    while (div.firstChild) document.body.appendChild(div.firstChild);

    const overlay = document.getElementById('cmdkOverlay');
    const input = document.getElementById('cmdkInput');
    const results = document.getElementById('cmdkResults');
    const trigger = document.getElementById('cmdkTrigger');

    overlay.addEventListener('click', closePalette);
    trigger.addEventListener('click', openPalette);
    input.addEventListener('input', renderResults);
    input.addEventListener('keydown', handleKey);

    function renderResults() {
      const q = input.value.trim().toLowerCase();
      const allowed = COMMANDS.filter(c => {
        if (window.ICMP_ROLE !== 'admin' && (c.url && (c.url.startsWith('/admin') || c.url === '/settings/theme'))) {
          return false;
        }
        return true;
      });
      filteredCmds = q ? allowed.filter(c => c.title.toLowerCase().includes(q) || c.section.toLowerCase().includes(q)) : allowed;
      activeIdx = 0;
      if (!filteredCmds.length) {
        results.innerHTML = `<div class="cmdk-empty"><i class="fas fa-magnifying-glass"></i>${T('لا توجد نتائج', 'No results')}</div>`;
        return;
      }
      const grouped = {};
      filteredCmds.forEach(c => { (grouped[c.section] ||= []).push(c); });
      let html = '';
      let idx = 0;
      Object.entries(grouped).forEach(([section, items]) => {
        html += `<div class="cmdk-section">${section}</div>`;
        items.forEach(c => {
          html += `<div class="cmdk-item" data-idx="${idx}">
            <div class="cmdk-icon"><i class="fas fa-${c.icon}"></i></div>
            <div class="cmdk-text"><div class="cmdk-title">${c.title}</div></div>
            ${c.shortcut ? `<span class="cmdk-shortcut">${c.shortcut}</span>` : ''}
          </div>`;
          idx++;
        });
      });
      results.innerHTML = html;
      results.querySelectorAll('.cmdk-item').forEach(el => {
        el.addEventListener('click', () => execute(filteredCmds[parseInt(el.dataset.idx, 10)]));
        el.addEventListener('mouseenter', () => setActive(parseInt(el.dataset.idx, 10)));
      });
      setActive(0);
    }

    function setActive(i) {
      activeIdx = i;
      results.querySelectorAll('.cmdk-item').forEach((el, k) => el.classList.toggle('active', k === i));
      const el = results.querySelector(`.cmdk-item[data-idx="${i}"]`);
      if (el) el.scrollIntoView({ block: 'nearest' });
    }

    function handleKey(e) {
      if (e.key === 'Escape') return closePalette();
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(Math.min(activeIdx + 1, filteredCmds.length - 1)); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(activeIdx - 1, 0)); }
      else if (e.key === 'Enter') { e.preventDefault(); execute(filteredCmds[activeIdx]); }
    }

    function execute(cmd) {
      if (!cmd) return;
      closePalette();
      if (cmd.action === 'darkmode') return window.toggleDarkMode();
      if (cmd.action === 'pwa-install') return window.icmpInstallApp && window.icmpInstallApp();
      if (cmd.action === 'notif-enable') return window.icmpEnableNotifications && window.icmpEnableNotifications();
      if (cmd.url) window.location.href = cmd.url;
    }

    window.openPalette = openPalette;
    window.closePalette = closePalette;
    function openPalette() {
      overlay.classList.add('open');
      input.value = '';
      renderResults();
      setTimeout(() => input.focus(), 50);
    }
    function closePalette() {
      overlay.classList.remove('open');
    }
  }

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      if (isAuthOrGuestPage()) return;
      e.preventDefault();
      window.openPalette && window.openPalette();
    }
    if (e.shiftKey && e.altKey && e.key.toLowerCase() === 'd') {
      e.preventDefault();
      window.toggleDarkMode();
    }
  });

  // ============ PWA Install ============
  let deferredPrompt = null;
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    setTimeout(showInstallBanner, 5000);
  });
  function showInstallBanner() {
    if (!deferredPrompt || localStorage.getItem('icmp_pwa_dismissed')) return;
    let banner = document.getElementById('pwaBanner');
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'pwaBanner';
      banner.className = 'pwa-install-banner';
      banner.innerHTML = `
        <div class="pwa-icon"><i class="fas fa-mobile-screen"></i></div>
        <div class="pwa-body">
          <div class="pwa-title">${T('ثبّت ICMP', 'Install ICMP')}</div>
          <div class="pwa-hint">${T('استخدم المنصة كتطبيق بدون متصفح', 'Use the platform as a native app')}</div>
        </div>
        <button class="pwa-yes" id="pwaYes">${T('تثبيت', 'Install')}</button>
        <button class="pwa-no" id="pwaNo">${T('لاحقاً', 'Later')}</button>`;
      document.body.appendChild(banner);
      banner.querySelector('#pwaYes').addEventListener('click', () => window.icmpInstallApp());
      banner.querySelector('#pwaNo').addEventListener('click', () => {
        localStorage.setItem('icmp_pwa_dismissed', '1');
        banner.classList.remove('show');
      });
    }
    banner.classList.add('show');
  }
  window.icmpInstallApp = async function () {
    if (!deferredPrompt) {
      icmpToast(T('غير متاح', 'Unavailable'), T('التثبيت غير مدعوم في هذا المتصفح أو التطبيق مثبت بالفعل', 'Install not supported here or already installed'), { icon: 'circle-info' });
      return;
    }
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    if (outcome === 'accepted') icmpToast(T('تم!', 'Done!'), T('تم تثبيت التطبيق', 'App installed'), { icon: 'check' });
    deferredPrompt = null;
    const b = document.getElementById('pwaBanner'); if (b) b.classList.remove('show');
  };

  // ============ Service Worker ============
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/static/sw.js').catch(() => {});
    });
  }

  // ============ Desktop Notifications ============
  window.icmpEnableNotifications = async function () {
    if (!('Notification' in window)) {
      icmpToast(T('غير مدعوم', 'Unsupported'), T('متصفحك لا يدعم الإشعارات', 'Notifications not supported'), { icon: 'circle-xmark' });
      return false;
    }
    if (Notification.permission === 'granted') {
      icmpToast(T('مفعلة', 'Already on'), T('الإشعارات مفعلة بالفعل', 'Notifications already enabled'), { icon: 'check' });
      return true;
    }
    const p = await Notification.requestPermission();
    if (p === 'granted') {
      new Notification('ICMP', { body: T('تم تفعيل الإشعارات بنجاح', 'Notifications enabled successfully'), icon: '/static/img/favicon.svg' });
      return true;
    }
    icmpToast(T('تم الرفض', 'Denied'), T('تم رفض إذن الإشعارات', 'Notification permission denied'), { icon: 'ban' });
    return false;
  };
  window.icmpNotify = function (title, body, url) {
    if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
      const n = new Notification(title, { body: body, icon: '/static/img/favicon.svg', tag: 'icmp-msg' });
      n.onclick = () => { window.focus(); if (url) window.location.href = url; n.close(); };
    }
  };

  document.addEventListener('DOMContentLoaded', buildPalette);
})();
