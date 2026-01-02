// 🎤 COMPLETE AUDIO STREAM (REC + PLAY + BARGE-IN)
export function initVoiceMode() {
    (function () {
        // --- CONSTANTS ---
        const SAMPLE_RATE = 16000;
        const CHUNK_SIZE = 1024;
        const WS_URL = window.location.protocol === 'https:'
            ? `wss://${window.location.host}/ws/audio`
            : `ws://${window.location.host}/ws/audio`;

        // --- ICONS (SVG) ---
        // 1. NEW ICON: "AudioLines" from Lucide (Abstract Voice Representation)
        const ICON_IDLE = `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="!size-6"><path d="M2 10v3"/><path d="M6 6v11"/><path d="M10 3v18"/><path d="M14 8v7"/><path d="M18 5v13"/><path d="M22 10v3"/></svg>`;

        const ICON_LOADING = `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="!size-6 animate-spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>`;

        // HTML for Active State (Canvas Visualizer)
        const HTML_RECORDING = `
        <div class="flex items-center gap-1 px-1 pointer-events-none">
            <span class="text-xs font-medium text-red-600 animate-pulse">Listening</span>
            <canvas id="voice-visualizer" width="35" height="20" style="width: 35px; height: 20px;"></canvas>
        </div>`;

        // --- TOOLTIP HTML ---
        // Mimics Radix UI Tooltip structure
        const TOOLTIP_HTML = `
            <div id="voice-tooltip" style="position: fixed; z-index: 50; display: none; pointer-events: none;">
                <div class="z-50 overflow-hidden rounded-md border bg-popover px-3 py-1.5 text-sm text-popover-foreground shadow-md animate-in fade-in-0 zoom-in-95 bg-black text-white">
                    <p>Start Voice Mode</p>
                </div>
            </div>
        `;

        // --- STATE VARIABLES ---
        let audioContext, source, processor, stream, isRecording = false;
        let analyser, visualizerFrameId;
        let ws;
        let scheduledSources = [];
        let nextStartTime = 0;
        let voiceBtn = null;
        let currentButtonState = 'idle';

        // --- UI INJECTION ---
        function injectButton() {
            const submitBtn = document.getElementById('chat-submit');
            if (!submitBtn) return;

            let existingBtn = document.getElementById('voice-mode-btn');

            if (existingBtn && (!submitBtn.parentElement.contains(existingBtn) && !existingBtn.isConnected)) {
                existingBtn.remove();
                existingBtn = null;
            }

            if (existingBtn && submitBtn.parentElement.contains(existingBtn)) {
                return;
            }

            // Inject Tooltip Container if missing
            if (!document.getElementById('voice-tooltip')) {
                const tooltipContainer = document.createElement('div');
                tooltipContainer.innerHTML = TOOLTIP_HTML;
                document.body.appendChild(tooltipContainer.firstElementChild);
            }

            const container = submitBtn.parentElement;
            const wrapper = document.createElement('div');
            wrapper.className = "flex items-center gap-1";

            voiceBtn = document.createElement('button');
            voiceBtn.id = 'voice-mode-btn';

            // Base styling
            voiceBtn.className = "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 hover:bg-muted h-9 min-w-9 px-0";
            voiceBtn.type = "button";

            wrapper.appendChild(voiceBtn);
            container.insertBefore(wrapper, submitBtn);

            // --- EVENT HANDLERS ---
            voiceBtn.onclick = async () => {
                if (!isRecording) startSystem();
                else stopSystem();
            };

            // Tooltip Logic
            const tooltip = document.getElementById('voice-tooltip');
            voiceBtn.onmouseenter = () => {
                if (isRecording) return; // Don't show tooltip while recording
                const rect = voiceBtn.getBoundingClientRect();
                tooltip.style.display = 'block';
                // Center tooltip above button
                tooltip.style.top = `${rect.top - 40}px`;
                tooltip.style.left = `${rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2)}px`;
            };
            voiceBtn.onmouseleave = () => {
                tooltip.style.display = 'none';
            };

            updateButtonVisuals(currentButtonState);
        }

        const observer = new MutationObserver((mutations) => {
            injectButton();
        });
        observer.observe(document.body, { childList: true, subtree: true });

        setTimeout(injectButton, 500);


        // --- VISUALIZER LOGIC ---
        function startVisualizer() {
            const canvas = document.getElementById('voice-visualizer');
            if (!canvas || !analyser) return;

            const ctx = canvas.getContext('2d');
            const bufferLength = analyser.frequencyBinCount;
            const dataArray = new Uint8Array(bufferLength);

            function draw() {
                if (!isRecording) return;
                if (!document.body.contains(canvas)) return;

                visualizerFrameId = requestAnimationFrame(draw);

                analyser.getByteFrequencyData(dataArray);
                ctx.clearRect(0, 0, canvas.width, canvas.height);

                const barWidth = 3;
                const gap = 2;
                const barCount = Math.floor(canvas.width / (barWidth + gap));
                const step = Math.floor(bufferLength / barCount / 1.5);

                for (let i = 0; i < barCount; i++) {
                    const value = dataArray[i * step];
                    const percent = value / 255;
                    const height = Math.max(3, percent * canvas.height);
                    const y = (canvas.height - height) / 2;

                    ctx.fillStyle = `rgb(220, 38, 38)`;
                    ctx.beginPath();
                    ctx.roundRect(i * (barWidth + gap), y, barWidth, height, 2);
                    ctx.fill();
                }
            }
            draw();
        }

        // --- UI UPDATES ---
        function updateButtonVisuals(state) {
            if (!voiceBtn) voiceBtn = document.getElementById('voice-mode-btn');
            if (!voiceBtn) return;

            switch (state) {
                case 'recording':
                    voiceBtn.innerHTML = HTML_RECORDING;
                    voiceBtn.classList.add('bg-red-50', 'hover:bg-red-100', 'border', 'border-red-200', 'pr-2');
                    requestAnimationFrame(startVisualizer);
                    // Hide tooltip immediately
                    document.getElementById('voice-tooltip').style.display = 'none';
                    break;
                case 'loading':
                    voiceBtn.innerHTML = ICON_LOADING;
                    voiceBtn.classList.remove('bg-red-50', 'hover:bg-red-100', 'border', 'border-red-200', 'pr-2');
                    break;
                case 'idle':
                default:
                    voiceBtn.innerHTML = ICON_IDLE; // Updated Icon
                    voiceBtn.classList.remove('bg-red-50', 'hover:bg-red-100', 'border', 'border-red-200', 'pr-2');
                    break;
            }
        }

        function setButtonState(state) {
            currentButtonState = state;
            updateButtonVisuals(state);
        }

        // --- AUDIO LOGIC ---
        async function handleIncomingAudio(arrayBuffer) {
            try {
                if (!isRecording) return;
                const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);
                schedulePlayback(audioBuffer);
            } catch (e) {
                console.error("Error decoding chunk:", e);
            }
        }

        function schedulePlayback(buffer) {
            if (!isRecording) return;

            const source = audioContext.createBufferSource();
            source.buffer = buffer;
            source.connect(audioContext.destination);

            const currentTime = audioContext.currentTime;
            if (nextStartTime < currentTime) {
                nextStartTime = currentTime + 0.1;
            }

            source.start(nextStartTime);
            scheduledSources.push(source);

            source.onended = () => {
                scheduledSources = scheduledSources.filter(s => s !== source);
                if (scheduledSources.length === 0) {
                     if (ws && ws.readyState === WebSocket.OPEN && isRecording) {
                         ws.send("Status:AudioFinished");
                     }
                }
            };

            nextStartTime += buffer.duration;
        }

        function stopAudioPlayback() {
            scheduledSources.forEach(source => {
                try { source.stop(); } catch(e) {}
            });
            scheduledSources = [];
            nextStartTime = 0;
        }

        async function startSystem() {
            try {
                setButtonState('loading');

                audioContext = new (window.AudioContext || window.webkitAudioContext)({
                    sampleRate: SAMPLE_RATE
                });

                stream = await navigator.mediaDevices.getUserMedia({
                    audio: {
                        sampleRate: SAMPLE_RATE,
                        echoCancellation: true,
                        noiseSuppression: true,
                        autoGainControl: true
                    }
                });

                const sourceStream = audioContext.createMediaStreamSource(stream);

                analyser = audioContext.createAnalyser();
                analyser.fftSize = 64;
                analyser.smoothingTimeConstant = 0.5;
                sourceStream.connect(analyser);

                processor = audioContext.createScriptProcessor(CHUNK_SIZE, 1, 1);
                sourceStream.connect(processor);
                processor.connect(audioContext.destination);

                ws = new WebSocket(WS_URL);
                ws.binaryType = 'blob';

                ws.onopen = () => {
                    isRecording = true;
                    setButtonState('recording');

                    processor.onaudioprocess = (e) => {
                        if (!isRecording || ws.readyState !== 1) return;
                        const input = e.inputBuffer.getChannelData(0);
                        const pcm = new Int16Array(CHUNK_SIZE);
                        for (let i = 0; i < CHUNK_SIZE; i++) {
                            let s = Math.max(-1, Math.min(1, input[i]));
                            pcm[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
                        }
                        ws.send(pcm.buffer);
                    };
                };

                ws.onmessage = async (event) => {
                    const data = event.data;
                    if (data instanceof Blob) {
                        const arrayBuffer = await data.arrayBuffer();
                        handleIncomingAudio(arrayBuffer);
                    } else if (typeof data === 'string') {
                        if (data === "Control:StopAudio") {
                            stopAudioPlayback();
                        }
                    }
                };

                ws.onclose = () => stopSystem();

            } catch (err) {
                console.error(err);
                alert("Microphone Error: " + err.message);
                stopSystem();
            }
        }

        function stopSystem() {
            isRecording = false;
            if (visualizerFrameId) cancelAnimationFrame(visualizerFrameId);

            setButtonState('idle');
            stopAudioPlayback();

            if (processor) processor.disconnect();
            if (source) source.disconnect();
            if (analyser) analyser.disconnect();
            if (audioContext) audioContext.close();
            if (ws) ws.close();
            if (stream) stream.getTracks().forEach(t => t.stop());
        }

    })();
}

