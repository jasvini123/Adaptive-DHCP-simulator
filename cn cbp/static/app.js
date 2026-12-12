/**
 * Adaptive IPAM & DHCP Pool Optimization SPA Engine
 * Client-Side Controller, Chart.js Integrations, and Safe Polling Guardrail.
 */

// Global State
const state = {
    simTime: 0.0,
    config: {
        subnet: "192.168.1.0/24",
        start_ip: "192.168.1.10",
        end_ip: "192.168.1.50",
        base_lease: 120.0,
        min_lease: 15.0,
        max_lease: 480.0,
        mode: "ADAPTIVE",
    },
    utilizationPct: 0.0,
    addresses: [],
    leases: [],
    devices: [],
    events: [],
    selectedIp: null,
    pollingInterval: null,
    charts: {
        utilizationLine: null,
        overheadBar: null,
    }
};

// -----------------------------------------------------------------------------
// TOAST NOTIFICATION SYSTEM
// -----------------------------------------------------------------------------
function showToast(message, type = 'info', duration = 4000) {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = 'pointer-events-auto transform transition-all duration-300 ease-out translate-y-2 opacity-0 flex items-start gap-3 p-3.5 rounded-xl text-xs font-mono shadow-2xl backdrop-blur-md border';

    let icon = 'ℹ️';
    let borderClass = 'border-blue-500/30 bg-slate-900/90 text-blue-200';

    if (type === 'success') {
        icon = '✅';
        borderClass = 'border-emerald-500/40 bg-slate-900/90 text-emerald-200';
    } else if (type === 'error') {
        icon = '❌';
        borderClass = 'border-rose-500/40 bg-slate-900/90 text-rose-200';
    } else if (type === 'warning') {
        icon = '⚠️';
        borderClass = 'border-amber-500/40 bg-slate-900/90 text-amber-200';
    }

    toast.className += ` ${borderClass}`;
    toast.innerHTML = `
        <span class="text-sm mt-0.5">${icon}</span>
        <div class="flex-1 leading-snug">${message}</div>
        <button class="text-slate-400 hover:text-white font-bold ml-1 text-sm leading-none" onclick="this.parentElement.remove()">&times;</button>
    `;

    container.appendChild(toast);

    // Trigger animation
    requestAnimationFrame(() => {
        toast.classList.remove('translate-y-2', 'opacity-0');
        toast.classList.add('translate-y-0', 'opacity-100');
    });

    setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-y-2');
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// -----------------------------------------------------------------------------
// SAFE POLLING & TECHNICAL FORM GUARDRAIL
// -----------------------------------------------------------------------------
function isUserTyping() {
    const activeEl = document.activeElement;
    return !!(activeEl && (activeEl.tagName === 'INPUT' || activeEl.tagName === 'SELECT' || activeEl.tagName === 'TEXTAREA'));
}

// -----------------------------------------------------------------------------
// API CLIENT
// -----------------------------------------------------------------------------
async function fetchApi(endpoint, method = 'GET', body = null) {
    try {
        const options = {
            method,
            headers: { 'Content-Type': 'application/json' },
        };
        if (body) options.body = JSON.stringify(body);

        const response = await fetch(`/api${endpoint}`, options);
        const data = await response.json();

        if (!response.ok && !data.success) {
            throw new Error(data.message || data.error || `HTTP ${response.status}`);
        }
        return data;
    } catch (err) {
        console.error(`API Error on ${endpoint}:`, err);
        throw err;
    }
}

// -----------------------------------------------------------------------------
// CORE DATA FETCHERS & SYNC
// -----------------------------------------------------------------------------
async function syncDashboardState() {
    try {
        await Promise.all([
            fetchPoolStatus(),
            fetchAddresses(),
            fetchLeases(),
            fetchDevices(),
            fetchEvents()
        ]);
        updateInspector();
    } catch (err) {
        console.warn('Dashboard sync cycle error:', err);
    }
}

async function fetchPoolStatus() {
    const res = await fetchApi('/pool/status');
    if (!res.success) return;

    const s = res.status;
    state.simTime = s.sim_time;
    state.utilizationPct = s.utilization_pct;
    state.config = s.config;

    // Update Virtual Clock Widget
    const hours = Math.floor(s.sim_time / 60);
    const mins = Math.floor(s.sim_time % 60);
    document.getElementById('simClockDisplay').innerText = `t = ${s.sim_time.toFixed(1)}m (${hours}h ${mins}m)`;

    // Update Mode Toggle UI
    const isAdaptive = s.config.mode.toUpperCase() === 'ADAPTIVE';
    const adaptiveBtn = document.getElementById('modeAdaptiveBtn');
    const fixedBtn = document.getElementById('modeFixedBtn');

    if (isAdaptive) {
        adaptiveBtn.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-blue-600 text-white shadow-md shadow-blue-500/20 transition";
        fixedBtn.className = "px-3 py-1 text-xs font-semibold rounded-lg text-slate-400 hover:text-white transition";
        document.getElementById('inspectorModeBadge').innerText = "ADAPTIVE MODE";
        document.getElementById('inspectorModeBadge').className = "text-xs font-mono px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 font-semibold";
    } else {
        fixedBtn.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-slate-700 text-white shadow-md transition";
        adaptiveBtn.className = "px-3 py-1 text-xs font-semibold rounded-lg text-slate-400 hover:text-white transition";
        document.getElementById('inspectorModeBadge').innerText = "FIXED LEASE MODE";
        document.getElementById('inspectorModeBadge').className = "text-xs font-mono px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-semibold";
    }

    // Update KPI Cards
    document.getElementById('kpiUtilization').innerText = `${s.utilization_pct.toFixed(1)}%`;
    document.getElementById('kpiAllocatedSub').innerText = `(${s.allocated_ips} / ${s.usable_ips})`;
    document.getElementById('kpiUsableIps').innerText = s.usable_ips;
    document.getElementById('kpiSubnetText').innerText = s.config.subnet;
    document.getElementById('kpiLeasedCount').innerText = s.leased_ips;
    document.getElementById('kpiActiveLeasesSub').innerText = `${s.active_leases_count} active sessions`;
    document.getElementById('kpiFreeCount').innerText = s.free_ips;
    document.getElementById('kpiFreePctSub').innerText = `${((s.free_ips / Math.max(1, s.usable_ips)) * 100).toFixed(0)}% available`;
    document.getElementById('kpiQuarantinedCount').innerText = s.quarantined_ips;
    document.getElementById('kpiQuarantinedSub').innerText = s.quarantined_ips > 0 ? `${s.quarantined_ips} conflict(s) isolated` : '0 collisions detected';
    document.getElementById('poolRangeBadge').innerText = `${s.config.start_ip} - ${s.config.end_ip}`;

    // KPI Utilization Bar styling
    const bar = document.getElementById('kpiUtilBar');
    bar.style.width = `${Math.min(100, s.utilization_pct)}%`;
    const badge = document.getElementById('utilizationBadge');

    if (s.utilization_pct > 80) {
        bar.className = "h-full bg-rose-500 rounded-full transition-all duration-500";
        badge.className = "px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/15 text-rose-400";
        badge.innerText = "CRITICAL (AGGRESSIVE LEASES)";
    } else if (s.utilization_pct >= 50) {
        bar.className = "h-full bg-amber-500 rounded-full transition-all duration-500";
        badge.className = "px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-400";
        badge.innerText = "MODERATE (BASELINE)";
    } else {
        bar.className = "h-full bg-emerald-500 rounded-full transition-all duration-500";
        badge.className = "px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-400";
        badge.innerText = "OPTIMAL (GENEROUS LEASES)";
    }
}

async function fetchAddresses() {
    const res = await fetchApi('/pool/addresses');
    if (!res.success) return;
    state.addresses = res.addresses;
    renderIpGrid();
}

async function fetchLeases() {
    const res = await fetchApi('/pool/leases?status=all');
    if (!res.success) return;
    state.leases = res.leases;
    renderLeasesTable();
}

async function fetchDevices() {
    const res = await fetchApi('/devices');
    if (!res.success) return;
    state.devices = res.devices;
    renderDevicesTable();
}

async function fetchEvents() {
    const res = await fetchApi('/events?limit=50');
    if (!res.success) return;
    state.events = res.events;
    renderTerminalEvents();
}

// -----------------------------------------------------------------------------
// IP POOL GRID VISUALIZER
// -----------------------------------------------------------------------------
function renderIpGrid() {
    const container = document.getElementById('ipGridContainer');
    if (!container) return;

    const filterVal = (document.getElementById('ipGridFilterInput')?.value || '').toLowerCase().trim();

    container.innerHTML = '';

    state.addresses.forEach(item => {
        // Filter matching
        if (filterVal) {
            const matchIp = item.ip.toLowerCase().includes(filterVal);
            const matchDev = (item.device_id || '').toLowerCase().includes(filterVal);
            const matchStatus = item.status.toLowerCase().includes(filterVal);
            if (!matchIp && !matchDev && !matchStatus) return;
        }

        const tile = document.createElement('div');
        tile.className = 'group relative rounded-xl p-2.5 font-mono cursor-pointer border transition-all duration-200 flex flex-col justify-between select-none shadow-sm ';

        let colorClasses = '';
        let badgeColor = '';

        if (item.status === 'FREE') {
            colorClasses = 'bg-emerald-500/10 border-emerald-500/30 hover:border-emerald-400 hover:bg-emerald-500/20 text-emerald-300';
            badgeColor = 'bg-emerald-500/20 text-emerald-400';
        } else if (item.status === 'LEASED') {
            colorClasses = 'bg-blue-500/10 border-blue-500/30 hover:border-blue-400 hover:bg-blue-500/20 text-blue-300';
            badgeColor = 'bg-blue-500/20 text-blue-400';
        } else if (item.status === 'RESERVED') {
            colorClasses = 'bg-purple-500/10 border-purple-500/30 hover:border-purple-400 hover:bg-purple-500/20 text-purple-300';
            badgeColor = 'bg-purple-500/20 text-purple-400';
        } else if (item.status === 'QUARANTINED') {
            colorClasses = 'bg-rose-500/15 border-rose-500/40 hover:border-rose-400 hover:bg-rose-500/25 text-rose-300';
            badgeColor = 'bg-rose-500/20 text-rose-400';
        }

        tile.className += colorClasses;

        // Extract last octet
        const octet = item.ip.split('.').pop();
        const shortDevice = item.device_id ? item.device_id.replace(/^device-/, '#') : '';

        tile.innerHTML = `
            <div class="flex items-center justify-between">
                <span class="font-bold text-xs text-white">.${octet}</span>
                <span class="w-1.5 h-1.5 rounded-full ${item.status === 'FREE' ? 'bg-emerald-400' : item.status === 'LEASED' ? 'bg-blue-400' : item.status === 'RESERVED' ? 'bg-purple-400' : 'bg-rose-400'}"></span>
            </div>
            <div class="mt-1 flex items-center justify-between text-[10px]">
                <span class="px-1 py-0.2 rounded font-semibold ${badgeColor}">${item.status.substring(0, 4)}</span>
                <span class="truncate max-w-[50px] text-slate-400 text-[9px] font-mono">${shortDevice}</span>
            </div>
        `;

        // Event listeners
        tile.addEventListener('mouseenter', () => selectIpDetail(item));
        tile.addEventListener('click', () => {
            selectIpDetail(item);
            populateFormWithIp(item.ip);
        });

        container.appendChild(tile);
    });
}

function selectIpDetail(item) {
    state.selectedIp = item.ip;
    document.getElementById('detailBoxIp').innerText = item.ip;
    
    const statusBadge = document.getElementById('detailBoxStatus');
    statusBadge.innerText = item.status;

    let badgeClass = "px-2 py-0.5 rounded text-[10px] font-bold ";
    if (item.status === 'FREE') badgeClass += "bg-emerald-500/20 text-emerald-400";
    else if (item.status === 'LEASED') badgeClass += "bg-blue-500/20 text-blue-400";
    else if (item.status === 'RESERVED') badgeClass += "bg-purple-500/20 text-purple-400";
    else if (item.status === 'QUARANTINED') badgeClass += "bg-rose-500/20 text-rose-400";
    statusBadge.className = badgeClass;

    const actionContainer = document.getElementById('detailBoxActions');
    actionContainer.innerHTML = '';

    if (item.status === 'FREE') {
        actionContainer.innerHTML = `
            <button onclick="setReservationIp('${item.ip}')" class="px-2 py-1 rounded bg-purple-600/80 hover:bg-purple-600 text-white font-mono text-[10px]">Reserve</button>
            <button onclick="setQuarantineIp('${item.ip}')" class="px-2 py-1 rounded bg-rose-600/80 hover:bg-rose-600 text-white font-mono text-[10px]">Quarantine</button>
        `;
    } else if (item.status === 'LEASED') {
        actionContainer.innerHTML = `
            <span class="text-slate-400 text-[11px] font-mono">Bound: <strong class="text-white">${item.device_id}</strong></span>
            <button onclick="quickReleaseDevice('${item.device_id}')" class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[10px]">Release</button>
            <button onclick="setQuarantineIp('${item.ip}')" class="px-2 py-1 rounded bg-rose-600/80 hover:bg-rose-600 text-white font-mono text-[10px]">Simulate Conflict</button>
        `;
    } else if (item.status === 'QUARANTINED') {
        actionContainer.innerHTML = `
            <span class="text-rose-400 text-[10px] truncate max-w-[180px]" title="${item.quarantine_reason || ''}">${item.quarantine_reason || 'Conflicted'}</span>
            <button onclick="quickUnquarantine('${item.ip}')" class="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-[10px]">Unquarantine</button>
        `;
    } else if (item.status === 'RESERVED') {
        actionContainer.innerHTML = `
            <span class="text-purple-300 text-[11px] font-mono">Reserved: <strong class="text-white">${item.reserved_device_id || item.device_id}</strong></span>
            <button onclick="setQuarantineIp('${item.ip}')" class="px-2 py-1 rounded bg-rose-600/80 hover:bg-rose-600 text-white font-mono text-[10px]">Quarantine</button>
        `;
    }
}

function populateFormWithIp(ip) {
    if (!isUserTyping()) {
        const reserveTarget = document.getElementById('reserveTargetIp');
        if (reserveTarget) reserveTarget.value = ip;
        const quarTarget = document.getElementById('quarantineTargetIp');
        if (quarTarget) quarTarget.value = ip;
    }
}

function setReservationIp(ip) {
    switchActionTab('tabReserve');
    const input = document.getElementById('reserveTargetIp');
    if (input) input.value = ip;
}

function setQuarantineIp(ip) {
    switchActionTab('tabReserve');
    const input = document.getElementById('quarantineTargetIp');
    if (input) input.value = ip;
}

// -----------------------------------------------------------------------------
// ADAPTIVE ENGINE INSPECTOR (Live Math Breakdown)
// -----------------------------------------------------------------------------
function updateInspector() {
    const baseLease = state.config.base_lease || 120.0;
    const utilPct = state.utilizationPct || 0.0;
    const selectedClass = document.getElementById('actionDeviceClass')?.value || 'Employee';

    // Utilization Factor
    let fUtil = 1.0;
    if (utilPct < 50.0) fUtil = 1.5;
    else if (utilPct <= 80.0) fUtil = 1.0;
    else fUtil = 0.5;

    // Class Factor
    let fClass = 1.0;
    if (selectedClass === 'Guest') fClass = 0.5;
    else if (selectedClass === 'Employee') fClass = 1.0;
    else if (selectedClass === 'Server') fClass = 2.0;
    else if (selectedClass === 'Printer/IoT') fClass = 2.0;

    // Stability factor
    let fStab = 1.0; // Assume new unless verified stable in devices registry
    const deviceId = document.getElementById('actionDeviceId')?.value?.trim();
    if (deviceId) {
        const dev = state.devices.find(d => d.device_id === deviceId);
        if (dev && dev.is_stable) fStab = 1.5;
    }

    const isFixed = state.config.mode.toUpperCase() === 'FIXED';

    let rawLease = baseLease;
    let finalLease = baseLease;
    let reason = "Fixed lease mode active (adaptive multipliers bypassed)";

    if (!isFixed) {
        rawLease = baseLease * fUtil * fClass * fStab;
        const minL = state.config.min_lease || 15.0;
        const maxL = state.config.max_lease || 480.0;

        if (rawLease < minL) {
            finalLease = minL;
            reason = `Clamped below minimum bound (${minL} mins)`;
        } else if (rawLease > maxL) {
            finalLease = maxL;
            reason = `Clamped above maximum bound (${maxL} mins)`;
        } else {
            finalLease = rawLease;
            reason = `Bounded naturally within [${minL}, ${maxL}] mins`;
        }
    }

    document.getElementById('mathBaseLease').innerText = `${baseLease}m`;
    document.getElementById('mathUtilFactor').innerText = isFixed ? 'F_util (1.0)' : `F_util (${fUtil})`;
    document.getElementById('mathClassFactor').innerText = isFixed ? 'F_class (1.0)' : `F_class (${fClass})`;
    document.getElementById('mathStabFactor').innerText = isFixed ? 'F_stab (1.0)' : `F_stab (${fStab})`;
    document.getElementById('mathRawLease').innerText = `${rawLease.toFixed(1)}m`;
    document.getElementById('mathFinalLease').innerText = `${finalLease.toFixed(1)} mins`;
    document.getElementById('mathClampingReason').innerText = reason;
}

// -----------------------------------------------------------------------------
// TERMINAL EVENT LOG
// -----------------------------------------------------------------------------
function renderTerminalEvents() {
    const container = document.getElementById('terminalEventLog');
    if (!container) return;

    container.innerHTML = '';

    state.events.forEach(evt => {
        const line = document.createElement('div');
        line.className = 'flex items-start gap-2 py-0.5 border-b border-white/[0.02] hover:bg-white/[0.02] transition';

        let color = 'text-slate-400';
        if (evt.event_type.includes('DISCOVER')) color = 'text-blue-400';
        else if (evt.event_type.includes('OFFER')) color = 'text-indigo-400';
        else if (evt.event_type.includes('REQUEST')) color = 'text-purple-400';
        else if (evt.event_type.includes('ACK')) color = 'text-emerald-400 font-semibold';
        else if (evt.event_type.includes('RENEW')) color = 'text-cyan-400';
        else if (evt.event_type.includes('RELEASE')) color = 'text-slate-300';
        else if (evt.event_type.includes('SILENT')) color = 'text-amber-400';
        else if (evt.event_type.includes('EXPIRED')) color = 'text-rose-400';
        else if (evt.event_type.includes('QUARANTINED')) color = 'text-rose-500 font-bold';
        else if (evt.event_type.includes('RECLAIMED')) color = 'text-emerald-300';

        line.innerHTML = `
            <span class="text-slate-600 font-mono select-none text-[10px] min-w-[50px]">[t=${evt.sim_time.toFixed(1)}m]</span>
            <span class="font-bold text-[10px] min-w-[95px] uppercase ${color}">${evt.event_type}</span>
            <span class="text-slate-300 flex-1 text-[11px] leading-tight">${evt.message}</span>
        `;
        container.appendChild(line);
    });

    const autoScroll = document.getElementById('autoScrollCheck')?.checked;
    if (autoScroll) {
        container.scrollTop = container.scrollHeight;
    }
}

function clearEventLogView() {
    const container = document.getElementById('terminalEventLog');
    if (container) container.innerHTML = '<div class="text-slate-600 italic">Event stream cleared in view.</div>';
}

// -----------------------------------------------------------------------------
// LEASES & DEVICES TABLES
// -----------------------------------------------------------------------------
function switchTableTab(tabId) {
    const leasesContainer = document.getElementById('leasesTableContainer');
    const devicesContainer = document.getElementById('devicesTableContainer');
    const btnLeases = document.getElementById('btnTabLeases');
    const btnDevices = document.getElementById('btnTabDevices');

    if (tabId === 'leasesTab') {
        leasesContainer.classList.remove('hidden');
        devicesContainer.classList.add('hidden');
        btnLeases.className = "text-sm font-bold pb-1 text-white border-b-2 border-blue-500 transition";
        btnDevices.className = "text-sm font-bold pb-1 text-slate-400 hover:text-white border-b-2 border-transparent transition";
    } else {
        leasesContainer.classList.add('hidden');
        devicesContainer.classList.remove('hidden');
        btnDevices.className = "text-sm font-bold pb-1 text-white border-b-2 border-blue-500 transition";
        btnLeases.className = "text-sm font-bold pb-1 text-slate-400 hover:text-white border-b-2 border-transparent transition";
    }
}

function renderLeasesTable() {
    const tbody = document.getElementById('leasesTableBody');
    if (!tbody) return;

    const filterVal = document.getElementById('leaseStatusFilter')?.value || 'all';
    document.getElementById('tableLeasesCount').innerText = state.leases.length;

    tbody.innerHTML = '';

    const filtered = state.leases.filter(l => {
        if (filterVal === 'active') return l.is_active;
        if (filterVal === 'expired') return !l.is_active;
        return true;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-center py-6 text-slate-500 italic">No leases match the current filter.</td></tr>`;
        return;
    }

    filtered.forEach(l => {
        const remaining = Math.max(0.0, l.expiry_time - state.simTime);
        const tr = document.createElement('tr');
        tr.className = "hover:bg-white/[0.02] border-b border-white/5 transition";

        const statusBadge = l.is_active
            ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-500/15 text-blue-400">ACTIVE</span>`
            : `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-800 text-slate-500">EXPIRED</span>`;

        tr.innerHTML = `
            <td class="py-2.5 px-3 font-bold text-white">${l.ip_address}</td>
            <td class="py-2.5 px-3 text-slate-300 font-semibold">${l.device_id}</td>
            <td class="py-2.5 px-3 text-slate-400">${l.start_time.toFixed(1)}m</td>
            <td class="py-2.5 px-3 text-slate-400">${l.expiry_time.toFixed(1)}m</td>
            <td class="py-2.5 px-3 text-slate-500">${l.t1_renewal.toFixed(1)}m</td>
            <td class="py-2.5 px-3 text-slate-500">${l.t2_rebind.toFixed(1)}m</td>
            <td class="py-2.5 px-3 font-bold ${l.is_active && remaining < 15 ? 'text-amber-400' : 'text-slate-300'}">${l.is_active ? remaining.toFixed(1) + 'm' : '0.0m'}</td>
            <td class="py-2.5 px-3">${statusBadge}</td>
        `;
        tbody.appendChild(tr);
    });
}

function renderDevicesTable() {
    const tbody = document.getElementById('devicesTableBody');
    if (!tbody) return;

    document.getElementById('tableDevicesCount').innerText = state.devices.length;
    tbody.innerHTML = '';

    if (state.devices.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center py-6 text-slate-500 italic">No devices registered in behavioral history yet.</td></tr>`;
        return;
    }

    state.devices.forEach(d => {
        const tr = document.createElement('tr');
        tr.className = "hover:bg-white/[0.02] border-b border-white/5 transition";

        const statusBadge = d.is_stable
            ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">Stable (1.5x)</span>`
            : `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-800 text-slate-400">New/Unstable (1.0x)</span>`;

        tr.innerHTML = `
            <td class="py-2.5 px-3 font-bold text-white">${d.device_id}</td>
            <td class="py-2.5 px-3 text-slate-300">${d.device_class}</td>
            <td class="py-2.5 px-3 text-slate-400">${d.completed_sessions}</td>
            <td class="py-2.5 px-3 text-slate-400">${d.total_dwell_mins.toFixed(1)}m</td>
            <td class="py-2.5 px-3 font-bold text-white">${d.avg_dwell_mins.toFixed(1)}m</td>
            <td class="py-2.5 px-3">${statusBadge}</td>
        `;
        tbody.appendChild(tr);
    });
}

// -----------------------------------------------------------------------------
// USER ACTIONS & PROTOCOL DISPATCHER
// -----------------------------------------------------------------------------
function switchActionTab(tabId) {
    const tabs = ['tabDhcp', 'tabReserve', 'tabScenarios'];
    const btns = ['tabDhcpBtn', 'tabReserveBtn', 'tabScenariosBtn'];

    tabs.forEach((t, i) => {
        const el = document.getElementById(t);
        const btn = document.getElementById(btns[i]);
        if (t === tabId) {
            el.classList.remove('hidden');
            btn.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-blue-600 text-white transition";
        } else {
            el.classList.add('hidden');
            btn.className = "px-3 py-1 text-xs font-semibold rounded-lg text-slate-400 hover:text-white transition";
        }
    });
}

function generateRandomDeviceId() {
    const prefixes = ['laptop', 'phone', 'desktop', 'tablet', 'sensor'];
    const p = prefixes[Math.floor(Math.random() * prefixes.length)];
    const num = Math.floor(Math.random() * 900) + 100;
    const input = document.getElementById('actionDeviceId');
    if (input) input.value = `${p}-${num}`;
    updateInspector();
}

async function triggerDORA() {
    const did = document.getElementById('actionDeviceId')?.value?.trim() || 'device-01';
    const dclass = document.getElementById('actionDeviceClass')?.value || 'Employee';

    try {
        const res = await fetchApi('/dhcp/dora', 'POST', {
            device_id: did,
            device_class: dclass,
        });

        if (res.success) {
            showToast(`DHCPACK: ${did} allocated IP ${res.ip_address} for ${res.lease.duration_mins}m!`, 'success');
            
            // Advance auto-increment if user is not currently modifying input
            if (!isUserTyping()) {
                const match = did.match(/^(.*?)(\d+)$/);
                if (match) {
                    const nextNum = parseInt(match[2]) + 1;
                    const padded = String(nextNum).padStart(match[2].length, '0');
                    document.getElementById('actionDeviceId').value = `${match[1]}${padded}`;
                }
            }
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`DORA Failed: ${err.message}`, 'error');
        await syncDashboardState();
    }
}

async function triggerRenew() {
    const did = document.getElementById('actionDeviceId')?.value?.trim();
    if (!did) {
        showToast("Please specify a Device ID to renew.", 'warning');
        return;
    }
    try {
        const res = await fetchApi('/dhcp/renew', 'POST', { device_id: did });
        if (res.success) {
            showToast(`DHCPRENEW: Lease on ${res.ip_address} extended for ${res.renewed_lease.duration_mins}m!`, 'success');
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Renew Failed: ${err.message}`, 'error');
    }
}

async function triggerRelease() {
    const did = document.getElementById('actionDeviceId')?.value?.trim();
    if (!did) {
        showToast("Please specify a Device ID to release.", 'warning');
        return;
    }
    try {
        const res = await fetchApi('/dhcp/release', 'POST', { device_id: did });
        if (res.success) {
            showToast(`DHCPRELEASE: ${did} released ${res.released_ip} (Dwell: ${res.dwell_mins}m)`, 'info');
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Release Failed: ${err.message}`, 'error');
    }
}

async function quickReleaseDevice(deviceId) {
    try {
        const res = await fetchApi('/dhcp/release', 'POST', { device_id: deviceId });
        showToast(`Released ${res.released_ip} from ${deviceId}`, 'info');
        await syncDashboardState();
    } catch (err) {
        showToast(`Release failed: ${err.message}`, 'error');
    }
}

async function triggerSilentLeave() {
    const did = document.getElementById('actionDeviceId')?.value?.trim();
    if (!did) {
        showToast("Please specify a Device ID.", 'warning');
        return;
    }
    try {
        const res = await fetchApi('/dhcp/silent-leave', 'POST', { device_id: did });
        if (res.success) {
            showToast(`Silent Departure: ${did} disconnected. IP ${res.ip_address} remains held until t=${res.expiry_time}m.`, 'warning', 5000);
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Silent Leave Failed: ${err.message}`, 'error');
    }
}

async function triggerReserve() {
    const did = document.getElementById('reserveDeviceId')?.value?.trim();
    const ip = document.getElementById('reserveTargetIp')?.value?.trim();
    if (!did || !ip) {
        showToast("Both Device ID and Target IP are required for reservation.", 'warning');
        return;
    }
    try {
        const res = await fetchApi('/pool/reserve', 'POST', { device_id: did, ip_address: ip });
        showToast(`Static reservation: ${ip} bound to ${did}`, 'success');
        await syncDashboardState();
    } catch (err) {
        showToast(`Reservation failed: ${err.message}`, 'error');
    }
}

async function triggerQuarantine() {
    const ip = document.getElementById('quarantineTargetIp')?.value?.trim();
    const reason = document.getElementById('quarantineReason')?.value?.trim() || 'Simulated ARP Collision';
    if (!ip) {
        showToast("Please enter an IP address to quarantine.", 'warning');
        return;
    }
    try {
        const res = await fetchApi('/pool/quarantine', 'POST', { ip_address: ip, reason: reason });
        showToast(`IP ${ip} quarantined: ${reason}`, 'error', 5000);
        await syncDashboardState();
    } catch (err) {
        showToast(`Quarantine failed: ${err.message}`, 'error');
    }
}

async function triggerUnquarantine() {
    const ip = document.getElementById('quarantineTargetIp')?.value?.trim();
    if (!ip) {
        showToast("Please enter an IP to unquarantine.", 'warning');
        return;
    }
    await quickUnquarantine(ip);
}

async function quickUnquarantine(ip) {
    try {
        const res = await fetchApi('/pool/unquarantine', 'POST', { ip_address: ip });
        showToast(`IP ${ip} unquarantined and returned to usable pool.`, 'success');
        await syncDashboardState();
    } catch (err) {
        showToast(`Unquarantine failed: ${err.message}`, 'error');
    }
}

async function runScenario(scenarioName) {
    showToast(`Executing test scenario '${scenarioName}'...`, 'info', 2000);
    try {
        const res = await fetchApi('/scenarios/run', 'POST', { scenario_name: scenarioName });
        if (res.success) {
            showToast(`Scenario '${res.scenario_result.scenario}' completed successfully!`, 'success', 5000);
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Scenario error: ${err.message}`, 'error');
    }
}

// -----------------------------------------------------------------------------
// GLOBAL SIMULATION CONTROLS
// -----------------------------------------------------------------------------
async function advanceSimClock(mins) {
    try {
        const res = await fetchApi('/simulation/advance-time', 'POST', { minutes: mins });
        if (res.success) {
            const expCount = res.result.expired_leases_count;
            if (expCount > 0) {
                showToast(`Clock advanced +${mins}m (t=${res.result.current_sim_time}m). ${expCount} expired lease(s) reclaimed!`, 'warning');
            } else {
                showToast(`Clock advanced +${mins}m (t=${res.result.current_sim_time}m).`, 'info', 2000);
            }
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Advance failed: ${err.message}`, 'error');
    }
}

async function setSystemMode(mode) {
    try {
        const res = await fetchApi('/pool/configure', 'POST', { mode: mode });
        if (res.success) {
            showToast(`System engine switched to ${mode} mode.`, 'success');
        }
        await syncDashboardState();
    } catch (err) {
        showToast(`Failed to change mode: ${err.message}`, 'error');
    }
}

async function confirmResetSimulation() {
    if (confirm("Reset simulation state? All active leases, reservations, and history will be cleared.")) {
        try {
            await fetchApi('/simulation/reset', 'POST');
            showToast("Simulation environment reset to pristine default.", 'info');
            await syncDashboardState();
        } catch (err) {
            showToast(`Reset failed: ${err.message}`, 'error');
        }
    }
}

// -----------------------------------------------------------------------------
// COMPARATIVE BENCHMARK & CHART.JS INTEGRATION
// -----------------------------------------------------------------------------
async function runSideBySideEvaluation() {
    const btn = document.getElementById('btnRunBenchmark');
    btn.disabled = true;
    btn.innerHTML = `
        <svg class="animate-spin -ml-1 mr-2 h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
        </svg>
        <span>Running Evaluation...</span>
    `;

    try {
        const res = await fetchApi('/benchmark/compare', 'POST', { total_ips: 30, base_lease: 120.0 });
        if (res.success) {
            const report = res.benchmark_report;
            renderBenchmarkResults(report);
            showToast("Comparative Benchmark finished! Review the updated analytics below.", 'success');
        }
    } catch (err) {
        showToast(`Benchmark failed: ${err.message}`, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = `
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"></path></svg>
            <span>Run Side-by-Side Evaluation</span>
        `;
    }
}

function renderBenchmarkResults(report) {
    const fm = report.fixed_mode;
    const am = report.adaptive_mode;
    const comp = report.comparison;

    // Update Scorecards
    document.getElementById('scorecardDeniedAdaptive').innerText = am.denied_requests;
    document.getElementById('scorecardDeniedFixed').innerText = fm.denied_requests;
    document.getElementById('scorecardDeniedBadge').innerText = `-${comp.denied_requests_reduction_pct}% Pool Exhaustion Denials`;

    document.getElementById('scorecardReclaimedAdaptive').innerText = am.reclaimed_addresses;
    document.getElementById('scorecardReclaimedFixed').innerText = fm.reclaimed_addresses;
    document.getElementById('scorecardReclaimBadge').innerText = `+${comp.reclamation_advantage} fast address reclaims`;

    document.getElementById('scorecardSuccessAdaptive').innerText = am.successful_allocations;
    document.getElementById('scorecardSuccessFixed').innerText = fm.successful_allocations;
    document.getElementById('scorecardSuccessBadge').innerText = `+${comp.additional_successful_allocations} granted client sessions`;

    // Render Chart 1: Line Chart (Pool Utilization over time)
    const ctxLine = document.getElementById('utilizationTimeChart')?.getContext('2d');
    if (ctxLine) {
        if (state.charts.utilizationLine) state.charts.utilizationLine.destroy();

        const labels = report.time_series.map(s => `t=${s.sim_time}m`);
        const fixedUtil = report.time_series.map(s => s.fixed_utilization);
        const adaptiveUtil = report.time_series.map(s => s.adaptive_utilization);

        state.charts.utilizationLine = new Chart(ctxLine, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Fixed Lease Mode',
                        data: fixedUtil,
                        borderColor: '#F43F5E',
                        backgroundColor: 'rgba(244, 63, 94, 0.1)',
                        borderWidth: 2,
                        borderDash: [5, 5],
                        fill: false,
                        tension: 0.3,
                    },
                    {
                        label: 'Adaptive Lease Mode',
                        data: adaptiveUtil,
                        borderColor: '#3B82F6',
                        backgroundColor: 'rgba(59, 130, 246, 0.2)',
                        borderWidth: 2.5,
                        fill: true,
                        tension: 0.3,
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { labels: { color: '#94A3B8', font: { family: 'JetBrains Mono', size: 10 } } },
                    tooltip: { backgroundColor: '#0F172A', titleColor: '#F8FAFC', bodyColor: '#94A3B8' }
                },
                scales: {
                    x: { ticks: { color: '#64748B', font: { family: 'JetBrains Mono', size: 9 }, maxTicksLimit: 12 }, grid: { color: 'rgba(255, 255, 255, 0.04)' } },
                    y: { min: 0, max: 100, ticks: { color: '#64748B', font: { family: 'JetBrains Mono', size: 9 }, callback: v => v + '%' }, grid: { color: 'rgba(255, 255, 255, 0.05)' } }
                }
            }
        });
    }

    // Render Chart 2: Bar Chart (Protocol Overhead & Metrics)
    const ctxBar = document.getElementById('overheadBarChart')?.getContext('2d');
    if (ctxBar) {
        if (state.charts.overheadBar) state.charts.overheadBar.destroy();

        state.charts.overheadBar = new Chart(ctxBar, {
            type: 'bar',
            data: {
                labels: ['Allocations', 'Denied (Starvation)', 'Reclaims', 'Renewals'],
                datasets: [
                    {
                        label: 'Fixed Lease',
                        data: [fm.successful_allocations, fm.denied_requests, fm.reclaimed_addresses, fm.total_renewals],
                        backgroundColor: 'rgba(244, 63, 94, 0.65)',
                        borderColor: '#F43F5E',
                        borderWidth: 1,
                        borderRadius: 6,
                    },
                    {
                        label: 'Adaptive Mode',
                        data: [am.successful_allocations, am.denied_requests, am.reclaimed_addresses, am.total_renewals],
                        backgroundColor: 'rgba(59, 130, 246, 0.75)',
                        borderColor: '#3B82F6',
                        borderWidth: 1,
                        borderRadius: 6,
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: '#94A3B8', font: { family: 'JetBrains Mono', size: 10 } } }
                },
                scales: {
                    x: { ticks: { color: '#94A3B8', font: { family: 'Inter', size: 10 } }, grid: { display: false } },
                    y: { ticks: { color: '#64748B', font: { family: 'JetBrains Mono', size: 9 } }, grid: { color: 'rgba(255, 255, 255, 0.05)' } }
                }
            }
        });
    }
}

// -----------------------------------------------------------------------------
// INITIALIZATION
// -----------------------------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    // Initial sync
    syncDashboardState();

    // Start Safe Background Polling (every 3 seconds)
    state.pollingInterval = setInterval(() => {
        // Safe guardrail: Never interrupt active typing or form editing
        if (!isUserTyping()) {
            syncDashboardState();
        } else {
            // If typing, only perform lightweight silent background poll of status and grid
            fetchPoolStatus();
            fetchAddresses();
        }
    }, 3000);

    // Event listener on Class selector to re-calculate inspector math live
    const classSelect = document.getElementById('actionDeviceClass');
    if (classSelect) {
        classSelect.addEventListener('change', updateInspector);
    }
    const devIdInput = document.getElementById('actionDeviceId');
    if (devIdInput) {
        devIdInput.addEventListener('input', updateInspector);
    }
    const gridFilter = document.getElementById('ipGridFilterInput');
    if (gridFilter) {
        gridFilter.addEventListener('input', renderIpGrid);
    }
});
