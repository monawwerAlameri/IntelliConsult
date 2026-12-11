/* ICMP — WhatsApp-style chat client
   Uses long-polling (3s) for new messages, MediaRecorder for voice, FormData for uploads.
*/
// used by every block of this file
const escHtml = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]));

(function () {
  'use strict';

  const _origFetch = window.fetch.bind(window);
  function _getCSRF() {
    const m = document.querySelector('meta[name="csrf-token"]');
    return m ? m.getAttribute('content') : '';
  }
  function chatFetch(url, opts) {
    opts = opts || {};
    const isWrite = (opts.method || 'GET').toUpperCase() !== 'GET';
    if (isWrite) {
      const token = _getCSRF();
      opts.headers = Object.assign({}, opts.headers || {}, { 'X-CSRFToken': token });
      if (opts.body instanceof FormData && token) {
        opts.body.set('csrf_token', token);
      }
    }
    return _origFetch(url, opts);
  }

  const ChatApp = {
    consultationId: null,
    currentUserId: null,
    lastMsgId: 0,
    pollTimer: null,
    typingTimer: null,
    replyToId: null,
    pendingFile: null,
    mediaRecorder: null,
    recordedChunks: [],
    recordStart: null,
    recordTimer: null,

    init() {
      const cont = document.getElementById('chatMessages');
      if (!cont) {
        // empty state — only conv list exists
        this.bindConvSearch();
        return;
      }
      this.consultationId = parseInt(cont.dataset.consultationId, 10);
      this.currentUserId = parseInt(cont.dataset.currentUserId, 10);
      this.computeLastMsgId();
      this.scrollToBottom(true);
      this.bindEvents();
      this.bindConvSearch();
      this.bindVoiceInput();
      this.refreshPinnedBar();
      this.loadSmartReplies();
      this.startPolling();
    },

    computeLastMsgId() {
      const rows = document.querySelectorAll('#chatMessages .msg-row');
      let max = 0;
      rows.forEach(r => {
        const id = parseInt(r.dataset.msgId, 10);
        if (id > max) max = id;
      });
      this.lastMsgId = max;
    },

    bindEvents() {
      const input = document.getElementById('messageInput');
      const sendBtn = document.getElementById('sendBtn');
      const recordBtn = document.getElementById('recordBtn');
      const emojiBtn = document.getElementById('emojiBtn');
      const emojiPanel = document.getElementById('emojiPanel');
      const fileInput = document.getElementById('fileInput');
      const cancelReply = document.getElementById('cancelReply');
      const attachCancel = document.getElementById('attachCancel');
      const recCancel = document.getElementById('recCancel');
      const recStop = document.getElementById('recStop');
      const msgSearchBtn = document.getElementById('msgSearchBtn');
      const msgSearchClose = document.getElementById('msgSearchClose');
      const msgSearchInput = document.getElementById('msgSearchInput');
      const backToList = document.getElementById('backToList');

      // auto-resize textarea
      input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 120) + 'px';
        this.sendTyping();
      });

      input.addEventListener('keydown', (e) => {
        if ((e.key === 'Enter' || e.keyCode === 13 || e.which === 13) && !e.shiftKey) {
          e.preventDefault();
          this.send();
        }
      });

      sendBtn.addEventListener('click', () => this.send());
      recordBtn.addEventListener('click', () => this.startRecording());
      recCancel && recCancel.addEventListener('click', () => this.cancelRecording());
      recStop && recStop.addEventListener('click', () => this.stopRecording(true));

      emojiBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        emojiPanel.style.display = (emojiPanel.style.display === 'none' ? 'block' : 'none');
      });
      document.addEventListener('click', (e) => {
        if (!emojiPanel.contains(e.target) && e.target !== emojiBtn && !emojiBtn.contains(e.target)) {
          emojiPanel.style.display = 'none';
        }
      });
      emojiPanel.querySelectorAll('button').forEach(b => {
        b.addEventListener('click', () => {
          input.value += b.textContent;
          input.focus();
        });
      });

      fileInput.addEventListener('change', (e) => {
        const f = e.target.files[0];
        if (f) this.attachFile(f);
      });

      cancelReply && cancelReply.addEventListener('click', () => this.clearReply());
      attachCancel && attachCancel.addEventListener('click', () => this.clearAttach());

      msgSearchBtn && msgSearchBtn.addEventListener('click', () => {
        document.getElementById('msgSearchBar').style.display = 'flex';
        msgSearchInput.focus();
      });
      msgSearchClose && msgSearchClose.addEventListener('click', () => {
        document.getElementById('msgSearchBar').style.display = 'none';
        msgSearchInput.value = '';
        document.querySelectorAll('.msg-row').forEach(r => r.style.display = '');
      });
      msgSearchInput && msgSearchInput.addEventListener('input', () => {
        const q = msgSearchInput.value.trim().toLowerCase();
        document.querySelectorAll('.msg-row').forEach(r => {
          const text = (r.querySelector('.msg-text')?.textContent || '').toLowerCase();
          r.style.display = (!q || text.includes(q)) ? '' : 'none';
        });
      });

      backToList && backToList.addEventListener('click', () => {
        const shell = document.querySelector('.chat-shell');
        shell && shell.classList.remove('show-chat');
      });

      // On mobile: when entering a chat, show chat-main
      if (window.innerWidth <= 992) {
        const shell = document.querySelector('.chat-shell');
        shell && shell.classList.add('show-chat');
      }
    },

    bindConvSearch() {
      const btn = document.getElementById('convSearchBtn');
      const box = document.getElementById('convSearchBox');
      const input = document.getElementById('convSearchInput');
      if (!btn) return;
      btn.addEventListener('click', () => {
        box.style.display = (box.style.display === 'none' ? 'block' : 'none');
        if (box.style.display === 'block') input.focus();
      });
      input && input.addEventListener('input', () => {
        const q = input.value.trim().toLowerCase();
        document.querySelectorAll('.conv-item').forEach(c => {
          const name = c.dataset.name || '';
          c.style.display = (!q || name.includes(q)) ? '' : 'none';
        });
      });
    },

    sendTyping() {
      if (this.typingTimer) return;
      chatFetch(`/chat/${this.consultationId}/typing`, { method: 'POST' }).catch(() => {});
      this.typingTimer = setTimeout(() => { this.typingTimer = null; }, 2500);
    },

    startPolling() {
      if (this.pollTimer) clearInterval(this.pollTimer);
      this.pollTimer = setInterval(() => this.poll(), 3000);
    },

    async poll() {
      if (!this.consultationId) return;
      try {
        const r = await chatFetch(`/chat/${this.consultationId}/messages?after=${this.lastMsgId}`);
        if (!r.ok) return;
        const data = await r.json();
        // Append new messages
        if (data.new_messages && data.new_messages.length) {
          data.new_messages.forEach(m => {
            this.appendMessage(m);
            if (m.id > this.lastMsgId) this.lastMsgId = m.id;
          });
          this.scrollToBottom(false);
          const incoming = data.new_messages.filter(m => !m.is_mine);
          if (incoming.length && window.icmpNotify && localStorage.getItem('icmp_mute_' + this.consultationId) !== '1') {
            const m = incoming[incoming.length - 1];
            const preview = m.content || ({image:'📷 صورة',video:'🎥 فيديو',audio:'🎤 رسالة صوتية',file:'📎 ملف'}[m.message_type] || '');
            window.icmpNotify(m.sender_name || 'ICMP', preview, '/chat/' + this.consultationId);
          }
          this.loadSmartReplies();
          this.refreshPinnedBar();
        }
        // Update read receipts on existing messages
        data.recent.forEach(m => this.updateMessageState(m));
        // Typing
        this.setPeerTyping(data.peer_typing);
      } catch (e) { /* ignore */ }
    },

    setPeerTyping(typing) {
      const ind = document.getElementById('typingIndicator');
      const status = document.querySelector('#peerStatus .status-text');
      if (!ind) return;
      if (typing) {
        ind.style.display = 'block';
        if (status) status.textContent = (document.documentElement.dir === 'rtl') ? 'يكتب...' : 'typing...';
      } else {
        ind.style.display = 'none';
        if (status) status.textContent = status.dataset.idle || status.textContent;
      }
    },

    updateMessageState(m) {
      const row = document.querySelector(`.msg-row[data-msg-id="${m.id}"]`);
      if (!row) return;
      // Update tick (read state) for mine
      if (m.is_mine) {
        const tick = row.querySelector('.msg-tick i');
        if (tick) tick.style.color = m.is_read ? '#53bdeb' : '';
      }
      // Update reactions
      const bubble = row.querySelector('.msg-bubble');
      let rx = bubble.querySelector('.msg-reactions');
      if (Object.keys(m.reactions || {}).length) {
        if (!rx) {
          rx = document.createElement('div');
          rx.className = 'msg-reactions';
          bubble.appendChild(rx);
        }
        rx.innerHTML = Object.entries(m.reactions).map(([e, u]) =>
          `<span class="reaction-chip">${escHtml(e)} <small>${u.length}</small></span>`).join('');
      } else if (rx) { rx.remove(); }
      // Deletion
      if (m.is_deleted && !bubble.classList.contains('is-deleted')) {
        bubble.classList.add('is-deleted');
        const inner = bubble.querySelector('.msg-text, .msg-image, .msg-video, .msg-audio, .msg-file');
        if (inner) inner.outerHTML = `<div class="msg-text deleted-text"><i class="fas fa-ban me-1"></i>${document.documentElement.dir==='rtl'?'تم حذف هذه الرسالة':'This message was deleted'}</div>`;
      }
      // Pin sync
      const wasPinned = bubble.classList.contains('is-pinned');
      bubble.classList.toggle('is-pinned', !!m.is_pinned);
      if (wasPinned !== !!m.is_pinned) this.refreshPinnedBar();
    },

    appendMessage(m) {
      const cont = document.getElementById('chatMessages');
      const typing = document.getElementById('typingIndicator');
      // skip if exists
      if (cont.querySelector(`.msg-row[data-msg-id="${m.id}"]`)) return;
      const html = this.renderMessage(m);
      const tmp = document.createElement('div');
      tmp.innerHTML = html;
      cont.insertBefore(tmp.firstElementChild, typing);
    },

    renderMessage(m) {
      const isMine = m.is_mine;
      const rtl = document.documentElement.dir === 'rtl';
      const esc = (s) => (s || '').replace(/[&<>"']/g, c => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]));
      let bodyHtml = '';
      if (m.is_deleted) {
        bodyHtml = `<div class="msg-text deleted-text"><i class="fas fa-ban me-1"></i>${rtl?'تم حذف هذه الرسالة':'This message was deleted'}</div>`;
      } else {
        if (m.message_type === 'image') {
          bodyHtml += `<div class="msg-image" onclick="ChatApp.openLightbox('image','${m.file_url}')"><img src="${m.file_url}" alt=""></div>`;
        } else if (m.message_type === 'video') {
          bodyHtml += `<div class="msg-video"><video src="${m.file_url}" controls preload="metadata"></video></div>`;
        } else if (m.message_type === 'audio') {
          bodyHtml += `<div class="msg-audio"><audio src="${m.file_url}" controls preload="metadata"></audio></div>`;
        } else if (m.message_type === 'file') {
          const kb = ((m.file_size||0)/1024).toFixed(1);
          bodyHtml += `<a class="msg-file" href="${m.file_url}" target="_blank" download="${esc(m.file_name)}"><div class="file-icon"><i class="fas fa-file-lines"></i></div><div class="file-meta"><div class="file-name">${esc(m.file_name)}</div><div class="file-size">${kb} KB</div></div><i class="fas fa-download"></i></a>`;
        }
        if (m.content) bodyHtml += `<div class="msg-text">${esc(m.content)}</div>`;
      }

      let replyHtml = '';
      if (m.reply_to) {
        replyHtml = `<div class="msg-reply-quote" onclick="ChatApp.scrollToMsg(${m.reply_to.id})"><div class="rq-bar"></div><div class="rq-body"><div class="rq-name">${esc(m.reply_to.sender_name)}</div><div class="rq-text">${esc(m.reply_to.content || '')}</div></div></div>`;
      }

      const tick = isMine && !m.is_deleted ? `<span class="msg-tick"><i class="fas fa-check-double" style="${m.is_read?'color:#53bdeb':''}"></i></span>` : '';
      const editedLbl = m.edited_at && !m.is_deleted ? `<span class="msg-edited">${rtl?'معدّل':'edited'}</span>` : '';
      const avatar = !isMine ? `<div class="msg-avatar">${m.sender_avatar?`<img src="${m.sender_avatar}">`:`<span>${escHtml((m.sender_name||'?').substr(0,1).toUpperCase())}</span>`}</div>` : '';

      let reactionsHtml = '';
      if (m.reactions && Object.keys(m.reactions).length) {
        reactionsHtml = '<div class="msg-reactions">' +
          Object.entries(m.reactions).map(([e,u]) => `<span class="reaction-chip">${escHtml(e)} <small>${u.length}</small></span>`).join('') +
          '</div>';
      }

      const isStarred = (this._starredCache && this._starredCache.has(m.id)) || m.is_starred;
      const editAct = (isMine && !m.is_deleted && m.message_type === 'text') ? `<li><button class="dropdown-item" onclick="ChatApp.editMessage(${m.id})"><i class="fas fa-pen me-2"></i>${rtl?'تعديل':'Edit'}</button></li>` : '';
      const pinAct = !m.is_deleted ? `<li><button class="dropdown-item" onclick="ChatApp.togglePin(${m.id})"><i class="fas fa-thumbtack me-2 text-icmp"></i>${m.is_pinned?(rtl?'إلغاء التثبيت':'Unpin'):(rtl?'تثبيت':'Pin')}</button></li>` : '';
      const starAct = !m.is_deleted ? `<li><button class="dropdown-item" onclick="ChatApp.toggleStar(${m.id})"><i class="fas fa-star me-2 text-warning"></i>${isStarred?(rtl?'إلغاء التنجيم':'Unstar'):(rtl?'تنجيم':'Star')}</button></li>` : '';
      const fwdAct = !m.is_deleted ? `<li><button class="dropdown-item" onclick="ChatApp.openForward(${m.id})"><i class="fas fa-share-from-square me-2 text-info"></i>${rtl?'تمرير':'Forward'}</button></li>` : '';
      const cpyAct = (!m.is_deleted && m.content) ? `<li><button class="dropdown-item" onclick="ChatApp.copyMessage(${m.id})"><i class="fas fa-copy me-2 text-secondary"></i>${rtl?'نسخ':'Copy'}</button></li>` : '';
      const delLi = (isMine && !m.is_deleted) ? `<li><hr class="dropdown-divider"></li><li><button class="dropdown-item text-danger" onclick="ChatApp.deleteMessage(${m.id})"><i class="fas fa-trash me-2"></i>${rtl?'حذف':'Delete'}</button></li>` : '';
      const menuItems = `${cpyAct}${editAct}${starAct}${fwdAct}${pinAct}${delLi}`;
      const delAct = (!m.is_deleted) ? `<div class="dropdown d-inline-block"><button class="msg-action-btn" data-bs-toggle="dropdown"><i class="fas fa-ellipsis-vertical"></i></button><ul class="dropdown-menu">${menuItems}</ul></div>` : '';

      const bubbleClass = `msg-bubble ${m.is_deleted?'is-deleted':''} ${m.is_pinned?'is-pinned':''} ${(m.message_type==='image'||m.message_type==='video')?'media':''}`;
      const rowStarred = isStarred ? 'is-starred' : '';

      return `<div class="msg-row ${isMine?'mine':'theirs'} ${rowStarred}" data-msg-id="${m.id}" data-sender-id="${m.sender_id||0}">
        ${avatar}
        <div class="${bubbleClass}">
          ${replyHtml}${bodyHtml}
          <div class="msg-meta">${editedLbl}<span class="msg-time">${m.time_label}</span>${tick}</div>
          ${reactionsHtml}
          <div class="msg-actions">
            <button class="msg-action-btn" onclick="ChatApp.showReactionPicker(${m.id}, this)"><i class="far fa-face-smile"></i></button>
            <button class="msg-action-btn" onclick="ChatApp.startReply(${m.id})"><i class="fas fa-reply"></i></button>
            ${delAct}
          </div>
        </div>
      </div>`;
    },

    pickFile(accept) {
      const fi = document.getElementById('fileInput');
      fi.accept = accept || '*/*';
      fi.click();
    },

    takePhoto() {
      const fi = document.getElementById('fileInput');
      fi.accept = 'image/*';
      fi.setAttribute('capture', 'environment');
      fi.click();
      setTimeout(() => fi.removeAttribute('capture'), 1000);
    },

    attachFile(file) {
      this.pendingFile = file;
      const prev = document.getElementById('attachPreview');
      document.getElementById('attachName').textContent = file.name;
      document.getElementById('attachSize').textContent = (file.size / 1024).toFixed(1) + ' KB';
      prev.style.display = 'flex';
    },

    clearAttach() {
      this.pendingFile = null;
      document.getElementById('attachPreview').style.display = 'none';
      document.getElementById('fileInput').value = '';
    },

    startReply(msgId) {
      const row = document.querySelector(`.msg-row[data-msg-id="${msgId}"]`);
      if (!row) return;
      this.replyToId = msgId;
      const text = row.querySelector('.msg-text')?.textContent
                 || (row.querySelector('.msg-image')?'📷 صورة':'')
                 || (row.querySelector('.msg-video')?'🎥 فيديو':'')
                 || (row.querySelector('.msg-audio')?'🎤 صوت':'')
                 || (row.querySelector('.msg-file')?'📎 ملف':'');
      const sender = row.querySelector('.msg-avatar span')?.textContent || (document.documentElement.dir==='rtl'?'أنت':'You');
      document.getElementById('replyName').textContent = sender;
      document.getElementById('replyText').textContent = text;
      document.getElementById('replyPreview').style.display = 'flex';
      document.getElementById('messageInput').focus();
    },

    clearReply() {
      this.replyToId = null;
      document.getElementById('replyPreview').style.display = 'none';
    },

    async send() {
      if (this.isSending) return;
      const input = document.getElementById('messageInput');
      if (!input) return;
      const content = input.value.trim();
      if (!content && !this.pendingFile) return;

      this.isSending = true;
      const sendBtn = document.getElementById('sendBtn');
      if (sendBtn) sendBtn.disabled = true;

      const fd = new FormData();
      if (content) fd.append('content', content);
      if (this.pendingFile) fd.append('file', this.pendingFile);
      if (this.replyToId) fd.append('reply_to_id', this.replyToId);

      const savedText = input.value;
      input.value = '';
      input.style.height = 'auto';

      try {
        const r = await chatFetch(`/chat/${this.consultationId}/send`, { method: 'POST', body: fd });
        const data = await r.json();
        if (!r.ok) {
          input.value = savedText;
          if (window.icmpToast) {
            window.icmpToast('danger', data.error || (document.documentElement.dir === 'rtl' ? 'فشل الإرسال' : 'Send failed'));
          } else {
            alert(data.error || 'فشل الإرسال');
          }
          return;
        }
        this.appendMessage(data.message);
        if (data.message.id > this.lastMsgId) this.lastMsgId = data.message.id;
        this.clearReply();
        this.clearAttach();
        this.scrollToBottom(true);
      } catch (e) {
        input.value = savedText;
        if (window.icmpToast) {
          window.icmpToast('danger', document.documentElement.dir === 'rtl' ? 'خطأ في الاتصال' : 'Connection error');
        } else {
          alert('خطأ في الاتصال');
        }
      } finally {
        this.isSending = false;
        if (sendBtn) sendBtn.disabled = false;
        input.focus();
      }
    },

    scrollToBottom(force) {
      const cont = document.getElementById('chatMessages');
      if (!cont) return;
      // only auto-scroll if user is near bottom OR force
      const nearBottom = cont.scrollHeight - cont.scrollTop - cont.clientHeight < 200;
      if (force || nearBottom) {
        cont.scrollTop = cont.scrollHeight;
      }
    },

    scrollToMsg(id) {
      const row = document.querySelector(`.msg-row[data-msg-id="${id}"]`);
      if (row) {
        row.scrollIntoView({ behavior: 'smooth', block: 'center' });
        row.style.transition = 'background .3s';
        row.style.background = 'rgba(255,235,59,.3)';
        setTimeout(() => row.style.background = '', 1500);
      }
    },

    showReactionPicker(msgId, anchor) {
      // Remove existing pickers
      document.querySelectorAll('.reaction-picker').forEach(p => p.remove());
      const emojis = ['👍','❤️','😂','😮','😢','🙏'];
      const picker = document.createElement('div');
      picker.className = 'reaction-picker';
      picker.innerHTML = emojis.map(e => `<button data-e="${e}">${e}</button>`).join('');
      document.body.appendChild(picker);
      const rect = anchor.getBoundingClientRect();
      picker.style.top = (rect.top - 50) + 'px';
      picker.style.left = (rect.left - 80) + 'px';
      picker.querySelectorAll('button').forEach(b => {
        b.addEventListener('click', async () => {
          const fd = new FormData();
          fd.append('emoji', b.dataset.e);
          await chatFetch(`/chat/message/${msgId}/react`, { method: 'POST', body: fd });
          picker.remove();
          this.poll();
        });
      });
      setTimeout(() => {
        document.addEventListener('click', function rm(e) {
          if (!picker.contains(e.target)) { picker.remove(); document.removeEventListener('click', rm); }
        });
      }, 50);
    },

    async editMessage(msgId) {
      const row = document.querySelector(`.msg-row[data-msg-id="${msgId}"]`);
      const old = row.querySelector('.msg-text')?.textContent || '';
      const next = prompt(document.documentElement.dir==='rtl'?'تعديل الرسالة:':'Edit message:', old);
      if (next === null || next.trim() === '' || next === old) return;
      const fd = new FormData();
      fd.append('content', next.trim());
      const r = await chatFetch(`/chat/message/${msgId}/edit`, { method: 'POST', body: fd });
      const data = await r.json();
      if (r.ok) {
        const txt = row.querySelector('.msg-text');
        if (txt) txt.textContent = next.trim();
        let edited = row.querySelector('.msg-edited');
        if (!edited) {
          edited = document.createElement('span');
          edited.className = 'msg-edited';
          edited.textContent = document.documentElement.dir==='rtl'?'معدّل':'edited';
          row.querySelector('.msg-meta').prepend(edited);
        }
      }
    },

    async deleteMessage(msgId) {
      if (!confirm(document.documentElement.dir==='rtl'?'حذف هذه الرسالة؟':'Delete this message?')) return;
      const r = await chatFetch(`/chat/message/${msgId}/delete`, { method: 'POST' });
      if (r.ok) this.poll();
    },

    async startRecording() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        this.recordedChunks = [];
        const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : '';
        this.mediaRecorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
        this.mediaRecorder.ondataavailable = (e) => { if (e.data.size > 0) this.recordedChunks.push(e.data); };
        this.mediaRecorder.onstop = () => { stream.getTracks().forEach(t => t.stop()); };
        this.mediaRecorder.start();
        this.recordStart = Date.now();
        document.getElementById('recordOverlay').style.display = 'flex';
        this.recordTimer = setInterval(() => {
          const sec = Math.floor((Date.now() - this.recordStart) / 1000);
          const mm = String(Math.floor(sec / 60)).padStart(2, '0');
          const ss = String(sec % 60).padStart(2, '0');
          document.getElementById('recTime').textContent = `${mm}:${ss}`;
        }, 250);
      } catch (e) {
        alert(document.documentElement.dir==='rtl'?'يرجى السماح باستخدام الميكروفون':'Please allow microphone access');
      }
    },

    cancelRecording() {
      if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') this.mediaRecorder.stop();
      this.recordedChunks = [];
      clearInterval(this.recordTimer);
      document.getElementById('recordOverlay').style.display = 'none';
    },

    stopRecording(send) {
      if (!this.mediaRecorder || this.mediaRecorder.state === 'inactive') return;
      const duration = (Date.now() - this.recordStart) / 1000;
      this.mediaRecorder.addEventListener('stop', async () => {
        clearInterval(this.recordTimer);
        document.getElementById('recordOverlay').style.display = 'none';
        if (!send || this.recordedChunks.length === 0) return;
        const blob = new Blob(this.recordedChunks, { type: 'audio/webm' });
        const fd = new FormData();
        fd.append('file', blob, `voice_${Date.now()}.webm`);
        fd.append('is_voice', '1');
        fd.append('duration', String(duration.toFixed(1)));
        try {
          const r = await chatFetch(`/chat/${this.consultationId}/send`, { method: 'POST', body: fd });
          const data = await r.json();
          if (r.ok) { this.appendMessage(data.message); this.lastMsgId = Math.max(this.lastMsgId, data.message.id); this.scrollToBottom(true); }
        } catch (e) {}
      }, { once: true });
      this.mediaRecorder.stop();
    },

    openLightbox(type, url) {
      const lb = document.getElementById('chatLightbox');
      const c = document.getElementById('lbContent');
      c.innerHTML = type === 'video' ? `<video src="${url}" controls autoplay></video>` : `<img src="${url}" alt="">`;
      lb.classList.add('open');
    },

    closeLightbox(e) {
      if (e && e.target.closest('.lb-content img, .lb-content video')) return;
      document.getElementById('chatLightbox').classList.remove('open');
      document.getElementById('lbContent').innerHTML = '';
    },
  };

  window.ChatApp = ChatApp;
  window.chatFetch = chatFetch;
  document.addEventListener('DOMContentLoaded', () => ChatApp.init());
})();
const chatFetch = window.chatFetch;

