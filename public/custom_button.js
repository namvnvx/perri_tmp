export function initCustomButton() {

    let isSidebarOpen = false;
    let isInitialized = false;

    // Utility: Check if current path is root or /thread/*
    function isValidPath() {
        const path = window.location.pathname;
        return path === '/' || /^\/thread\/[^/]+$/.test(path);
    }

    // Create Sidebar
    function createSidebar(documents) {
        const sidebar = document.createElement('div');
        sidebar.className = 'md:flex flex-col flex-grow sm:hidden transform transition-transform duration-300 ease-in-out translate-x-full fixed top-0 right-0 h-full z-50';
        sidebar.style.cssText = 'flex: 25 1 0px; overflow: hidden; width: 25%';
        sidebar.dataset.panel = '';
        sidebar.dataset.panelGroupId = ':r3o:';
        sidebar.dataset.panelId = ':r3v:';
        sidebar.dataset.panelSize = '25.0';

        const aside = document.createElement('aside');
        aside.className = 'relative flex-grow overflow-y-auto mr-4 mb-4';

        const card = document.createElement('div');
        card.className = 'rounded-lg border bg-card text-card-foreground shadow-sm overflow-y-auto h-full relative flex flex-col';

        const titleDiv = document.createElement('div');
        titleDiv.id = 'side-view-title';
        titleDiv.className = 'text-lg font-semibold text-foreground px-6 py-4 flex items-center';

        const closeButton = document.createElement('button');
        closeButton.className = 'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 hover:bg-accent hover:text-accent-foreground h-9 w-9 -ml-2';
        closeButton.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"
                 viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
                 class="lucide lucide-arrow-right">
                <path d="m12 5 7 7-7 7"></path>
                <path d="M5 12h14"></path>
            </svg>
        `;

        closeButton.onclick = toggleSidebar;

        const titleText = document.createElement('span');
        titleText.textContent = 'Danh sách các tài liệu có thể truy vấn';
        titleDiv.appendChild(closeButton);
        titleDiv.appendChild(titleText);

        const contentDiv = document.createElement('div');
        contentDiv.id = 'side-view-content';
        contentDiv.className = 'p-6 pt-0 flex flex-col flex-grow gap-4';

        documents.forEach(doc => {
            const docDiv = document.createElement('div');
            docDiv.className = 'prose lg:prose-xl side-text';
            const innerDiv = document.createElement('div');
            innerDiv.className = 'leading-7 [&:not(:first-child)]:mt-4 whitespace-pre-wrap break-words';
            innerDiv.setAttribute('role', 'article');
            innerDiv.innerHTML = `📚 <a href="${doc.source}" class="text-primary hover:underline" target="_blank">${doc.doc_name}</a>`;
            docDiv.appendChild(innerDiv);
            contentDiv.appendChild(docDiv);
        });

        card.appendChild(titleDiv);
        card.appendChild(contentDiv);
        aside.appendChild(card);
        sidebar.appendChild(aside);
        document.body.appendChild(sidebar);

        return sidebar;
    }

    // Toggle Sidebar
    function toggleSidebar() {
        const sidebar = document.querySelector('[data-panel-id=":r3v:"]');
        if (!sidebar) {
            fetchDocuments().then(documents => {
                const newSidebar = createSidebar(documents);
                requestAnimationFrame(() => newSidebar.classList.remove('translate-x-full'));
                isSidebarOpen = true;
            });
        } else {
            if (isSidebarOpen) {
                sidebar.classList.add('translate-x-full');
                setTimeout(() => sidebar.remove(), 300);
            } else {
                sidebar.classList.remove('translate-x-full');
            }
            isSidebarOpen = !isSidebarOpen;
        }
    }

    // Fetch Documents
    async function fetchDocuments() {
        try {
            const resp = await fetch('/api/embedded_docs', {
                method: 'GET',
                credentials: 'same-origin'
            });

            if (!resp.ok) {
                const txt = await resp.text();
                throw new Error(`HTTP ${resp.status} - ${txt}`);
            }

            const ct = resp.headers.get('content-type') || '';
            if (!ct.includes('application/json')) {
                const textBody = await resp.text();
                throw new Error('Expected JSON response');
            }

            const json = await resp.json();
            return json.ok ? json.data : [];
        } catch (err) {
            console.error('fetchEmbeddedDocs error', err);
            return [];
        }
    }

    // Inject Buttons (Kho tài liệu + PWA App)
    function injectButtons() {
        if (!isValidPath() || isInitialized) return;
        isInitialized = true;

            // === Button: Kho tài liệu ===
        const khoBtn = document.createElement("button");
        khoBtn.id = "custom-action-button";
        khoBtn.type = "button";
        khoBtn.setAttribute("aria-haspopup", "dialog");
        khoBtn.setAttribute("aria-expanded", "false");
        khoBtn.setAttribute("data-state", "closed");

        // ---- COPY THE EXACT CLASS STRING FROM THE README BUTTON ----
        khoBtn.className =
          "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0 hover:bg-accent hover:text-accent-foreground h-10 px-4 py-2";

        // ---- TEXT (wrapped in <span>) ----
        khoBtn.innerHTML = '<span>📚Documents</span>';

        // ---- POSITION (same as before, but now size matches) ----
        Object.assign(khoBtn.style, {
          position: "absolute",
          top: "10px",
          right: "175px",   // you can fine-tune this value
          zIndex: "10",
          cursor: "pointer",
        });
        khoBtn.onclick = () => fetchDocuments().then(() => toggleSidebar());
        document.body.appendChild(khoBtn);

        // === Button: PWA Install ===
        const pwaBtn = document.createElement("button");
        pwaBtn.id = "pwa-install-btn";
        pwaBtn.type = "button";
        pwaBtn.setAttribute("aria-haspopup", "dialog");
        pwaBtn.setAttribute("aria-expanded", "false");
        pwaBtn.setAttribute("data-state", "closed");

        // ---- SAME CLASS STRING ----
        pwaBtn.className =
          "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0 hover:bg-accent hover:text-accent-foreground h-10 px-4 py-2";

        pwaBtn.innerHTML = '<span>📦App</span>';

        Object.assign(pwaBtn.style, {
          position: "absolute",
          top: "10px",
          right: "305px",   // adjust if needed
          zIndex: "10",
          cursor: "pointer",
        });

        let deferredPrompt = null;

        function updatePwaButtonVisibility() {
            const isStandalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;
            pwaBtn.hidden = isStandalone || !deferredPrompt;
        }

        window.addEventListener('beforeinstallprompt', (e) => {
            e.preventDefault();
            deferredPrompt = e;
            updatePwaButtonVisibility();
        });

        pwaBtn.addEventListener('click', async () => {
            if (!deferredPrompt) return;
            deferredPrompt.prompt();
            const { outcome } = await deferredPrompt.userChoice;
            console.log('[PWA] User choice:', outcome);
            deferredPrompt = null;
            updatePwaButtonVisibility();
        });

        window.addEventListener("appinstalled", () => {
            console.log("[PWA] App installed");
            updatePwaButtonVisibility();
        });

        window.matchMedia("(display-mode: standalone)").addEventListener("change", updatePwaButtonVisibility);

        // Add PWA button
        document.body.appendChild(pwaBtn);
        updatePwaButtonVisibility();

        // Register manifest & service worker
        if (!document.querySelector('link[rel="manifest"]')) {
            const link = document.createElement('link');
            link.rel = 'manifest';
            link.href = '/public/manifest.json';
            document.head.appendChild(link);
        }

        if ('serviceWorker' in navigator) {
            navigator.serviceWorker.register('/public/sw.js').catch(err =>
                console.error('[PWA] SW registration failed:', err)
            );
        }
    }

    // Hook fetch to capture session_id (only needed for Kho button)
    (function () {
        if (window.__chainlitSessionHooked) return;
        const uuidV4Regex = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
        const originalFetch = window.fetch;

        window.fetch = async (...args) => {
            if (typeof args[0] === "string" && args[0].includes("/set-session-cookie") && args[1]?.method === "POST") {
                try {
                    let reqBody = args[1].body instanceof Blob ? await args[1].body.text() : args[1].body;
                    if (reqBody) {
                        const parsed = JSON.parse(reqBody);
                        if (uuidV4Regex.test(parsed.session_id)) {
                            console.log("[CustomBtn] Session ID captured");
                            // Session ready → inject buttons
                            requestAnimationFrame(injectButtons);
                        }
                    }
                } catch (err) {
                    console.warn("[CustomBtn] Failed to parse session cookie", err);
                }
            }
            return originalFetch(...args);
        };

        Object.freeze(window.fetch);
        window.__chainlitSessionHooked = true;

        // Try injecting early if already on valid path
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => requestAnimationFrame(injectButtons));
        } else {
            requestAnimationFrame(injectButtons);
        }
    })();
}
