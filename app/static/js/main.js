// ===== ICMP Main JS =====

// SweetAlert2 Toast configuration
const Toast = Swal.mixin({
  toast: true,
  position: window.ICMP_RTL ? 'top-start' : 'top-end',
  showConfirmButton: false,
  timer: 4000,
  timerProgressBar: true,
  customClass: { popup: 'icmp-toast' },
  didOpen: (toast) => {
    toast.onmouseenter = Swal.stopTimer;
    toast.onmouseleave = Swal.resumeTimer;
  }
});

const iconMap = {
  success: 'success',
  danger: 'error',
  error: 'error',
  warning: 'warning',
  info: 'info',
  primary: 'info',
  secondary: 'info'
};

window.icmpToast = function(type, message) {
  Toast.fire({ icon: iconMap[type] || 'info', title: message });
};

window.icmpAlert = function(opts) {
  return Swal.fire({
    icon: opts.icon || 'info',
    title: opts.title || '',
    text: opts.text || '',
    confirmButtonColor: 'var(--primary)',
    cancelButtonColor: '#94a3b8',
    confirmButtonText: opts.confirmText || (window.ICMP_RTL ? 'موافق' : 'OK'),
    cancelButtonText: opts.cancelText || (window.ICMP_RTL ? 'إلغاء' : 'Cancel'),
    showCancelButton: !!opts.cancel,
    customClass: { popup: 'icmp-alert' }
  });
};

window.icmpConfirm = function(opts) {
  return Swal.fire({
    icon: 'question',
    title: opts.title || (window.ICMP_RTL ? 'هل أنت متأكد؟' : 'Are you sure?'),
    text: opts.text || '',
    showCancelButton: true,
    confirmButtonColor: '#ef4444',
    cancelButtonColor: '#94a3b8',
    confirmButtonText: opts.confirmText || (window.ICMP_RTL ? 'نعم، تأكيد' : 'Yes, confirm'),
    cancelButtonText: opts.cancelText || (window.ICMP_RTL ? 'إلغاء' : 'Cancel'),
    customClass: { popup: 'icmp-alert' }
  });
};

// Inject custom toast/alert styles
(function injectSwalStyles() {
  const css = `
    .icmp-toast { font-family: 'Cairo', sans-serif !important; border-radius: 14px !important; box-shadow: 0 14px 40px rgba(15,23,42,.15) !important; padding: 14px 18px !important; }
    .icmp-toast .swal2-title { font-size: .92rem !important; font-weight: 600 !important; padding: 0 12px !important; }
    .icmp-toast .swal2-icon { width: 28px !important; height: 28px !important; margin: 0 8px !important; border-width: 2px !important; }
    .icmp-toast .swal2-icon .swal2-icon-content { font-size: 1rem !important; }
    .icmp-alert { font-family: 'Cairo', sans-serif !important; border-radius: 18px !important; padding: 28px !important; }
    .icmp-alert .swal2-title { font-weight: 800 !important; }
    .icmp-alert .swal2-confirm, .icmp-alert .swal2-cancel { border-radius: 10px !important; padding: 10px 24px !important; font-weight: 600 !important; }
    .icmp-welcome-popup { font-family: 'Cairo', sans-serif !important; border-radius: 24px !important; padding: 36px 28px !important; box-shadow: 0 30px 80px rgba(99,102,241,.22) !important; border: 1.5px solid rgba(99,102,241,.12) !important; }
    .icmp-welcome-title { font-size: 1.45rem !important; font-weight: 800 !important; }
  `;
  const style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);
})();