// ============================================================
// Extended innovations: pin, voice-to-text, smart replies, groups
// ============================================================
Object.assign(ChatApp, {

  async togglePin(msgId) {
    try {
      const r = await chatFetch(`/chat/message/${msgId}/pin`, { method: 'POST' });
      const d = await r.json();
      if (!r.ok) return;
      const bubble = document.querySelector(`.msg-row[data-msg-id="${msgId}"] .msg-bubble`);
      if (bubble) bubble.classList.toggle('is-pinned', !!d.is_pinned);
      this.refreshPinnedBar();
      if (window.icmpToast) window.icmpToast(
        d.is_pinned ? (document.documentElement.dir==='rtl'?'تم التثبيت':'Pinned')
                     : (document.documentElement.dir==='rtl'?'تم إلغاء التثبيت':'Unpinned'),
        '', { icon: 'thumbtack', duration: 2000 });
    } catch (e) {}
  },

  refreshPinnedBar() {
    const bar = document.getElementById('pinnedBar');
    if (!bar) return;
    const pinned = document.querySelectorAll('#chatMessages .msg-bubble.is-pinned');
    if (!pinned.length) { bar.style.display = 'none'; return; }
    const last = pinned[pinned.length - 1];
    const text = last.querySelector('.msg-text')?.textContent
              || (last.querySelector('.msg-image') ? '📷 صورة' : '')
              || (last.querySelector('.msg-video') ? '🎥 فيديو' : '')
              || (last.querySelector('.msg-audio') ? '🎤 صوت' : '')
              || (last.querySelector('.msg-file') ? '📎 ملف' : '');
    document.getElementById('pinnedText').textContent = text.substring(0, 80);
    document.getElementById('pinnedCount').textContent = pinned.length;
    bar.style.display = 'flex';
  },

  scrollToFirstPinned() {
    const pinned = document.querySelectorAll('#chatMessages .msg-bubble.is-pinned');
    if (!pinned.length) return;
    const row = pinned[pinned.length - 1].closest('.msg-row');
    if (row) this.scrollToMsg(parseInt(row.dataset.msgId, 10));
  },

  // ------- Voice-to-Text (Web Speech API) -------
  bindVoiceInput() {
    const btn = document.getElementById('voiceInputBtn');
    if (!btn) return;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      btn.style.display = 'none';
      return;
    }
    const rec = new SR();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = (document.documentElement.dir === 'rtl') ? 'ar-SA' : 'en-US';
    let active = false;
    let baseText = '';

    rec.onresult = (e) => {
      const input = document.getElementById('messageInput');
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) baseText += e.results[i][0].transcript + ' ';
        else interim += e.results[i][0].transcript;
      }
      input.value = (baseText + interim).trim();
      input.dispatchEvent(new Event('input'));
    };
    rec.onend = () => { if (active) { try { rec.start(); } catch(e) {} } };
    rec.onerror = () => { stop(); };

    const start = () => {
      active = true;
      baseText = document.getElementById('messageInput').value.trim();
      if (baseText) baseText += ' ';
      try { rec.start(); } catch (e) {}
      btn.classList.add('recording');
      btn.innerHTML = '<i class="fas fa-stop"></i><span class="voice-status">' +
        (document.documentElement.dir==='rtl' ? 'استمع... تكلم الآن' : 'Listening... speak now') + '</span>';
    };
    const stop = () => {
      active = false;
      try { rec.stop(); } catch (e) {}
      btn.classList.remove('recording');
      btn.innerHTML = '<i class="fas fa-keyboard"></i>';
    };
    btn.addEventListener('click', () => { active ? stop() : start(); });
  },

  // ------- Smart Replies -------
  async loadSmartReplies() {
    if (!this.consultationId) return;
    const box = document.getElementById('smartReplies');
    if (!box) return;
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/smart-replies`);
      if (!r.ok) return;
      const d = await r.json();
      if (!d.suggestions || !d.suggestions.length) { box.style.display = 'none'; return; }
      box.innerHTML = d.suggestions.map(s =>
        `<button type="button" class="smart-reply-chip" data-text="${escHtml(s)}"><i class="fas fa-wand-magic-sparkles"></i>${escHtml(s)}</button>`
      ).join('');
      box.style.display = 'flex';
      box.querySelectorAll('.smart-reply-chip').forEach(b => b.addEventListener('click', () => {
        const inp = document.getElementById('messageInput');
        inp.value = b.dataset.text;
        inp.dispatchEvent(new Event('input'));
        inp.focus();
        box.style.display = 'none';
      }));
    } catch (e) {}
  },

  // ------- Groups -------
  async openCreateGroup() {
    const modal = document.getElementById('createGroupModal');
    if (!modal) return;
    new bootstrap.Modal(modal).show();
    // Load contacts
    const list = document.getElementById('contactsList');
    list.innerHTML = '<div class="text-center text-muted p-3"><i class="fas fa-spinner fa-spin"></i></div>';
    try {
      const r = await chatFetch('/chat/contacts');
      const d = await r.json();
      list.innerHTML = (d.contacts || []).map(c => `
        <label class="contact-item">
          <input type="checkbox" name="members[]" value="${c.id}" class="form-check-input me-2">
          <div class="contact-avatar">${escHtml((c.name||'?')[0].toUpperCase())}</div>
          <div class="flex-grow-1">
            <div class="fw-bold">${escHtml(c.name)}</div>
            <div class="small text-muted">${c.email ? escHtml(c.email) + ' · ' : ''}<span class="badge bg-light text-dark">${escHtml(c.role)}</span></div>
          </div>
        </label>`).join('') || '<div class="text-center text-muted p-3">لا يوجد جهات اتصال</div>';
    } catch (e) {
      list.innerHTML = '<div class="text-danger p-3">فشل تحميل جهات الاتصال</div>';
    }
  },

  async submitCreateGroup() {
    const form = document.getElementById('createGroupForm');
    const name = form.querySelector('[name=name]').value.trim();
    if (!name) { alert('اكتب اسم المجموعة'); return; }
    const fd = new FormData(form);
    try {
      const r = await chatFetch('/chat/groups/new', { method: 'POST', body: fd });
      const d = await r.json();
      if (!r.ok) { alert(d.error || 'فشل الإنشاء'); return; }
      window.location.href = d.redirect;
    } catch (e) { alert('خطأ في الاتصال'); }
  },

  async openGroupInfo() {
    if (!this.consultationId) return;
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/group/info`);
      const d = await r.json();
      if (!d.is_group) {
        if (window.icmpToast) icmpToast('غير متاح', 'هذه ليست مجموعة', { icon: 'circle-info' });
        return;
      }
      document.getElementById('giName').textContent = d.name || '-';
      document.getElementById('giDesc').textContent = d.description || '';
      document.getElementById('giCount').textContent = d.member_count;
      document.getElementById('giInvite').value = d.invite_url;
      const ml = document.getElementById('giMembers');
      ml.innerHTML = d.participants.map(p => `
        <div class="contact-item">
          <div class="contact-avatar">${escHtml((p.name||'?')[0].toUpperCase())}</div>
          <div class="flex-grow-1">
            <div class="fw-bold">${escHtml(p.name)}</div>
            <div class="small text-muted">${p.role === 'admin' || p.is_creator ? '👑 مشرف' : 'عضو'}</div>
          </div>
        </div>`).join('');
      const qr = document.getElementById('giQR');
      qr.src = d.invite_qr;
      new bootstrap.Modal(document.getElementById('groupInfoModal')).show();
    } catch (e) {}
  },

  copyInviteLink() {
    const inp = document.getElementById('giInvite');
    inp.select();
    navigator.clipboard.writeText(inp.value).then(() => {
      if (window.icmpToast) icmpToast(
        document.documentElement.dir==='rtl'?'تم النسخ':'Copied',
        document.documentElement.dir==='rtl'?'رابط الدعوة في الحافظة':'Invite link in clipboard',
        { icon: 'check' });
    });
  },

  shareInviteLink() {
    const url = document.getElementById('giInvite').value;
    if (navigator.share) {
      navigator.share({ title: 'انضم لمجموعة ICMP', text: 'انضم إلى محادثتنا في ICMP', url: url });
    } else {
      this.copyInviteLink();
    }
  },

  async leaveGroup() {
    if (!confirm(document.documentElement.dir==='rtl'?'هل أنت متأكد من مغادرة المجموعة؟':'Leave this group?')) return;
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/group/leave`, { method: 'POST' });
      const d = await r.json();
      if (d.redirect) window.location.href = d.redirect;
    } catch (e) {}
  },

  async regenInviteLink() {
    if (!confirm(document.documentElement.dir==='rtl'?'سيُلغى الرابط القديم. متابعة؟':'Old link will be revoked. Continue?')) return;
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/group/regen-link`, { method: 'POST' });
      const d = await r.json();
      if (d.invite_url) {
        document.getElementById('giInvite').value = d.invite_url;
        document.getElementById('giQR').src = `https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=${encodeURIComponent(d.invite_url)}`;
        if (window.icmpToast) icmpToast('تم', 'تم إنشاء رابط جديد', { icon: 'check' });
      }
    } catch (e) {}
  },
});

