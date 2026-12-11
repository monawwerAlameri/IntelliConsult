// ===== ICMP Admin JS =====

document.addEventListener('DOMContentLoaded', () => {
  // Sidebar toggle & close (mobile)
  const sidebar = document.getElementById('adminSidebar');
  const overlay = document.getElementById('sidebarOverlay');
  const toggleBtn = document.getElementById('sidebarToggle');
  const closeBtn = document.getElementById('sidebarCloseBtn');

  const openSidebar = () => {
    sidebar?.classList.add('show');
    overlay?.classList.add('active');
    document.body.classList.add('sidebar-open');
  };

  const closeSidebar = () => {
    sidebar?.classList.remove('show');
    overlay?.classList.remove('active');
    document.body.classList.remove('sidebar-open');
  };

  if (toggleBtn) {
    toggleBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (sidebar?.classList.contains('show')) {
        closeSidebar();
      } else {
        openSidebar();
      }
    });
  }

  if (closeBtn) {
    closeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      closeSidebar();
    });
  }

  if (overlay) {
    overlay.addEventListener('click', closeSidebar);
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && sidebar?.classList.contains('show')) {
      closeSidebar();
    }
  });

  // Submenu toggle (both chevron button and parent link)
  document.querySelectorAll('.has-submenu').forEach(li => {
    const parentLink = li.querySelector('.submenu-parent-link');
    const toggleBtn = li.querySelector('.submenu-toggle-btn');

    const toggle = (e) => {
      e.preventDefault();
      e.stopPropagation();
      li.classList.toggle('open');
    };

    if (toggleBtn) toggleBtn.addEventListener('click', toggle);
    if (parentLink) parentLink.addEventListener('click', toggle);
  });

  // Auto-open submenu if child link matches current URL
  document.querySelectorAll('.has-submenu').forEach(li => {
    const links = li.querySelectorAll('.submenu a');
    links.forEach(a => {
      if (window.location.href.startsWith(a.href) || window.location.pathname === new URL(a.href, window.location.origin).pathname) {
        li.classList.add('open');
      }
    });
  });

  // Live clock
  const timeEl = document.getElementById('topbarTime');
  if (timeEl) {
    function updateTime() {
      const now = new Date();
      const opts = { hour: '2-digit', minute: '2-digit', weekday: 'short' };
      timeEl.innerHTML = `<i class="far fa-clock me-1"></i> ${now.toLocaleString(window.ICMP_LANG === 'ar' ? 'ar-SA' : 'en-US', opts)}`;
    }
    updateTime();
    setInterval(updateTime, 60000);
  }

  // Close sidebar on link click (mobile)
  if (window.innerWidth < 992) {
    document.querySelectorAll('.sidebar-nav a:not(.submenu-toggle)').forEach(link => {
      link.addEventListener('click', () => {
        sidebar?.classList.remove('show');
        overlay?.classList.remove('active');
      });
    });
  }
});
