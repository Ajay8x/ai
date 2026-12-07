/**
 * AJAX AI - Shared UI Components & Helpers
 * Modern Transparent Loader, Toast Notifications & Confirmation Modal
 */
(function() {
    // -------------------------------------------------------------------------
    // 1. Modern Transparent Global Loader
    // -------------------------------------------------------------------------
    let loaderEl = null;
    let loaderStatusEl = null;
    let loaderCount = 0;

    function ensureLoaderDom() {
        if (loaderEl) return;
        loaderEl = document.getElementById('globalLoader');
        if (!loaderEl) {
            loaderEl = document.createElement('div');
            loaderEl.id = 'globalLoader';
            loaderEl.className = 'ajax-global-loader';
            loaderEl.setAttribute('role', 'status');
            loaderEl.setAttribute('aria-live', 'polite');
            loaderEl.setAttribute('aria-busy', 'true');
            loaderEl.innerHTML = `
                <div class="loader-card">
                    <div class="loader-spinner-container">
                        <div class="loader-orbital-ring"></div>
                        <div class="loader-orbital-ring-inner"></div>
                        <span class="loader-icon-center">⚡</span>
                    </div>
                    <div class="loader-title">AJAX AI</div>
                    <div class="loader-status-text" id="loaderStatusText">Processing request...</div>
                </div>
            `;
            document.body.appendChild(loaderEl);
        }
        loaderStatusEl = document.getElementById('loaderStatusText');
    }

    window.showLoader = function(message = 'AJAX AI is thinking...') {
        ensureLoaderDom();
        loaderCount++;
        if (loaderStatusEl) {
            loaderStatusEl.textContent = message;
        }
        loaderEl.classList.add('visible');
    };

    window.hideLoader = function() {
        ensureLoaderDom();
        loaderCount = Math.max(0, loaderCount - 1);
        if (loaderCount === 0 && loaderEl) {
            loaderEl.classList.remove('visible');
        }
    };

    // -------------------------------------------------------------------------
    // 2. Global Toast System
    // -------------------------------------------------------------------------
    let toastContainer = null;

    function ensureToastContainer() {
        if (toastContainer) return;
        toastContainer = document.getElementById('globalToastContainer');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.id = 'globalToastContainer';
            toastContainer.className = 'ajax-toast-container';
            document.body.appendChild(toastContainer);
        }
    }

    const TOAST_ICONS = {
        info: '<i class="fa-solid fa-circle-info"></i>',
        success: '<i class="fa-solid fa-circle-check"></i>',
        warning: '<i class="fa-solid fa-triangle-exclamation"></i>',
        error: '<i class="fa-solid fa-circle-xmark"></i>'
    };

    const TOAST_TITLES = {
        info: 'System',
        success: 'Success',
        warning: 'Warning',
        error: 'Attention'
    };

    window.showToast = function(message, type = 'info', duration = 3500) {
        ensureToastContainer();
        const toast = document.createElement('div');
        toast.className = `toast-msg ${type}`;
        toast.innerHTML = `
            <div class="toast-icon-wrapper">
                ${TOAST_ICONS[type] || TOAST_ICONS.info}
            </div>
            <div class="toast-content">
                <div class="toast-header-row">
                    <span class="toast-title">${TOAST_TITLES[type] || 'AJAX AI'}</span>
                    <span class="toast-time">just now</span>
                </div>
                <div class="toast-body">${message}</div>
            </div>
            <button type="button" class="toast-close-btn" title="Dismiss" onclick="this.closest('.toast-msg').remove()">
                <i class="fa-solid fa-xmark"></i>
            </button>
            <div class="toast-progress-bar"></div>
        `;
        toastContainer.appendChild(toast);

        let isPaused = false;
        let dismissTimeout = null;

        const startDismissTimer = () => {
            dismissTimeout = setTimeout(() => {
                if (!isPaused && toast.parentNode) {
                    toast.classList.add('toast-hiding');
                    setTimeout(() => toast.remove(), 320);
                }
            }, duration);
        };

        toast.addEventListener('mouseenter', () => {
            isPaused = true;
            if (dismissTimeout) clearTimeout(dismissTimeout);
            const bar = toast.querySelector('.toast-progress-bar');
            if (bar) bar.style.animationPlayState = 'paused';
        });

        toast.addEventListener('mouseleave', () => {
            isPaused = false;
            const bar = toast.querySelector('.toast-progress-bar');
            if (bar) bar.style.animationPlayState = 'running';
            startDismissTimer();
        });

        startDismissTimer();
    };

    // -------------------------------------------------------------------------
    // 3. Confirmation Modal for Dangerous Actions (CONFIRM_REQUIRED)
    // -------------------------------------------------------------------------
    let confirmModalEl = null;
    let pendingConfirmResolve = null;

    function ensureConfirmModalDom() {
        if (confirmModalEl) return;
        confirmModalEl = document.getElementById('globalConfirmModal');
        if (!confirmModalEl) {
            confirmModalEl = document.createElement('div');
            confirmModalEl.id = 'globalConfirmModal';
            confirmModalEl.className = 'ajax-modal-overlay';
            confirmModalEl.innerHTML = `
                <div class="ajax-modal-card">
                    <div class="modal-header-row">
                        <span class="modal-danger-icon">⚠️</span>
                        <h3 class="modal-title" id="confirmModalTitle">Confirm Action</h3>
                    </div>
                    <p class="modal-desc" id="confirmModalDesc">Are you sure you want to proceed?</p>
                    <div class="modal-actions-row">
                        <button class="btn-secondary" id="confirmModalCancelBtn">Cancel</button>
                        <button class="btn-danger" id="confirmModalProceedBtn">Proceed</button>
                    </div>
                </div>
            `;
            document.body.appendChild(confirmModalEl);

            document.getElementById('confirmModalCancelBtn').addEventListener('click', () => {
                closeConfirmModal(false);
            });
            document.getElementById('confirmModalProceedBtn').addEventListener('click', () => {
                closeConfirmModal(true);
            });
        }
    }

    function closeConfirmModal(result) {
        if (confirmModalEl) confirmModalEl.classList.remove('open');
        if (pendingConfirmResolve) {
            pendingConfirmResolve(result);
            pendingConfirmResolve = null;
        }
    }

    window.showConfirmModal = function({
        title = 'Confirmation Required',
        message = 'This action requires explicit authorization. Are you sure you want to continue?',
        confirmText = 'Execute',
        cancelText = 'Cancel'
    }) {
        ensureConfirmModalDom();
        document.getElementById('confirmModalTitle').textContent = title;
        document.getElementById('confirmModalDesc').textContent = message;
        document.getElementById('confirmModalProceedBtn').textContent = confirmText;
        document.getElementById('confirmModalCancelBtn').textContent = cancelText;

        confirmModalEl.classList.add('open');

        return new Promise((resolve) => {
            pendingConfirmResolve = resolve;
        });
    };

    // -------------------------------------------------------------------------
    // 4. Markdown & Chain-of-Thought (Thinking Box) Renderer
    // -------------------------------------------------------------------------
    function formatThinkingBlocks(text) {
        if (!text) return "";
        let processed = text;

        // 1. Fully closed <think>...</think> blocks
        processed = processed.replace(/<think>([\s\S]*?)<\/think>/gi, (match, thought) => {
            const thoughtClean = thought.trim();
            const thoughtHtml = window.marked ? marked.parse(thoughtClean) : thoughtClean.replace(/\n/g, '<br>');
            return `<details class="thought-accordion">
                <summary class="thought-summary">
                    <span class="thought-icon">💡</span>
                    <span class="thought-title">Reasoning Process</span>
                    <span class="thought-badge">Chain of Thought</span>
                </summary>
                <div class="thought-content">${thoughtHtml}</div>
            </details>\n\n`;
        });

        // 2. Active open <think> during live streaming
        processed = processed.replace(/<think>([\s\S]*?)$/gi, (match, thought) => {
            const thoughtClean = thought.trim();
            const thoughtHtml = window.marked ? marked.parse(thoughtClean) : thoughtClean.replace(/\n/g, '<br>');
            return `<details class="thought-accordion is-thinking" open>
                <summary class="thought-summary">
                    <span class="thought-icon thought-pulsing">⚡</span>
                    <span class="thought-title">Reasoning & Planning...</span>
                    <span class="thought-badge">Thinking</span>
                </summary>
                <div class="thought-content">${thoughtHtml}</div>
            </details>\n\n`;
        });

        return processed;
    }

    function renderMarkdown(raw) {
        if (!raw) return "";
        const withThoughts = formatThinkingBlocks(raw);
        if (window.marked) {
            try {
                marked.setOptions({
                    highlight: (code, lang) => {
                        if (window.hljs && hljs.getLanguage(lang)) {
                            return hljs.highlight(code, { language: lang }).value;
                        }
                        return code;
                    },
                    breaks: true,
                    gfm: true
                });
                return marked.parse(withThoughts);
            } catch (e) {
                return withThoughts;
            }
        }
        return withThoughts;
    }

    // -------------------------------------------------------------------------
    // 5. Global Speech Synthesis (Text-to-Speech Engine)
    // -------------------------------------------------------------------------
    let availableVoices = [];
    window._activeUtterance = null;
    window._ttsResumeTimer = null;

    function loadVoices() {
        if (!('speechSynthesis' in window)) return;
        try {
            const v = window.speechSynthesis.getVoices();
            if (v && v.length > 0) {
                availableVoices = v;
            }
        } catch (_) {}
    }

    if ('speechSynthesis' in window) {
        loadVoices();
        if (window.speechSynthesis.onvoiceschanged !== undefined) {
            window.speechSynthesis.onvoiceschanged = () => {
                loadVoices();
            };
        }
    }

    function cleanTextForSpeech(text) {
        if (!text) return '';
        let cleaned = text
            // Strip thinking blocks <think>...</think>
            .replace(/<think>[\s\S]*?<\/think>/gi, '')
            .replace(/<think>[\s\S]*$/gi, '')
            // Strip code blocks ```...```
            .replace(/```[\s\S]*?```/gi, ' Code snippet omitted. ')
            // Strip inline code `...`
            .replace(/`([^`]+)`/g, '$1')
            // Strip HTML tags
            .replace(/<[^>]+>/g, '')
            // Strip markdown formatting symbols and URLs
            .replace(/[*#_~>]/g, '')
            .replace(/https?:\/\/\S+/gi, ' link ')
            .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
            // Collapse whitespaces
            .replace(/\s+/g, ' ')
            .trim();

        // Fallback: If stripping thinking blocks left nothing, strip only HTML and speak the raw response
        if (!cleaned && text.trim()) {
            cleaned = text.replace(/<[^>]+>/g, '').replace(/[*#_~>`]/g, '').replace(/\s+/g, ' ').trim();
        }
        return cleaned;
    }

    window._activeUtterance = null;
    window._ttsManualCancel = false;
    window._ttsSessionId = 0;

    function notifyTtsState(speaking) {
        try {
            document.querySelectorAll('.ajax-stop-voice-btn').forEach(btn => {
                btn.style.display = speaking ? 'inline-flex' : 'none';
            });
            window.dispatchEvent(new CustomEvent('ajax-tts-state', { detail: { speaking: Boolean(speaking) } }));
        } catch (_) {}
    }

    function splitSpeechChunks(text, maxChunkLen = 240) {
        const capped = text.length > 1800 ? text.substring(0, 1800) + '...' : text;
        const sentences = capped.match(/[^.!?।]+[.!?।]*\s*/g) || [capped];
        const chunks = [];
        let current = '';
        for (const s of sentences) {
            if ((current + s).length <= maxChunkLen) {
                current += s;
            } else {
                if (current.trim()) chunks.push(current.trim());
                if (s.length > maxChunkLen) {
                    for (let i = 0; i < s.length; i += maxChunkLen) {
                        const part = s.slice(i, i + maxChunkLen).trim();
                        if (part) chunks.push(part);
                    }
                    current = '';
                } else {
                    current = s;
                }
            }
        }
        if (current.trim()) chunks.push(current.trim());
        return chunks.length ? chunks : [capped];
    }

    window.speakText = function(text, lang = null, force = false, onEndCallback = null) {
        let endInvoked = false;
        const invokeOnEnd = () => {
            if (endInvoked) return;
            endInvoked = true;
            notifyTtsState(false);
            if (typeof onEndCallback === 'function') {
                try { onEndCallback(); } catch (cbErr) { console.warn('[TTS] onEnd callback error:', cbErr); }
            }
        };

        if (!('speechSynthesis' in window)) {
            console.warn('[TTS] Speech synthesis not supported in this browser.');
            invokeOnEnd();
            return;
        }

        // If not forced and voice is toggled off in settings, do not speak
        if (!force && window.ajaxState && !window.ajaxState.isVoiceEnabled()) {
            console.log('[TTS] Voice output is disabled in settings.');
            invokeOnEnd();
            return;
        }

        try {
            const clean = cleanTextForSpeech(text);
            if (!clean) {
                invokeOnEnd();
                return;
            }

            window._ttsManualCancel = false;
            const mySessionId = ++window._ttsSessionId;

            // Only cancel if actively speaking
            if (window.speechSynthesis.speaking) {
                window.speechSynthesis.cancel();
            }
            if (window._ttsResumeTimer) {
                clearInterval(window._ttsResumeTimer);
                window._ttsResumeTimer = null;
            }

            // Refresh voice list
            loadVoices();
            const voices = availableVoices.length > 0 ? availableVoices : window.speechSynthesis.getVoices();

            const chunks = splitSpeechChunks(clean, 240);

            // Determine language preference and detect characters
            const currentLang = lang || (window.ajaxState ? window.ajaxState.getLanguage() : 'en');
            const hasDevanagari = /[\u0900-\u097F]/.test(clean);

            let chosenVoice = null;
            let hindiVoice = null;
            if (voices && voices.length > 0) {
                hindiVoice = voices.find(v => (v.lang && v.lang.toLowerCase().startsWith('hi')) || (v.name && v.name.toLowerCase().includes('hindi')) || (v.name && (v.name.toLowerCase().includes('kalpana') || v.name.toLowerCase().includes('hemant') || v.name.toLowerCase().includes('swara') || v.name.toLowerCase().includes('madhur'))));
            }

            if (hasDevanagari && hindiVoice) {
                chosenVoice = hindiVoice;
            } else if (currentLang === 'hi' && hindiVoice) {
                chosenVoice = hindiVoice;
            }

            // Fallback to high-quality English / system default voice if no Hindi voice installed
            if (!chosenVoice && voices && voices.length > 0) {
                chosenVoice = voices.find(v => v.lang && v.lang.toLowerCase().startsWith('en') && (v.name.includes('Google') || v.name.includes('Natural') || v.name.includes('David') || v.name.includes('Zira') || v.name.includes('Jenny') || v.default))
                           || voices.find(v => v.lang && v.lang.toLowerCase().startsWith('en'))
                           || voices.find(v => v.default)
                           || voices[0];
            }

            const clearTtsTimers = () => {
                if (window._ttsResumeTimer) {
                    clearInterval(window._ttsResumeTimer);
                    window._ttsResumeTimer = null;
                }
                if (window._ttsWatchdogTimer) {
                    clearInterval(window._ttsWatchdogTimer);
                    window._ttsWatchdogTimer = null;
                }
            };

            const speakChunkAt = (idx) => {
                if (window._ttsManualCancel || mySessionId !== window._ttsSessionId) return;
                clearTtsTimers();
                if (idx >= chunks.length) {
                    window._activeUtterance = null;
                    invokeOnEnd();
                    return;
                }

                const utterance = new SpeechSynthesisUtterance(chunks[idx]);
                window._activeUtterance = utterance; // Prevent Chrome V8 garbage collection bug!

                if (chosenVoice) {
                    utterance.voice = chosenVoice;
                    utterance.lang = chosenVoice.lang || (hasDevanagari ? 'hi-IN' : 'en-US');
                } else {
                    utterance.lang = hasDevanagari ? 'hi-IN' : 'en-US';
                }

                utterance.rate = 1.02;
                utterance.pitch = 1.0;
                utterance.volume = 1.0;

                let chunkDone = false;
                let chunkStarted = false;
                let idlePolls = 0;
                const startedAt = Date.now();
                const expectedMs = Math.max(2500, chunks[idx].length * 75);
                const maxWaitMs = Math.max(4500, expectedMs + 2500);

                const advanceNext = () => {
                    if (chunkDone) return;
                    chunkDone = true;
                    clearTtsTimers();
                    if (window._ttsManualCancel || mySessionId !== window._ttsSessionId) return;
                    speakChunkAt(idx + 1);
                };

                utterance.onstart = () => {
                    chunkStarted = true;
                    notifyTtsState(true);
                    if (idx === 0) {
                        console.log('[TTS] Speaking initiated via voice:', chosenVoice ? chosenVoice.name : 'default');
                    }
                };

                utterance.onend = () => {
                    advanceNext();
                };

                utterance.onerror = (e) => {
                    console.warn('[TTS] Speech error or interrupted:', e);
                    if (chunkDone) return;
                    chunkDone = true;
                    clearTtsTimers();
                    window._activeUtterance = null;
                    if (!window._ttsManualCancel && mySessionId === window._ttsSessionId) {
                        advanceNext();
                    }
                };

                window.speechSynthesis.resume();
                window.speechSynthesis.speak(utterance);

                // Watchdog: recovers if Chrome drops onend or leaves speaking=true after audio finishes
                window._ttsWatchdogTimer = setInterval(() => {
                    if (chunkDone || window._ttsManualCancel || mySessionId !== window._ttsSessionId) {
                        clearTtsTimers();
                        return;
                    }
                    if (window.speechSynthesis.paused) {
                        window.speechSynthesis.resume();
                    }
                    const elapsed = Date.now() - startedAt;
                    const busy = window.speechSynthesis.speaking || window.speechSynthesis.pending;
                    if (!busy) {
                        idlePolls++;
                        if ((chunkStarted && idlePolls >= 2) || (!chunkStarted && elapsed > 1800)) {
                            console.warn('[TTS] Watchdog advancing chunk after silent completion.');
                            advanceNext();
                            return;
                        }
                    } else {
                        idlePolls = 0;
                    }
                    if (elapsed > maxWaitMs) {
                        console.warn('[TTS] Watchdog timeout; forcing next chunk.');
                        try { window.speechSynthesis.cancel(); } catch (_) {}
                        advanceNext();
                    }
                }, 300);

                setTimeout(() => {
                    if (window.speechSynthesis.paused) {
                        window.speechSynthesis.resume();
                    }
                }, 60);
            };

            speakChunkAt(0);

        } catch (err) {
            console.error('[TTS] SpeechSynthesis error:', err);
            invokeOnEnd();
        }
    };

    window.stopSpeech = function() {
        window._ttsManualCancel = true;
        window._ttsSessionId++;
        notifyTtsState(false);
        if ('speechSynthesis' in window) {
            try {
                if (window._ttsResumeTimer) clearInterval(window._ttsResumeTimer);
                if (window._ttsWatchdogTimer) clearInterval(window._ttsWatchdogTimer);
                window._activeUtterance = null;
                window.speechSynthesis.cancel();
            } catch (_) {}
        }
    };

    // -------------------------------------------------------------------------
    // 6. Global Speech-to-Text (Voice Typing / Dictation Engine)
    // -------------------------------------------------------------------------
    let globalRecognition = null;
    let isDictating = false;
    let activeDictationTarget = null;
    let activeDictationBtn = null;
    let manualStopRequested = false;
    let autoSendCountdownTimer = null;

    function clearAutoSendCountdown() {
        if (autoSendCountdownTimer) {
            clearInterval(autoSendCountdownTimer);
            autoSendCountdownTimer = null;
        }
    }

    window.isVoiceDictating = function() {
        return isDictating;
    };

    window.toggleVoiceDictation = function(inputEl, micBtn, onFinishCallback, options = {}) {
        if (!inputEl) return;
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) {
            window.showToast('Voice typing requires Chrome, Edge, or a Web Speech supported browser.', 'warning');
            if (options && typeof options.onCancel === 'function') options.onCancel();
            return;
        }

        // If currently recording this target, toggle off manually (do not auto-send)
        if (isDictating && activeDictationTarget === inputEl) {
            manualStopRequested = true;
            window.stopVoiceDictation();
            if (options && typeof options.onCancel === 'function') options.onCancel();
            return;
        }

        // If currently recording another target, cancel that first
        if (isDictating) {
            manualStopRequested = true;
            window.stopVoiceDictation();
        }

        // Stop any active AI TTS before listening so mic does not capture AI voice
        if (window.stopSpeech) {
            window.stopSpeech();
        }

        try {
            globalRecognition = new SpeechRec();
            const currentLang = window.ajaxState ? window.ajaxState.getLanguage() : 'en';
            globalRecognition.lang = currentLang === 'hi' ? 'hi-IN' : 'en-US';
            globalRecognition.continuous = options && options.continuous === true;
            globalRecognition.interimResults = true;

            activeDictationTarget = inputEl;
            activeDictationBtn = micBtn;
            isDictating = true;
            manualStopRequested = false;

            // Save original placeholder
            if (!inputEl.getAttribute('data-original-ph')) {
                inputEl.setAttribute('data-original-ph', inputEl.getAttribute('placeholder') || '');
            }

            const existingValue = inputEl.value;

            if (micBtn) {
                micBtn.classList.add('recording', 'recording-pulse');
                const micIcon = micBtn.querySelector('i');
                if (micIcon) micIcon.className = 'fa-solid fa-microphone-lines';
            }

            if (window.playAudioTone) {
                window.playAudioTone('on');
            }

            inputEl.setAttribute('placeholder', currentLang === 'hi' ? 'सुन रहा हूँ... बोलिए...' : 'Listening... speak now...');
            if (window.showToast && !(options && options.silentToast)) {
                window.showToast(currentLang === 'hi' ? 'सुन रहा हूँ... बोलिए' : 'Listening... Speak now', 'info');
            }

            let sessionFinalText = existingValue ? existingValue + ' ' : '';
            const delaySec = Number(options && options.autoSendDelaySec ? options.autoSendDelaySec : 0);
            let countdownTriggeredSend = false;

            const scheduleAutoSendCountdown = () => {
                if (delaySec <= 0 || manualStopRequested) return;
                const currentText = (inputEl.value || '').trim();
                if (!currentText) return;

                clearAutoSendCountdown();
                let remaining = delaySec;
                if (typeof options.onCountdown === 'function') {
                    options.onCountdown(remaining, currentText);
                }

                autoSendCountdownTimer = setInterval(() => {
                    if (manualStopRequested) {
                        clearAutoSendCountdown();
                        return;
                    }
                    remaining -= 1;
                    const latestText = (inputEl.value || '').trim();
                    if (!latestText) {
                        clearAutoSendCountdown();
                        return;
                    }
                    if (remaining > 0) {
                        if (typeof options.onCountdown === 'function') {
                            options.onCountdown(remaining, latestText);
                        }
                    } else {
                        clearAutoSendCountdown();
                        countdownTriggeredSend = true;
                        if (typeof options.onCountdown === 'function') {
                            options.onCountdown(0, latestText);
                        }
                        window.stopVoiceDictation();
                        if (onFinishCallback && typeof onFinishCallback === 'function') {
                            onFinishCallback(latestText);
                        }
                    }
                }, 1000);
            };

            globalRecognition.onresult = (event) => {
                let interimTranscript = '';
                for (let i = event.resultIndex; i < event.results.length; ++i) {
                    const transcript = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        sessionFinalText += transcript + ' ';
                    } else {
                        interimTranscript += transcript;
                    }
                }
                inputEl.value = (sessionFinalText + interimTranscript).trim();
                inputEl.dispatchEvent(new Event('input', { bubbles: true }));
                scheduleAutoSendCountdown();
            };

            let lastSttError = null;

            globalRecognition.onerror = (e) => {
                lastSttError = e.error;
                console.warn('[STT] Speech recognition error:', e.error);
                if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
                    manualStopRequested = true;
                    clearAutoSendCountdown();
                    window.showToast('Microphone access denied. Please allow microphone permission.', 'error');
                } else if (e.error === 'no-speech') {
                    if (!(options && options.keepListening)) {
                        manualStopRequested = true;
                        clearAutoSendCountdown();
                        if (window.showToast) {
                            window.showToast(currentLang === 'hi' ? 'कोई आवाज़ नहीं सुनी — माइक बंद किया।' : 'No speech detected — mic stopped.', 'info');
                        }
                        window.stopVoiceDictation();
                    }
                    return;
                } else if (e.error === 'aborted') {
                    manualStopRequested = true;
                    clearAutoSendCountdown();
                } else {
                    manualStopRequested = true;
                    clearAutoSendCountdown();
                    window.showToast(`Voice typing: ${e.error}`, 'warning');
                }
                window.stopVoiceDictation();
            };

            globalRecognition.onend = () => {
                if (countdownTriggeredSend) {
                    window.stopVoiceDictation();
                    return;
                }
                const shouldAutoContinue = !manualStopRequested;
                const finalText = (inputEl.value || '').trim();
                // If 5s countdown is actively running, keep mic alive so mid-countdown speech appends to the same text
                if (shouldAutoContinue && finalText && autoSendCountdownTimer && globalRecognition) {
                    sessionFinalText = finalText + ' ';
                    setTimeout(() => {
                        if (!manualStopRequested && !countdownTriggeredSend && autoSendCountdownTimer && globalRecognition) {
                            try { globalRecognition.start(); } catch (_) {}
                        }
                    }, 80);
                    return;
                }
                window.stopVoiceDictation();
                if (shouldAutoContinue && finalText && onFinishCallback && typeof onFinishCallback === 'function') {
                    onFinishCallback(finalText);
                } else if (shouldAutoContinue && !finalText && options && options.keepListening && typeof options.onSilence === 'function') {
                    options.onSilence(lastSttError);
                } else if (options && typeof options.onCancel === 'function') {
                    options.onCancel();
                }
            };

            globalRecognition.start();

        } catch (err) {
            console.error('[STT] Failed to start speech recognition:', err);
            manualStopRequested = true;
            window.stopVoiceDictation();
            if (options && typeof options.onCancel === 'function') options.onCancel();
        }
    };

    window.stopVoiceDictation = function(preserveCountdown = false) {
        if (!preserveCountdown) {
            clearAutoSendCountdown();
        }
        if (isDictating && window.playAudioTone) {
            window.playAudioTone('off');
        }
        if (globalRecognition) {
            try {
                globalRecognition.stop();
            } catch (_) {}
            globalRecognition = null;
        }
        if (activeDictationBtn) {
            activeDictationBtn.classList.remove('recording', 'recording-pulse');
            const micIcon = activeDictationBtn.querySelector('i');
            if (micIcon) micIcon.className = 'fa-solid fa-microphone';
        }
        if (activeDictationTarget) {
            const originalPh = activeDictationTarget.getAttribute('data-original-ph');
            if (originalPh) {
                activeDictationTarget.setAttribute('placeholder', originalPh);
            }
        }
        isDictating = false;
        activeDictationTarget = null;
        activeDictationBtn = null;
    };

    window.formatThinkingBlocks = formatThinkingBlocks;
    window.renderMarkdown = renderMarkdown;

    // Initialize on page load
    document.addEventListener('DOMContentLoaded', () => {
        ensureLoaderDom();
        ensureToastContainer();
        ensureConfirmModalDom();
        loadVoices();
    });
})();