/* ============================================================
   ✨ ADVANCED CHAT FEATURES
   AI tools / Star / Forward / Insights / Wallpapers / Mute
   ============================================================ */
Object.assign(ChatApp, {
  _starredCache: new Set(),
  _forwardMsgId: null,
  _aiOutputText: '',
  _hourChart: null, _typeChart: null, _senderChart: null,

  isRTL() { return document.documentElement.dir === 'rtl'; },

  // ---------------- AI Composer Tools ----------------
  async aiTranslate(target) {
    const input = document.getElementById('messageInput');
    const text = (input?.value || '').trim();
    if (!text) { window.icmpToast && icmpToast(this.isRTL()?'الحقل فارغ':'Composer is empty', '', { icon:'info' }); return; }
    this._aiOpen(this.isRTL()?'الترجمة':'Translation');
    try {
      const r = await chatFetch('/chat/ai/translate', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ text, target })
      });
      const d = await r.json();
      this._aiSetOutput(d.translation || d.error || '—');
      if (!r.ok) this._aiHideUse();
    } catch (e) { this._aiSetOutput('Error'); }
  },

  async aiRewrite(style) {
    const input = document.getElementById('messageInput');
    const text = (input?.value || '').trim();
    if (!text) { window.icmpToast && icmpToast(this.isRTL()?'الحقل فارغ':'Composer is empty', '', { icon:'info' }); return; }
    const titles = { formal:'إعادة صياغة رسمية', friendly:'إعادة صياغة ودودة', concise:'صياغة مختصرة', expand:'صياغة مفصّلة' };
    this._aiOpen(this.isRTL() ? (titles[style]||'إعادة صياغة') : ('Rewrite — '+style));
    try {
      const r = await chatFetch('/chat/ai/rewrite', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ text, style })
      });
      const d = await r.json();
      this._aiSetOutput(d.rewrite || d.error || '—');
      if (!r.ok) this._aiHideUse();
    } catch (e) { this._aiSetOutput('Error'); }
  },

  async aiSuggestReplies() {
    if (!this.consultationId) return;
    this._aiOpen(this.isRTL()?'ردود مقترحة':'Suggested replies');
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/ai/suggest`, { method:'POST' });
      const d = await r.json();
      const list = (d.suggestions||[]).map(s =>
        `<button type="button" class="ai-suggest-pill" onclick="ChatApp._aiUseDirect(this.dataset.txt)" data-txt="${escHtml(s)}">${escHtml(s)}</button>`
      ).join('');
      this._aiSetOutput(list || escHtml(d.error || '—'), /*html*/true);
      const btn = document.getElementById('aiUseBtn'); if (btn) btn.style.display='none';
    } catch (e) { this._aiSetOutput('Error'); }
  },

  async aiSummary() {
    if (!this.consultationId) return;
    this._aiOpen(this.isRTL()?'ملخص المحادثة':'Conversation summary');
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/summary`, { method:'POST' });
      const d = await r.json();
      this._aiSetOutput(d.summary || d.error || '—');
      const btn = document.getElementById('aiUseBtn'); if (btn) btn.style.display='none';
    } catch (e) { this._aiSetOutput('Error'); }
  },

  _aiHideUse() {
    const btn = document.getElementById('aiUseBtn'); if (btn) btn.style.display = 'none';
  },

  _aiOpen(title) {
    document.getElementById('aiOutputTitle').textContent = title;
    const body = document.getElementById('aiOutputBody');
    body.innerHTML = `<div class="text-center text-muted py-4"><i class="fas fa-spinner fa-spin fa-2x"></i><div class="small mt-2">${this.isRTL()?'يفكر الذكاء الاصطناعي...':'AI thinking...'}</div></div>`;
    const btn = document.getElementById('aiUseBtn'); if (btn) btn.style.display='';
    new bootstrap.Modal(document.getElementById('aiOutputModal')).show();
  },

  _aiSetOutput(text, isHtml) {
    this._aiOutputText = isHtml ? '' : text;
    const body = document.getElementById('aiOutputBody');
    if (isHtml) body.innerHTML = '<div class="ai-suggest-wrap">'+text+'</div>';
    else body.textContent = text;
  },

  aiCopyOutput() {
    const txt = this._aiOutputText || document.getElementById('aiOutputBody').textContent || '';
    navigator.clipboard?.writeText(txt);
    window.icmpToast && icmpToast(this.isRTL()?'تم النسخ':'Copied', '', { icon:'success' });
  },

  aiUseOutput() {
    const txt = this._aiOutputText || document.getElementById('aiOutputBody').textContent || '';
    if (!txt) return;
    const input = document.getElementById('messageInput');
    if (input) { input.value = txt; input.focus(); input.dispatchEvent(new Event('input')); }
    bootstrap.Modal.getInstance(document.getElementById('aiOutputModal'))?.hide();
  },

  _aiUseDirect(txt) {
    const input = document.getElementById('messageInput');
    if (input) { input.value = txt; input.focus(); input.dispatchEvent(new Event('input')); }
    bootstrap.Modal.getInstance(document.getElementById('aiOutputModal'))?.hide();
  },

  // ---------------- Star Messages ----------------
  async toggleStar(msgId) {
    try {
      const r = await chatFetch(`/chat/message/${msgId}/star`, { method:'POST' });
      const d = await r.json();
      const row = document.querySelector(`.msg-row[data-msg-id="${msgId}"]`);
      if (row) row.classList.toggle('is-starred', !!d.starred);
      if (!this._starredCache) this._starredCache = new Set();
      if (d.starred) this._starredCache.add(msgId); else this._starredCache.delete(msgId);
      window.icmpToast && icmpToast(d.starred ? (this.isRTL()?'تم التنجيم':'Starred') : (this.isRTL()?'أُلغي التنجيم':'Unstarred'), '', { icon:'success' });
    } catch (e) {}
  },

  async _loadStarredIds() {
    try {
      const r = await chatFetch('/chat/starred');
      const d = await r.json();
      this._starredCache = new Set((d.items||[]).filter(i => i.conversation_id === this.consultationId).map(i => i.id));
      this._starredCache.forEach(id => {
        const row = document.querySelector(`.msg-row[data-msg-id="${id}"]`);
        if (row) row.classList.add('is-starred');
      });
    } catch (e) {}
  },

  // Voice message playback speed cycling (1x → 1.5x → 2x → 1x)
  cycleAudioSpeed(btn) {
    const audio = btn.parentElement.querySelector('audio');
    if (!audio) return;
    const speeds = [1, 1.5, 2];
    const cur = audio.playbackRate || 1;
    const idx = (speeds.indexOf(cur) + 1) % speeds.length;
    audio.playbackRate = speeds[idx];
    btn.textContent = speeds[idx] + 'x';
  },

  // Scroll-to-bottom floating button
  _setupScrollBtn() {
    const cont = document.getElementById('chatMessages');
    if (!cont) return;
    const btn = document.createElement('button');
    btn.className = 'scroll-bottom-fab';
    btn.innerHTML = '<i class="fas fa-arrow-down"></i><span class="sb-badge" style="display:none">0</span>';
    btn.onclick = () => { this.scrollToBottom(true); btn.classList.remove('show'); btn.querySelector('.sb-badge').style.display='none'; btn.querySelector('.sb-badge').textContent='0'; };
    cont.parentElement.appendChild(btn);
    cont.addEventListener('scroll', () => {
      const nearBottom = (cont.scrollHeight - cont.scrollTop - cont.clientHeight) < 120;
      btn.classList.toggle('show', !nearBottom);
      if (nearBottom) { btn.querySelector('.sb-badge').style.display='none'; btn.querySelector('.sb-badge').textContent='0'; }
    });
  },

  // Drag-and-drop file upload onto messages area
  _setupDragDrop() {
    const cont = document.getElementById('chatMessages');
    if (!cont) return;
    const overlay = document.createElement('div');
    overlay.className = 'dropzone-overlay';
    overlay.innerHTML = `<div class="dz-inner"><i class="fas fa-cloud-arrow-up fa-3x mb-2"></i><div>${this.isRTL()?'أفلت الملف هنا للإرسال':'Drop file here to send'}</div></div>`;
    cont.parentElement.appendChild(overlay);
    let counter = 0;
    ['dragenter','dragover'].forEach(ev => cont.parentElement.addEventListener(ev, e => { e.preventDefault(); counter++; overlay.classList.add('show'); }));
    ['dragleave','dragend'].forEach(ev => cont.parentElement.addEventListener(ev, e => { e.preventDefault(); counter=Math.max(0,counter-1); if (!counter) overlay.classList.remove('show'); }));
    cont.parentElement.addEventListener('drop', e => {
      e.preventDefault(); counter = 0; overlay.classList.remove('show');
      const f = e.dataTransfer?.files?.[0];
      if (f) this.attachFile(f);
    });
  },

  async openStarred() {
    new bootstrap.Modal(document.getElementById('starredModal')).show();
    const body = document.getElementById('starredBody');
    body.innerHTML = '<div class="text-center text-muted py-4"><i class="fas fa-spinner fa-spin"></i></div>';
    try {
      const r = await chatFetch('/chat/starred');
      const d = await r.json();
      if (!d.items?.length) {
        body.innerHTML = `<div class="text-center text-muted py-5"><i class="fas fa-star fa-2x mb-2 opacity-50"></i><div>${this.isRTL()?'لا توجد رسائل منجّمة بعد':'No starred messages yet'}</div></div>`;
        return;
      }
      body.innerHTML = d.items.map(m => `
        <a href="/chat/${m.conversation_id}" class="starred-item">
          <div class="starred-meta">
            <span class="starred-conv"><i class="fas fa-${m.is_group?'users':'user'} me-1"></i>${this._esc(m.conversation_title||'')}</span>
            <span class="starred-date">${m.created_at?new Date(m.created_at).toLocaleString():''}</span>
          </div>
          <div class="starred-text">${this._esc((m.content||'['+(m.message_type||'media')+']').slice(0,200))}</div>
        </a>
      `).join('');
    } catch (e) {
      body.innerHTML = '<div class="text-danger small">Error</div>';
    }
  },

  _esc(s) { return String(s||'').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); },

  // ---------------- Forward Message ----------------
  async openForward(msgId) {
    this._forwardMsgId = msgId;
    new bootstrap.Modal(document.getElementById('forwardModal')).show();
    const list = document.getElementById('forwardList');
    // Pull conv list from sidebar DOM (already loaded for this user)
    const items = Array.from(document.querySelectorAll('#convList .conv-item'))
      .filter(el => el.dataset.consultId || el.dataset.consultid || el.getAttribute('data-consult-id'));
    if (!items.length) { list.innerHTML = '<div class="text-muted small p-2">'+(this.isRTL()?'لا توجد محادثات':'No conversations')+'</div>'; return; }
    list.innerHTML = items.map(el => {
      const id = el.dataset.consultId || el.dataset.consultid || el.getAttribute('data-consult-id');
      const name = (el.querySelector('.conv-name')?.textContent || 'Chat').trim();
      const ava  = el.querySelector('.conv-avatar img')?.src || '';
      return `<label class="forward-item">
        <input type="checkbox" value="${id}">
        ${ava ? `<img class="conv-avatar-sm" src="${ava}" alt="">` : `<span class="conv-avatar-sm bg-icmp"><i class="fas fa-comment text-white"></i></span>`}
        <span class="forward-name">${this._esc(name)}</span>
      </label>`;
    }).join('');
  },

  async submitForward() {
    const ids = Array.from(document.querySelectorAll('#forwardList input:checked')).map(i => i.value);
    if (!ids.length || !this._forwardMsgId) return;
    try {
      const r = await chatFetch(`/chat/message/${this._forwardMsgId}/forward`, {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ target_ids: ids })
      });
      const d = await r.json();
      bootstrap.Modal.getInstance(document.getElementById('forwardModal'))?.hide();
      window.icmpToast && icmpToast((this.isRTL()?'تم تمرير الرسالة إلى ':'Forwarded to ')+(d.sent||0), '', { icon:'success' });
    } catch (e) {}
  },

  copyMessage(msgId) {
    const el = document.querySelector(`.msg-row[data-msg-id="${msgId}"] .msg-text`);
    const txt = (el?.innerText || '').trim();
    if (!txt) return;
    navigator.clipboard?.writeText(txt);
    window.icmpToast && icmpToast(this.isRTL()?'تم النسخ':'Copied', '', { icon:'success' });
  },

  // ---------------- Insights ----------------
  async openInsights() {
    if (!this.consultationId) return;
    new bootstrap.Modal(document.getElementById('insightsModal')).show();
    try {
      const r = await chatFetch(`/chat/${this.consultationId}/insights`);
      const d = await r.json();
      const rtl = this.isRTL();
      const fmtSec = (s) => s < 60 ? s+'s' : (s < 3600 ? Math.round(s/60)+'m' : Math.round(s/3600)+'h');
      document.getElementById('insightsKpis').innerHTML = `
        <div class="col-6 col-md-3"><div class="ins-kpi"><div class="kpi-num">${d.total||0}</div><div class="kpi-lbl">${rtl?'إجمالي الرسائل':'Total messages'}</div></div></div>
        <div class="col-6 col-md-3"><div class="ins-kpi"><div class="kpi-num">${d.peak_hour||0}:00</div><div class="kpi-lbl">${rtl?'ساعة الذروة':'Peak hour'}</div></div></div>
        <div class="col-6 col-md-3"><div class="ins-kpi"><div class="kpi-num">${fmtSec(d.avg_response_seconds||0)}</div><div class="kpi-lbl">${rtl?'متوسط وقت الرد':'Avg response'}</div></div></div>
        <div class="col-6 col-md-3"><div class="ins-kpi"><div class="kpi-num">${(d.by_type?.image||0)+(d.by_type?.video||0)+(d.by_type?.file||0)+(d.by_type?.audio||0)}</div><div class="kpi-lbl">${rtl?'مرفقات':'Attachments'}</div></div></div>
      `;
      // charts
      if (window.Chart) {
        const Cmn = { plugins:{legend:{display:false}}, scales:{y:{beginAtZero:true,ticks:{precision:0}}} };
        this._hourChart?.destroy();
        this._hourChart = new Chart(document.getElementById('insightsHourChart'), {
          type: 'line',
          data: { labels: Array.from({length:24},(_,i)=>i+'h'),
                  datasets: [{ data: d.by_hour||[], borderColor: '#6c4ad9', backgroundColor:'rgba(108,74,217,.15)', fill:true, tension:.35, pointRadius:0 }]},
          options: Cmn
        });
        this._typeChart?.destroy();
        this._typeChart = new Chart(document.getElementById('insightsTypeChart'), {
          type: 'doughnut',
          data: { labels: Object.keys(d.by_type||{}),
                  datasets: [{ data: Object.values(d.by_type||{}), backgroundColor: ['#6c4ad9','#0ea5e9','#10b981','#f59e0b','#ef4444'] }]},
          options: { plugins:{legend:{position:'bottom'}} }
        });
        this._senderChart?.destroy();
        this._senderChart = new Chart(document.getElementById('insightsSenderChart'), {
          type: 'bar',
          data: { labels: Object.keys(d.by_sender||{}),
                  datasets: [{ data: Object.values(d.by_sender||{}), backgroundColor:'#6c4ad9' }]},
          options: Cmn
        });
      }
    } catch (e) {}
  },

  // ---------------- Wallpaper ----------------
  openWallpaperPicker() {
    if (!this.consultationId) return;
    new bootstrap.Modal(document.getElementById('wallpaperModal')).show();
    document.querySelectorAll('.wp-tile').forEach(b => {
      b.onclick = () => this.applyWallpaper(b.dataset.wp);
    });
    const cur = localStorage.getItem('icmp_wp_'+this.consultationId) || 'default';
    document.querySelectorAll('.wp-tile').forEach(b => b.classList.toggle('active', b.dataset.wp === cur));
  },

  applyWallpaper(key) {
    if (!this.consultationId) return;
    localStorage.setItem('icmp_wp_'+this.consultationId, key);
    const cont = document.getElementById('chatMessages');
    if (cont) cont.dataset.wallpaper = key;
    document.querySelectorAll('.wp-tile').forEach(b => b.classList.toggle('active', b.dataset.wp === key));
    chatFetch(`/chat/${this.consultationId}/prefs`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ wallpaper: key })
    }).catch(()=>{});
  },

  // ---------------- Mute / Pin ----------------
  toggleMute() {
    if (!this.consultationId) return;
    const k = 'icmp_mute_'+this.consultationId;
    const on = localStorage.getItem(k) === '1';
    localStorage.setItem(k, on ? '0' : '1');
    chatFetch(`/chat/${this.consultationId}/prefs`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ is_muted: !on })
    }).catch(()=>{});
    window.icmpToast && icmpToast(!on ? (this.isRTL()?'تم كتم الإشعارات':'Muted') : (this.isRTL()?'أُلغي الكتم':'Unmuted'), '', { icon:'success' });
  },

  // Restore wallpaper on init
  _restoreWallpaper() {
    if (!this.consultationId) return;
    const cont = document.getElementById('chatMessages');
    const key = localStorage.getItem('icmp_wp_'+this.consultationId);
    if (cont && key) cont.dataset.wallpaper = key;
  },
});