// Show flash messages as toasts
document.addEventListener('DOMContentLoaded', () => {
  if (window.FLASH_MESSAGES && window.FLASH_MESSAGES.length) {
    let toastDelay = 0;
    window.FLASH_MESSAGES.forEach((m) => {
      if (m.type === 'login_success') {
        setTimeout(() => {
          Swal.fire({
            title: window.ICMP_RTL ? `مرحباً بعودتك 👋` : `Welcome back 👋`,
            html: `<div style="font-size:1.1rem;font-weight:600;color:var(--primary,#6366f1)">${m.message}</div>
                   <div style="margin-top:6px;color:#64748b;font-size:.9rem">${window.ICMP_RTL ? 'تم تسجيل الدخول بنجاح إلى ICMP' : 'You have successfully signed in to ICMP'}</div>`,
            icon: 'success',
            showConfirmButton: false,
            timer: 2800,
            timerProgressBar: true,
            background: 'linear-gradient(135deg,#ffffff 0%,#f5f3ff 60%,#fce7f3 100%)',
            backdrop: `rgba(99,102,241,0.18)`,
            customClass: { popup: 'icmp-welcome-popup', title: 'icmp-welcome-title' },
            showClass: { popup: 'animate__animated animate__bounceIn' },
            hideClass: { popup: 'animate__animated animate__fadeOutUp' },
          });
        }, 200);
      } else if (m.type === 'register_success') {
        setTimeout(() => {
          Swal.fire({
            title: window.ICMP_RTL ? `أهلاً وسهلاً بك 🎉` : `Welcome aboard! 🎉`,
            html: `<div style="font-size:1.1rem;font-weight:600;color:var(--primary,#6366f1)">${m.message}</div>
                   <div style="margin-top:6px;color:#64748b;font-size:.9rem">${window.ICMP_RTL ? 'تم إنشاء حسابك بنجاح في منصة ICMP' : 'Your account was created successfully on ICMP'}</div>`,
            icon: 'success',
            showConfirmButton: false,
            timer: 3200,
            timerProgressBar: true,
            background: 'linear-gradient(135deg,#ffffff 0%,#ecfdf5 60%,#d1fae5 100%)',
            backdrop: `rgba(16,185,129,0.15)`,
            customClass: { popup: 'icmp-welcome-popup', title: 'icmp-welcome-title' },
          });
        }, 200);
      } else {
        setTimeout(() => window.icmpToast(m.type, m.message), toastDelay);
        toastDelay += 350;
      }
    });
  }

  // Confirmation links/buttons (data-confirm)
  document.querySelectorAll('[data-confirm]').forEach(el => {
    el.addEventListener('click', async (e) => {
      e.preventDefault();
      const result = await window.icmpConfirm({
        title: el.dataset.confirmTitle,
        text: el.dataset.confirm
      });
      if (result.isConfirmed) {
        if (el.tagName === 'A') window.location.href = el.href;
        else if (el.form) el.form.submit();
      }
    });
  });

  // Auto-submit search when typing (placeholder for future search routing)
  const search = document.getElementById('globalSearch') || document.getElementById('adminSearch');
  if (search) {
    search.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        window.icmpToast('info', window.ICMP_RTL ? 'البحث: ' + search.value : 'Search: ' + search.value);
      }
    });
  }

  // AI Floating Widget
  const aiBtn = document.getElementById('ai-toggle-btn');
  const aiPanel = document.getElementById('ai-chat-panel');
  const aiClose = document.getElementById('ai-close-btn');
  const aiForm = document.getElementById('ai-chat-form');
  const aiInput = document.getElementById('ai-user-input');
  const aiMsgs = document.getElementById('ai-messages');

  if (aiBtn && aiPanel) {
    aiBtn.addEventListener('click', () => {
      aiPanel.classList.toggle('d-none');
      if (!aiPanel.classList.contains('d-none') && aiInput) {
        setTimeout(() => aiInput.focus(), 100);
      }
    });
    if (aiClose) aiClose.addEventListener('click', () => aiPanel.classList.add('d-none'));
  }

  let aiSending = false;

  if (aiInput && aiForm) {
    aiInput.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.keyCode === 13) && !e.shiftKey) {
        e.preventDefault();
        if (typeof aiForm.requestSubmit === 'function') {
          aiForm.requestSubmit();
        } else {
          aiForm.dispatchEvent(new Event('submit', { cancelable: true }));
        }
      }
    });
  }

  if (aiForm) {
    aiForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (aiSending) return;
      const txt = (aiInput ? aiInput.value : '').trim();
      if (!txt) return;

      aiSending = true;
      if (aiInput) {
        aiInput.value = '';
        aiInput.disabled = true;
      }
      const submitBtn = aiForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;

      const userBubble = document.createElement('div');
      userBubble.className = 'ai-msg user';
      userBubble.innerHTML = `<div class="ai-msg-bubble">${escapeHtml(txt)}</div>`;
      aiMsgs.appendChild(userBubble);
      aiMsgs.scrollTop = aiMsgs.scrollHeight;

      const typingBubble = document.createElement('div');
      typingBubble.className = 'ai-msg bot';
      typingBubble.innerHTML = `<div class="ai-msg-bubble"><i class="fas fa-circle-notch fa-spin me-1"></i> ${window.ICMP_RTL ? 'جاري التفكير...' : 'Thinking...'}</div>`;
      aiMsgs.appendChild(typingBubble);
      aiMsgs.scrollTop = aiMsgs.scrollHeight;

      try {
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
        const resp = await fetch('/ai/assistant', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
            'X-Requested-With': 'XMLHttpRequest'
          },
          body: JSON.stringify({ message: txt, context_page: window.location.pathname })
        });
        const data = await resp.json();
        if (!resp.ok) {
          const errMsg = data.error || (window.ICMP_RTL ? 'تعذّر إكمال الطلب حالياً.' : 'Unable to complete request.');
          typingBubble.querySelector('.ai-msg-bubble').textContent = errMsg;
        } else {
          const reply = data.response || data.content || (window.ICMP_RTL ? 'تم استلام استفسارك بنجاح.' : 'Message received successfully.');
          typingBubble.querySelector('.ai-msg-bubble').style.whiteSpace = 'pre-wrap';
          typingBubble.querySelector('.ai-msg-bubble').textContent = reply;
        }
      } catch (err) {
        typingBubble.querySelector('.ai-msg-bubble').textContent = window.ICMP_RTL ? 'تعذّر الاتصال بمساعد الذكاء الاصطناعي حالياً.' : 'AI assistant connection unavailable.';
      } finally {
        aiSending = false;
        if (aiInput) {
          aiInput.disabled = false;
          aiInput.focus();
        }
        if (submitBtn) submitBtn.disabled = false;
        aiMsgs.scrollTop = aiMsgs.scrollHeight;
      }
    });
  }
});

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
