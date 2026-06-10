// Application State
const state = {
    services: {},
    activeServiceId: 'websocket',
    autoScroll: true,
    logSearchQuery: ''
};

// DOM Elements
const connLed = document.getElementById('conn-led');
const connStatus = document.getElementById('conn-status');
const terminalScreen = document.getElementById('terminal-screen');
const tabButtons = document.querySelectorAll('.tab-btn');
const activeTabTitle = document.getElementById('active-tab-title');
const logSearchInput = document.getElementById('log-search');
const toggleAutoscrollBtn = document.getElementById('toggle-autoscroll');
const clearConsoleBtn = document.getElementById('clear-console');
const downloadLogsBtn = document.getElementById('download-logs');

// Connect WebSocket
let socket = null;
function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    updateConnectionStatus('connecting', 'Σύνδεση...');
    
    socket = new WebSocket(wsUrl);
    
    socket.onopen = () => {
        updateConnectionStatus('connected', 'Συνδεδεμένο');
        // Retrieve initial logs for all services
        initializeLogs();
    };
    
    socket.onclose = () => {
        updateConnectionStatus('disconnected', 'Αποσυνδέθηκε (Επανασύνδεση...)');
        setTimeout(connectWebSocket, 3000);
    };
    
    socket.onerror = (err) => {
        console.error('WebSocket error:', err);
        socket.close();
    };
    
    socket.onmessage = (event) => {
        if (event.data === 'pong') return;
        
        try {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(data);
        } catch (e) {
            console.error('Error parsing WS message:', e);
        }
    };
}

// WebSocket Message Handler
function handleWebSocketMessage(data) {
    switch (data.type) {
        case 'init':
            // Populate state with service data
            data.services.forEach(s => {
                state.services[s.id] = {
                    id: s.id,
                    name: s.name,
                    status: s.status,
                    pid: s.pid,
                    uptime: s.uptime,
                    logs: state.services[s.id]?.logs || [] // Keep logs if already initialized
                };
                updateServiceCardUI(s.id);
            });
            break;
            
        case 'status':
            const sId = data.service_id;
            if (state.services[sId]) {
                state.services[sId].status = data.status;
                state.services[sId].pid = data.pid || null;
                if (data.status === 'stopped') {
                    state.services[sId].uptime = 0;
                    resetMetrics(sId);
                }
                updateServiceCardUI(sId);
            }
            break;
            
        case 'metrics':
            const mId = data.service_id;
            if (state.services[mId]) {
                state.services[mId].uptime = data.metrics.uptime;
                updateMetricsUI(mId, data.metrics);
            }
            break;
            
        case 'log':
            const logId = data.service_id;
            if (state.services[logId]) {
                state.services[logId].logs.push(data.log);
                // Keep local logs buffer matching backend size (1000 lines)
                if (state.services[logId].logs.length > 1000) {
                    state.services[logId].logs.shift();
                }
                
                // Append directly to screen if this is the active service
                if (logId === state.activeServiceId) {
                    appendSingleLogToTerminal(data.log);
                }
            }
            break;
    }
}

// Update Global Connection Indicator
function updateConnectionStatus(status, text) {
    connLed.className = 'led-indicator';
    connLed.classList.add(status);
    connStatus.textContent = text;
    
    if (status === 'connected') {
        connLed.classList.add('pulsing');
    } else {
        connLed.classList.remove('pulsing');
    }
}

// Initialize logs from REST endpoint on startup
async function initializeLogs() {
    for (const serviceId of Object.keys(state.services)) {
        try {
            const res = await fetch(`/api/logs/${serviceId}`);
            const data = await res.json();
            if (state.services[serviceId]) {
                state.services[serviceId].logs = data.logs || [];
            }
        } catch (e) {
            console.error(`Error fetching historical logs for ${serviceId}:`, e);
        }
    }
    // Render logs for current active tab
    renderTerminalLogs();
}

// Reset Card Metrics
function resetMetrics(serviceId) {
    const cpuEl = document.getElementById(`cpu-${serviceId}`);
    const ramEl = document.getElementById(`ram-${serviceId}`);
    const uptimeEl = document.getElementById(`uptime-${serviceId}`);
    
    if (cpuEl) cpuEl.textContent = '-';
    if (ramEl) ramEl.textContent = '-';
    if (uptimeEl) uptimeEl.textContent = '-';
}

// Update Metrics UI
function updateMetricsUI(serviceId, metrics) {
    const cpuEl = document.getElementById(`cpu-${serviceId}`);
    const ramEl = document.getElementById(`ram-${serviceId}`);
    const uptimeEl = document.getElementById(`uptime-${serviceId}`);
    
    if (cpuEl) cpuEl.textContent = `${metrics.cpu}%`;
    if (ramEl) ramEl.textContent = `${metrics.memory} MB`;
    if (uptimeEl) uptimeEl.textContent = formatUptime(metrics.uptime);
}