// Hook into init to apply wallpaper + bonus features
const _origChatInit = ChatApp.init.bind(ChatApp);
ChatApp.init = function() {
  _origChatInit();
  this._restoreWallpaper();
  if (this.consultationId) {
    this._loadStarredIds();
    this._setupScrollBtn();
    this._setupDragDrop();
  }
};

// ============================================================
// 🚀 ADVANCED v2: Multi-select bulk actions + Audio speed + Online pulse
// ============================================================
Object.assign(ChatApp, {
  _selMode: false,
  _selected: new Set(),

  toggleSelectMode(force) {
    this._selMode = (typeof force === 'boolean') ? force : !this._selMode;
    document.body.classList.toggle('chat-select-mode', this._selMode);
    if (!this._selMode) {
      this._selected.clear();
      document.querySelectorAll('.msg-row.is-selected').forEach(r => r.classList.remove('is-selected'));
    }
    this._renderSelBar();
  },

  toggleMessageSelect(msgId) {
    msgId = String(msgId);
    const row = document.querySelector(`.msg-row[data-msg-id="${msgId}"]`);
    if (!row) return;
    if (this._selected.has(msgId)) { this._selected.delete(msgId); row.classList.remove('is-selected'); }
    else { this._selected.add(msgId); row.classList.add('is-selected'); }
    if (this._selected.size === 0) this.toggleSelectMode(false);
    else this._renderSelBar();
  },

  _renderSelBar() {
    let bar = document.getElementById('selBar');
    if (!this._selMode || this._selected.size === 0) { if (bar) bar.remove(); return; }
    const rtl = this.isRTL();
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'selBar';
      bar.className = 'sel-bar';
      document.body.appendChild(bar);
    }
    bar.innerHTML = `
      <button class="sb-btn" onclick="ChatApp.toggleSelectMode(false)" title="${rtl?'إلغاء':'Cancel'}"><i class="fas fa-times"></i></button>
      <span class="sb-count">${this._selected.size} ${rtl?'محدّد':'selected'}</span>
      <span class="sb-spacer"></span>
      <button class="sb-btn" onclick="ChatApp.bulkCopy()" title="${rtl?'نسخ':'Copy'}"><i class="fas fa-copy"></i></button>
      <button class="sb-btn" onclick="ChatApp.bulkForward()" title="${rtl?'توجيه':'Forward'}"><i class="fas fa-share"></i></button>
      <button class="sb-btn" onclick="ChatApp.bulkStar()" title="${rtl?'تنجيم':'Star'}"><i class="fas fa-star"></i></button>
      <button class="sb-btn danger" onclick="ChatApp.bulkDelete()" title="${rtl?'حذف':'Delete'}"><i class="fas fa-trash"></i></button>
    `;
  },

  bulkCopy() {
    const texts = [];
    this._selected.forEach(id => {
      const t = document.querySelector(`.msg-row[data-msg-id="${id}"] .msg-text`)?.textContent;
      if (t) texts.push(t.trim());
    });
    if (!texts.length) return;
    navigator.clipboard?.writeText(texts.join('\n\n'));
    window.icmpToast && icmpToast(this.isRTL()?'تم النسخ':'Copied', '', { icon:'success' });
    this.toggleSelectMode(false);
  },

  bulkForward() {
    if (!this._selected.size) return;
    this._bulkForwardIds = Array.from(this._selected);
    this.openForward(this._bulkForwardIds[0]);
  },

  async bulkStar() {
    for (const id of Array.from(this._selected)) { try { await this.toggleStar(id); } catch(e){} }
    this.toggleSelectMode(false);
  },

  async bulkDelete() {
    if (!this._selected.size) return;
    const rtl = this.isRTL();
    if (window.icmpConfirm) {
      const ok = await icmpConfirm(rtl?`حذف ${this._selected.size} رسالة؟`:`Delete ${this._selected.size} messages?`, rtl?'لا يمكن التراجع':'Cannot be undone');
      if (!ok) return;
    } else if (!confirm('Delete?')) return;
    for (const id of Array.from(this._selected)) { try { await this.deleteMessage(id); } catch(e){} }
    this.toggleSelectMode(false);
  },

  // ---------------- Audio playback speed ----------------
  _setupAudioSpeed() {
    document.addEventListener('click', (e) => {
      const btn = e.target.closest('.audio-speed-btn');
      if (!btn) return;
      e.preventDefault(); e.stopPropagation();
      const audio = btn.parentElement.querySelector('audio');
      if (!audio) return;
      const rates = [1, 1.5, 2, 0.75];
      const cur = parseFloat(btn.dataset.rate || '1');
      const next = rates[(rates.indexOf(cur) + 1) % rates.length];
      audio.playbackRate = next;
      btn.dataset.rate = next;
      btn.textContent = next + 'x';
    });
  },

  // Decorate every audio bubble with a speed pill on render
  _decorateAudio() {
    document.querySelectorAll('.msg-audio:not(.has-speed)').forEach(box => {
      box.classList.add('has-speed');
      const btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'audio-speed-btn'; btn.dataset.rate = '1'; btn.textContent = '1x';
      btn.title = this.isRTL()?'سرعة التشغيل':'Playback speed';
      box.appendChild(btn);
    });
  },

});

