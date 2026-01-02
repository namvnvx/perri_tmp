// toast.js
export function initToast() {
    (function () {
      // Run once the page is loaded
      function onReady(fn) {
        if (document.readyState === 'complete' || document.readyState === 'interactive') {
          setTimeout(fn, 0);
        } else {
          document.addEventListener('DOMContentLoaded', fn);
        }
      }

      onReady(function () {
        try {
          const params = new URLSearchParams(window.location.search);
          const errorParam = params.get('error');
          if (!errorParam) return;

          // Human-friendly mapping for common error keys
          const messages = {
            credentialssignin: 'Sign-in failed: invalid credentials or unauthorized.',
            Unauthorized: 'Unauthorized.',
          };

          // Prefer known mapped messages, otherwise decode the param
          const raw = errorParam;
          const text = messages[raw] || decodeURIComponent(raw) || 'Authentication error';

          // Try existing global toast functions (common names)
          const tryGlobalToast = () => {
            try {
              if (typeof window.toast === 'function') {
                // sonner or any global toast
                window.toast(text);
                return true;
              }
              if (window?.sonner?.toast && typeof window.sonner.toast === 'function') {
                window.sonner.toast(text);
                return true;
              }
              if (typeof window.clToast === 'function') {
                window.clToast(text);
                return true;
              }
            } catch (e) {
              // swallow
            }
            return false;
          };

          if (tryGlobalToast()) {
            // Remove query param so it doesn't reappear on reload
            params.delete('error');
            const newUrl =
              window.location.pathname + (params.toString() ? '?' + params.toString() : '') + window.location.hash;
            window.history.replaceState({}, '', newUrl);
            return;
          }

          // Fallback: create a toast DOM element that mimics a top-right toast
          const TOAST_ID = 'chainlit-login-error-toast';
          let toastEl = document.getElementById(TOAST_ID);
          if (!toastEl) {
            toastEl = document.createElement('div');
            toastEl.id = TOAST_ID;

            // Accessibility
            toastEl.setAttribute('role', 'status');
            toastEl.setAttribute('aria-live', 'polite');

            // Apply Tailwind-like classes
            toastEl.className = `
              fixed top-4 right-4 z-[99999] max-w-sm
              border rounded-lg p-4 mb-4
              bg-red-50 border-red-200
              dark:bg-red-950 dark:border-red-900
              text-red-900 dark:text-red-100
              shadow-md flex items-center gap-3 transition-all duration-200
            `;

            // Message span
            const msgSpan = document.createElement('span');
            msgSpan.id = TOAST_ID + '-msg';
            msgSpan.textContent = text;
            msgSpan.className = 'flex-1 text-sm font-medium';
            toastEl.appendChild(msgSpan);

            // Close button
            const closeBtn = document.createElement('button');
            closeBtn.setAttribute('aria-label', 'Close');
            closeBtn.innerHTML = '&#10005;';
            closeBtn.className = `
              text-red-700 dark:text-red-200 hover:text-red-900
              dark:hover:text-red-100 transition-colors
              text-sm font-bold px-2
            `;
            closeBtn.addEventListener('click', () => dismissToast());
            toastEl.appendChild(closeBtn);

            // Start hidden (for smooth fade)
            toastEl.style.opacity = '0';
            toastEl.style.transform = 'translateY(-6px)';
            document.body.appendChild(toastEl);

            // Animate in
            requestAnimationFrame(() => {
              toastEl.style.opacity = '1';
              toastEl.style.transform = 'translateY(0)';
            });
          } else {
            // Update message if element already exists
            const msgSpan = document.getElementById(TOAST_ID + '-msg');
            if (msgSpan) msgSpan.textContent = text;
            toastEl.style.opacity = '1';
            toastEl.style.transform = 'translateY(0)';
          }

          // Auto-hide after 5s
          const hideDelay = 5000;
          let hideTimer = setTimeout(() => dismissToast(), hideDelay);

          function dismissToast() {
            if (!toastEl) return;
            toastEl.style.opacity = '0';
            toastEl.style.transform = 'translateY(-6px)';
            clearTimeout(hideTimer);
            setTimeout(() => {
              if (toastEl && toastEl.parentNode) toastEl.parentNode.removeChild(toastEl);
            }, 220);
          }

          // remove error param from url so message is not shown again
          params.delete('error');
          const newUrl = window.location.pathname + (params.toString() ? '?' + params.toString() : '') + window.location.hash;
          window.history.replaceState({}, '', newUrl);
        } catch (e) {
          // never break the page
          // eslint-disable-next-line no-console
          console.error('custom.js', e);
        }
      });
    })();
}