// Update Service Card UI elements (LEDs, buttons, state texts)
function updateServiceCardUI(id) {
    const service = state.services[id];
    if (!service) return;
    
    const cardEl = document.getElementById(`card-${id}`);
    const ledEl = document.getElementById(`led-${id}`);
    const pidEl = document.getElementById(`pid-${id}`);
    const startBtn = document.getElementById(`start-${id}`);
    const stopBtn = document.getElementById(`stop-${id}`);
    
    if (cardEl) cardEl.classList.remove('loading');
    
    // Set LED Class
    if (ledEl) {
        ledEl.className = `led pulsing ${service.status}`;
    }
    
    // Set PID tag
    if (pidEl) {
        pidEl.textContent = service.pid ? `PID: ${service.pid}` : 'PID: -';
    }
    
    // Enable/Disable buttons based on status
    if (startBtn && stopBtn) {
        if (service.status === 'stopped') {
            startBtn.disabled = false;
            startBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg> Start';
            stopBtn.disabled = true;
            stopBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><path d="M6 6h12v12H6z"/></svg> Stop';
        } else if (service.status === 'running') {
            startBtn.disabled = true;
            startBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg> Start';
            stopBtn.disabled = false;
            stopBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><path d="M6 6h12v12H6z"/></svg> Stop';
        } else if (service.status === 'starting') {
            startBtn.disabled = true;
            startBtn.innerHTML = '<svg class="spinner" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="8"/></svg> Starting';
            stopBtn.disabled = true;
        } else if (service.status === 'stopping') {
            startBtn.disabled = true;
            stopBtn.disabled = true;
            stopBtn.innerHTML = '<svg class="spinner" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="8"/></svg> Stopping';
        }
    }
}

// Format seconds into readable uptime: HHh MMm SSs
function formatUptime(secs) {
    if (secs === null || secs === undefined) return '-';
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    
    let parts = [];
    if (h > 0) parts.push(`${h}h`);
    if (m > 0 || h > 0) parts.push(`${m}m`);
    parts.push(`${s}s`);
    
    return parts.join(' ');
}

// Render all logs in the terminal for the active service
function renderTerminalLogs() {
    terminalScreen.innerHTML = '';
    const service = state.services[state.activeServiceId];
    if (!service || !service.logs || service.logs.length === 0) {
        terminalScreen.innerHTML = '<div class="log-line system-line">--- Δεν υπάρχουν logs για εμφάνιση ---</div>';
        return;
    }
    
    // Filter & append logs
    let renderedCount = 0;
    service.logs.forEach(log => {
        if (shouldShowLog(log)) {
            appendLogDOM(log);
            renderedCount++;
        }
    });
    
    if (renderedCount === 0 && state.logSearchQuery !== '') {
        terminalScreen.innerHTML = '<div class="log-line system-line">--- Δεν βρέθηκαν logs που να ταιριάζουν με το φίλτρο ---</div>';
    }
    
    scrollToBottom();
}

// Append a single log entry to the terminal screen
function appendSingleLogToTerminal(log) {
    // If the screen currently shows the "no logs" notice, clear it
    if (terminalScreen.querySelector('.system-line') && 
        (terminalScreen.textContent.includes('Δεν υπάρχουν logs') || terminalScreen.textContent.includes('Terminal Initialized'))) {
        terminalScreen.innerHTML = '';
    }
    
    if (shouldShowLog(log)) {
        appendLogDOM(log);
        scrollToBottom();
    }
}

// Helper: check if a log matches the search filter
function shouldShowLog(log) {
    if (!state.logSearchQuery) return true;
    const query = state.logSearchQuery.toLowerCase();
    return log.text.toLowerCase().includes(query);
}

// Helper: append log DOM node
function appendLogDOM(log) {
    const logRow = document.createElement('div');
    logRow.className = `log-line ${log.type}-line`;
    
    // Format timestamp
    const date = new Date(log.timestamp * 1000);
    const timeStr = date.toLocaleTimeString('el-GR', { hour12: false });
    
    const tsSpan = document.createElement('span');
    tsSpan.className = 'log-ts';
    tsSpan.textContent = `[${timeStr}]`;
    
    logRow.appendChild(tsSpan);
    logRow.appendChild(document.createTextNode(log.text));
    
    terminalScreen.appendChild(logRow);
}