// Hook init: enable audio-speed delegation, mark online, decorate after each render tick
(function () {
  const _origInit2 = ChatApp.init.bind(ChatApp);
  ChatApp.init = function () {
    _origInit2();
    this._setupAudioSpeed();
    setInterval(() => { ChatApp._decorateAudio(); }, 1500);
  };
  // Long-press → enter select mode
  document.addEventListener('DOMContentLoaded', () => {
    let pressTimer = null;
    const start = (ev) => {
      const row = ev.target.closest('.msg-row[data-msg-id]');
      if (!row) return;
      pressTimer = setTimeout(() => {
        if (!ChatApp._selMode) ChatApp.toggleSelectMode(true);
        ChatApp.toggleMessageSelect(row.dataset.msgId);
      }, 500);
    };
    const cancel = () => { if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; } };
    document.addEventListener('mousedown', start);
    document.addEventListener('mouseup', cancel);
    document.addEventListener('mouseleave', cancel);
    document.addEventListener('touchstart', start, { passive: true });
    document.addEventListener('touchend', cancel);
    // Click in select mode = toggle selection (skip interactive elements)
    document.addEventListener('click', (ev) => {
      if (!ChatApp._selMode) return;
      if (ev.target.closest('button, a, input, select, textarea, audio, video, .lb-content, .lb-close, .dropdown-menu, .dropdown-item')) return;
      const row = ev.target.closest('.msg-row[data-msg-id]');
      if (!row) return;
      ev.preventDefault(); ev.stopPropagation();
      ChatApp.toggleMessageSelect(row.dataset.msgId);
    }, true);
  });
})();

// ============================================================
// 🚀 ULTRA FEATURES v3: Formatting, Draft, Scheduler, Templates,
//    Priority, Link Preview, Shortcut hints, Rich Reactions
// ============================================================
Object.assign(ChatApp, {
  _draftKey: null,

  // ── Draft autosave ────────────────────────────────────────
  _initDraft() {
    const inp = document.getElementById('messageInput');
    if (!inp || !this.consultationId) return;
    this._draftKey = 'icmp_draft_' + this.consultationId;
    const saved = localStorage.getItem(this._draftKey);
    if (saved) {
      inp.value = saved;
      inp.dispatchEvent(new Event('input'));
      const lbl = document.getElementById('draftLabel');
      if (lbl) lbl.classList.add('visible');
    }
    inp.addEventListener('input', () => {
      const v = inp.value.trim();
      localStorage.setItem(this._draftKey, inp.value);
      const lbl = document.getElementById('draftLabel');
      if (lbl) lbl.classList.toggle('visible', v.length > 0);
    });
  },

  _clearDraft() {
    if (this._draftKey) localStorage.removeItem(this._draftKey);
    const lbl = document.getElementById('draftLabel');
    if (lbl) lbl.classList.remove('visible');
  },

  // ── Message formatting insertion ─────────────────────────
  fmtInsert(type) {
    const inp = document.getElementById('messageInput');
    if (!inp) return;
    const start = inp.selectionStart, end = inp.selectionEnd;
    const sel = inp.value.slice(start, end);
    const markers = { bold: '*', italic: '_', strike: '~', code: '`' };
    const m = markers[type] || '';
    const before = inp.value.slice(0, start);
    const after  = inp.value.slice(end);
    if (sel) {
      inp.value = before + m + sel + m + after;
      inp.setSelectionRange(start + m.length, end + m.length);
    } else {
      inp.value = before + m + m + after;
      inp.setSelectionRange(start + m.length, start + m.length);
    }
    inp.focus();
    inp.dispatchEvent(new Event('input'));
    this._showShortcutHint({ bold:'*bold*', italic:'_italic_', strike:'~strike~', code:'`code`' }[type] || '');
  },

  _showShortcutHint(text) {
    let hint = document.getElementById('shortcutHint');
    if (!hint) {
      hint = document.createElement('div');
      hint.id = 'shortcutHint';
      hint.className = 'shortcut-hint';
      document.body.appendChild(hint);
    }
    hint.textContent = text;
    hint.classList.add('show');
    clearTimeout(this._hintTimer);
    this._hintTimer = setTimeout(() => hint.classList.remove('show'), 1800);
  },

  _bindFormattingKeys() {
    const inp = document.getElementById('messageInput');
    if (!inp) return;
    inp.addEventListener('keydown', (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      if (e.key === 'b') { e.preventDefault(); this.fmtInsert('bold'); }
      if (e.key === 'i') { e.preventDefault(); this.fmtInsert('italic'); }
      if (e.key === 'u') { e.preventDefault(); this.fmtInsert('strike'); }
      if (e.key === 'e') { e.preventDefault(); this.fmtInsert('code'); }
    });
  },

  // ── Render markdown-like formatting in messages ──────────
  _parseMarkdown(text) {
    const esc = (s) => s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    let s = esc(text);
    s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/\*([^*\n]+)\*/g, '<strong>$1</strong>');
    s = s.replace(/_([^_\n]+)_/g, '<em>$1</em>');
    s = s.replace(/~([^~\n]+)~/g, '<s>$1</s>');
    s = s.replace(/```([\s\S]*?)```/g, '<pre>$1</pre>');
    s = s.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    s = s.replace(/(https?:\/\/[^\s<>"]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
    s = s.replace(/\n/g, '<br>');
    return s;
  },

  // Patch renderMessage to use markdown
  _patchMarkdownRender() {
    const origRender = this.renderMessage.bind(this);
    this.renderMessage = function(m) {
      const html = origRender(m);
      const tmp = document.createElement('div');
      tmp.innerHTML = html;
      tmp.querySelectorAll('.msg-text').forEach(el => {
        const raw = el.textContent;
        if (/[*_~`]/.test(raw) || /https?:\/\//.test(raw)) {
          el.innerHTML = ChatApp._parseMarkdown(raw);
        }
      });
      return tmp.innerHTML;
    };
    document.querySelectorAll('.msg-text').forEach(el => {
      const raw = el.textContent;
      if (/[*_~`]/.test(raw) || /https?:\/\//.test(raw)) {
        el.innerHTML = this._parseMarkdown(raw);
      }
    });
  },

  // ── Message templates ─────────────────────────────────────
  _templates: {
    ar: [
      { cat: 'ترحيب', items: ['أهلاً وسهلاً، كيف يمكنني مساعدتك؟', 'مرحباً، أنا متاح الآن لمساعدتك.'] },
      { cat: 'متابعة', items: ['شكراً على تواصلك، سأرد في أقرب وقت.', 'هل لديك أي استفسار إضافي؟'] },
      { cat: 'إغلاق', items: ['شكراً جزيلاً على تعاونك!', 'تم حل المشكلة بنجاح. هل تحتاج أي شيء آخر؟'] },
    ],
    en: [
      { cat: 'Greeting', items: ['Hello! How can I assist you today?', 'Hi there, I\'m available to help you now.'] },
      { cat: 'Follow-up', items: ['Thank you for reaching out. I\'ll reply shortly.', 'Do you have any additional questions?'] },
      { cat: 'Closing', items: ['Thank you so much for your cooperation!', 'Issue resolved! Is there anything else?'] },
    ],
  },

  openTemplates() {
    let panel = document.getElementById('templatesPanel');
    if (panel) { panel.remove(); return; }
    const rtl = this.isRTL();
    const list = this._templates[rtl ? 'ar' : 'en'];
    panel = document.createElement('div');
    panel.id = 'templatesPanel';
    panel.className = 'templates-panel';
    panel.innerHTML = '<div style="font-weight:700;margin-bottom:10px;font-size:14px"><i class="fas fa-list-ul me-2 text-icmp"></i>' +
      (rtl ? 'قوالب الردود' : 'Message Templates') + '</div>' +
      list.map(g =>
        `<div class="template-cat">${g.cat}</div>` +
        g.items.map(t => `<button class="template-chip" onclick="ChatApp._useTemplate(this.textContent)">${t}</button>`).join('')
      ).join('');
    const composer = document.querySelector('.chat-composer');
    if (composer) composer.appendChild(panel);
    setTimeout(() => document.addEventListener('click', function off(e) {
      if (!panel.contains(e.target)) { panel.remove(); document.removeEventListener('click', off); }
    }), 200);
  },

  _useTemplate(text) {
    const inp = document.getElementById('messageInput');
    if (inp) { inp.value = text; inp.dispatchEvent(new Event('input')); inp.focus(); }
    document.getElementById('templatesPanel')?.remove();
  },

  // Drop the saved draft once the message has really left the composer
  _patchSendAdvanced() {
    const origSend = this.send.bind(this);
    this.send = async function() {
      await origSend();
      const inp = document.getElementById('messageInput');
      if (inp && !inp.value.trim()) this._clearDraft();
    };
  },

  // ── Enhanced reaction picker ──────────────────────────────
  showReactionPicker(msgId, anchor) {
    document.querySelectorAll('.reaction-picker').forEach(p => p.remove());
    const allEmojis = [
      ['👍','❤️','😂','😮','😢','🙏'],
      ['🔥','✨','🎉','💯','👏','🤝'],
      ['😍','🥰','😎','🤔','😱','🤯'],
      ['💪','🫡','🫂','💔','⚡','🎯'],
    ];
    const picker = document.createElement('div');
    picker.className = 'reaction-picker';
    const rtl = this.isRTL();
    picker.innerHTML = `<input class="rp-search" placeholder="${rtl?'ابحث عن رمز...':'Search emoji...'}" id="rpSearch">` +
      allEmojis.map(row => `<div class="rp-row">${row.map(e => `<button data-e="${e}">${e}</button>`).join('')}</div>`).join('');
    document.body.appendChild(picker);
    const rect = anchor.getBoundingClientRect();
    picker.style.cssText = `position:fixed;top:${rect.top - picker.offsetHeight - 10}px;left:${rect.left - 130}px;z-index:9999;background:#fff;border-radius:18px;box-shadow:0 8px 30px rgba(0,0,0,.2)`;
    picker.querySelectorAll('[data-e]').forEach(b => {
      b.addEventListener('click', async () => {
        const fd = new FormData();
        fd.append('emoji', b.dataset.e);
        await chatFetch(`/chat/message/${msgId}/react`, { method: 'POST', body: fd });
        picker.remove();
        this.poll();
      });
    });
    const search = picker.querySelector('#rpSearch');
    search && search.addEventListener('input', () => {
      picker.querySelectorAll('[data-e]').forEach(b => {
        b.style.display = (!search.value || b.dataset.e.includes(search.value)) ? '' : 'none';
      });
    });
    setTimeout(() => {
      document.addEventListener('click', function rm(e) {
        if (!picker.contains(e.target)) { picker.remove(); document.removeEventListener('click', rm); }
      });
    }, 50);
  },

  // ── Patch existing msg actions to include translate + priority ──
  _enrichMessageActions() {
    document.addEventListener('click', async (e) => {
      const item = e.target.closest('[data-msg-action]');
      if (!item) return;
      const action = item.dataset.msgAction;
      const msgId = item.dataset.msgId;
      if (action === 'translate-msg') {
        const row = document.querySelector(`.msg-row[data-msg-id="${msgId}"]`);
        const txt = row?.querySelector('.msg-text')?.textContent;
        if (!txt) return;
        const fd = new FormData();
        fd.append('text', txt);
        fd.append('target', 'ar');
        try {
          const r = await chatFetch('/chat/ai/translate', { method: 'POST', body: fd });
          const d = await r.json();
          if (d.result) {
            const el = row.querySelector('.msg-text');
            let tip = el.querySelector('.translation-tip');
            if (!tip) {
              tip = document.createElement('div');
              tip.className = 'translation-tip';
              tip.style.cssText = 'margin-top:6px;padding:6px 8px;background:rgba(0,0,0,.06);border-radius:6px;font-size:12.5px;color:#667781;font-style:italic;border-right:3px solid var(--chat-header-bg,#6c4ad9)';
              el.appendChild(tip);
            }
            tip.textContent = d.result;
          }
        } catch(e) {}
      }
    });
  },
});

// Hook init v3
(function () {
  const _origInitV3 = ChatApp.init.bind(ChatApp);
  ChatApp.init = function () {
    _origInitV3();
    if (this.consultationId) {
      this._initDraft();
      this._bindFormattingKeys();
      this._patchMarkdownRender();
      this._patchSendAdvanced();
      this._enrichMessageActions();
    }
    this._initAvatarInputs();
  };
})();

// ============================================================
// 📸 AVATAR CHANGE — WhatsApp-style
// ============================================================
Object.assign(ChatApp, {
  openAvatarMenu() {
    const m = document.getElementById('avatarMenu');
    if (m) m.style.display = 'flex';
  },

  closeAvatarMenu() {
    const m = document.getElementById('avatarMenu');
    if (m) m.style.display = 'none';
  },

  pickAvatar() {
    document.getElementById('avatarInput')?.click();
  },

  takeAvatarPhoto() {
    document.getElementById('avatarCamInput')?.click();
  },

  _initAvatarInputs() {
    ['avatarInput', 'avatarCamInput'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.addEventListener('change', (e) => {
        const f = e.target.files[0];
        if (f) this._showAvatarCrop(f);
        el.value = '';
      });
    });
  },

  _showAvatarCrop(file) {
    const reader = new FileReader();
    reader.onload = (ev) => {
      const img = new Image();
      img.onload = () => {
        const SIZE = Math.min(300, Math.min(window.innerWidth, window.innerHeight) - 80);
        const overlay = document.createElement('div');
        overlay.className = 'avatar-crop-overlay';

        const canvas = document.createElement('canvas');
        canvas.width = SIZE; canvas.height = SIZE;
        canvas.className = 'avatar-crop-canvas';
        const ctx = canvas.getContext('2d');

        // Fit image into square crop
        const scale = Math.max(SIZE / img.width, SIZE / img.height);
        let sw = SIZE / scale, sh = SIZE / scale;
        let sx = (img.width - sw) / 2, sy = (img.height - sh) / 2;
        let isDragging = false, lastX, lastY;

        const draw = () => {
          ctx.clearRect(0, 0, SIZE, SIZE);
          ctx.save();
          ctx.beginPath();
          ctx.arc(SIZE / 2, SIZE / 2, SIZE / 2, 0, Math.PI * 2);
          ctx.clip();
          ctx.drawImage(img, sx, sy, sw, sh, 0, 0, SIZE, SIZE);
          ctx.restore();
        };
        draw();

        const onDown = (e) => { isDragging = true; const pt = e.touches ? e.touches[0] : e; lastX = pt.clientX; lastY = pt.clientY; };
        const onMove = (e) => {
          if (!isDragging) return; e.preventDefault();
          const pt = e.touches ? e.touches[0] : e;
          const dx = (pt.clientX - lastX) / scale, dy = (pt.clientY - lastY) / scale;
          sx = Math.max(0, Math.min(img.width - sw, sx - dx));
          sy = Math.max(0, Math.min(img.height - sh, sy - dy));
          lastX = pt.clientX; lastY = pt.clientY;
          draw();
        };
        const onUp = () => { isDragging = false; };
        canvas.addEventListener('mousedown', onDown);
        canvas.addEventListener('mousemove', onMove);
        canvas.addEventListener('mouseup', onUp);
        canvas.addEventListener('touchstart', onDown, { passive: true });
        canvas.addEventListener('touchmove', onMove, { passive: false });
        canvas.addEventListener('touchend', onUp);

        const hint = document.createElement('div');
        hint.className = 'crop-hint';
        hint.textContent = this.isRTL() ? 'اسحب لضبط الصورة' : 'Drag to adjust';

        const actions = document.createElement('div');
        actions.className = 'avatar-crop-actions';

        const cancel = document.createElement('button');
        cancel.className = 'avatar-crop-btn cancel';
        cancel.textContent = this.isRTL() ? 'إلغاء' : 'Cancel';
        cancel.onclick = () => overlay.remove();

        const confirm = document.createElement('button');
        confirm.className = 'avatar-crop-btn confirm';
        confirm.innerHTML = `<i class="fas fa-check me-1"></i>${this.isRTL() ? 'حفظ' : 'Save'}`;
        confirm.onclick = () => {
          canvas.toBlob(async (blob) => {
            overlay.remove();
            await this._uploadAvatar(blob);
          }, 'image/jpeg', 0.92);
        };

        actions.append(cancel, confirm);
        overlay.append(canvas, hint, actions);
        document.body.appendChild(overlay);
      };
      img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
  },

  async _uploadAvatar(blob) {
    const csrf = _getCSRF();
    const fd = new FormData();
    fd.append('avatar', blob, 'avatar.jpg');
    fd.append('csrf_token', csrf);
    try {
      const r = await fetch('/auth/update-avatar', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrf },
        body: fd,
      });
      const d = await r.json();
      if (!r.ok) { window.icmpToast && icmpToast(this.isRTL() ? 'فشل الرفع' : 'Upload failed', d.error || '', { icon: 'danger' }); return; }
      // Update all avatar instances on page
      const url = d.avatar + '?t=' + Date.now();
      ['myAvatarImg', 'avatarMenuImg'].forEach(id => {
        const el = document.getElementById(id);
        if (el) { el.src = url; el.style.display = ''; }
      });
      ['myAvatarFallback', 'avatarMenuInitial'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.style.display = 'none';
      });
      const menuPreview = document.getElementById('avatarMenuPreview');
      if (menuPreview && !menuPreview.querySelector('img')) {
        const img = document.createElement('img');
        img.id = 'avatarMenuImg';
        img.src = url;
        menuPreview.innerHTML = '';
        menuPreview.appendChild(img);
      }
      this.closeAvatarMenu();
      window.icmpToast && icmpToast(this.isRTL() ? '✅ تم تحديث صورتك' : '✅ Photo updated', '', { icon: 'success' });
    } catch (e) {
      window.icmpToast && icmpToast(this.isRTL() ? 'خطأ في الاتصال' : 'Connection error', '', { icon: 'danger' });
    }
  },

  async removeAvatar() {
    const rtl = this.isRTL();
    if (window.icmpConfirm) {
      const ok = await icmpConfirm(rtl ? 'حذف صورة البروفايل؟' : 'Remove profile photo?', rtl ? 'سيتم استبدالها بالأحرف الأولى' : 'Your initials will be shown instead');
      if (!ok) return;
    } else if (!confirm(rtl ? 'حذف؟' : 'Remove?')) return;
    const csrf = _getCSRF();
    const fd = new FormData();
    fd.append('remove_avatar', '1');
    fd.append('csrf_token', csrf);
    try {
      await fetch('/auth/update-avatar', { method: 'POST', headers: { 'X-CSRFToken': csrf }, body: fd });
      ['myAvatarImg', 'avatarMenuImg'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.style.display = 'none';
      });
      this.closeAvatarMenu();
      window.icmpToast && icmpToast(rtl ? 'تم حذف الصورة' : 'Photo removed', '', { icon: 'success' });
    } catch (e) {}
  },
});