// Helper: scroll terminal screen to bottom
function scrollToBottom() {
    if (state.autoScroll) {
        terminalScreen.scrollTop = terminalScreen.scrollHeight;
    }
}

// API Trigger: Start Service
async function startService(id) {
    try {
        const res = await fetch(`/api/start/${id}`, { method: 'POST' });
        if (!res.ok) {
            const errData = await res.json();
            alert(`Σφάλμα κατά την εκκίνηση: ${errData.detail}`);
        }
    } catch (e) {
        console.error(`Error starting service ${id}:`, e);
        alert(`Σφάλμα δικτύου κατά την εκκίνηση της διεργασίας: ${id}`);
    }
}

// API Trigger: Stop Service
async function stopService(id) {
    try {
        const res = await fetch(`/api/stop/${id}`, { method: 'POST' });
        if (!res.ok) {
            const errData = await res.json();
            alert(`Σφάλμα κατά τον τερματισμό: ${errData.detail}`);
        }
    } catch (e) {
        console.error(`Error stopping service ${id}:`, e);
        alert(`Σφάλμα δικτύου κατά τον τερματισμό της διεργασίας: ${id}`);
    }
}

// API Trigger: Clear logs
async function clearLogs(id) {
    try {
        await fetch(`/api/clear_logs/${id}`, { method: 'POST' });
        if (state.services[id]) {
            state.services[id].logs = [];
        }
        if (id === state.activeServiceId) {
            renderTerminalLogs();
        }
    } catch (e) {
        console.error(`Error clearing logs:`, e);
    }
}

// Action: Download Logs
function downloadLogs() {
    const service = state.services[state.activeServiceId];
    if (!service || !service.logs || service.logs.length === 0) {
        alert('Δεν υπάρχουν logs για λήψη.');
        return;
    }
    
    const textLines = service.logs.map(log => {
        const date = new Date(log.timestamp * 1000);
        const timeStr = date.toLocaleTimeString('el-GR', { hour12: false });
        return `[${timeStr}] [${log.type.toUpperCase()}] ${log.text}`;
    }).join('\n');
    
    const blob = new Blob([textLines], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    
    const a = document.createElement('a');
    a.href = url;
    a.download = `${service.id}_logs_${Math.floor(Date.now() / 1000)}.txt`;
    document.body.appendChild(a);
    a.click();
    
    setTimeout(() => {
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }, 0);
}

// Setup Event Listeners
function setupEventListeners() {
    // Start / Stop Card Buttons
    const processCardsContainer = document.getElementById('process-cards');
    processCardsContainer.addEventListener('click', (e) => {
        const btn = e.target.closest('.btn');
        if (!btn) return;
        
        const isStart = btn.classList.contains('btn-start');
        const id = btn.id.replace(isStart ? 'start-' : 'stop-', '');
        
        if (isStart) {
            startService(id);
        } else {
            stopService(id);
        }
    });
    
    // Tab switching
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            const serviceId = btn.getAttribute('data-service');
            state.activeServiceId = serviceId;
            
            // Update title
            activeTabTitle.textContent = `${btn.textContent.trim()} logs`;
            
            // Clear search filter input on tab change
            logSearchInput.value = '';
            state.logSearchQuery = '';
            
            // Render logs for selected service
            renderTerminalLogs();
        });
    });
    
    // Search filter input
    logSearchInput.addEventListener('input', (e) => {
        state.logSearchQuery = e.target.value;
        renderTerminalLogs();
    });
    
    // Clear button
    clearConsoleBtn.addEventListener('click', () => {
        if (confirm(`Είστε σίγουροι ότι θέλετε να καθαρίσετε τα logs για το: ${state.services[state.activeServiceId]?.name || state.activeServiceId};`)) {
            clearLogs(state.activeServiceId);
        }
    });
    
    // Download button
    downloadLogsBtn.addEventListener('click', downloadLogs);
    
    // Auto Scroll toggle
    toggleAutoscrollBtn.addEventListener('click', () => {
        state.autoScroll = !state.autoScroll;
        toggleAutoscrollBtn.classList.toggle('active', state.autoScroll);
        toggleAutoscrollBtn.innerHTML = state.autoScroll 
            ? '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="7 13 12 18 17 13"></polyline><polyline points="7 6 12 11 17 6"></polyline></svg> Auto-Scroll: On' 
            : '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line></svg> Auto-Scroll: Off';
        if (state.autoScroll) {
            scrollToBottom();
        }
    });
    // Set initial auto scroll active state in CSS
    toggleAutoscrollBtn.classList.add('active');
}

// Initializer
function init() {
    setupEventListeners();
    connectWebSocket();
}

// Run when DOM is ready
document.addEventListener('DOMContentLoaded', init);
