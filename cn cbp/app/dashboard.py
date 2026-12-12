"""
Embedded interactive visual console for Adaptive IPAM & DHCP Simulation.
"""

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Adaptive IPAM & DHCP Pool Optimization</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #0B0F19;
            --bg-surface: #111827;
            --bg-card: rgba(17, 24, 39, 0.75);
            --border-color: rgba(255, 255, 255, 0.08);
            --border-glow: rgba(59, 130, 246, 0.3);
            --primary: #3B82F6;
            --primary-hover: #2563EB;
            --cyan: #06B6D4;
            --green: #10B981;
            --amber: #F59E0B;
            --rose: #F43F5E;
            --purple: #8B5CF6;
            --text-main: #F3F4F6;
            --text-muted: #9CA3AF;
            --text-faint: #6B7280;
            --radius-md: 10px;
            --radius-lg: 14px;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Outfit', sans-serif;
            background-color: var(--bg-base);
            color: var(--text-main);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            overflow-x: hidden;
            background-image: 
                radial-gradient(at 0% 0%, rgba(59, 130, 246, 0.08) 0px, transparent 50%),
                radial-gradient(at 100% 100%, rgba(139, 92, 246, 0.08) 0px, transparent 50%);
        }

        header {
            border-bottom: 1px solid var(--border-color);
            background: rgba(11, 15, 25, 0.85);
            backdrop-filter: blur(12px);
            position: sticky;
            top: 0;
            z-index: 50;
            padding: 0.85rem 1.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .brand-group {
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }

        .brand-badge {
            width: 36px;
            height: 36px;
            border-radius: 8px;
            background: linear-gradient(135deg, #3B82F6, #8B5CF6);
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 1.1rem;
            box-shadow: 0 0 15px rgba(59, 130, 246, 0.4);
        }

        .brand-title h1 {
            font-size: 1.15rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            background: linear-gradient(to right, #F3F4F6, #93C5FD);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .brand-title p {
            font-size: 0.72rem;
            color: var(--text-muted);
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .header-controls {
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }

        .sim-clock-card {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-md);
            padding: 0.35rem 0.85rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
        }

        .sim-clock-card .dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--green);
            box-shadow: 0 0 8px var(--green);
            animation: pulse 2s infinite;
        }

        @keyframes pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.4; transform: scale(0.9); }
        }

        button {
            font-family: 'Outfit', sans-serif;
            font-weight: 500;
            border: none;
            cursor: pointer;
            transition: all 0.2s ease;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 0.4rem;
        }

        .btn-primary {
            background: var(--primary);
            color: white;
            padding: 0.45rem 0.95rem;
            border-radius: 8px;
            font-size: 0.85rem;
        }
        .btn-primary:hover {
            background: var(--primary-hover);
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
        }

        .btn-secondary {
            background: rgba(255, 255, 255, 0.06);
            color: var(--text-main);
            border: 1px solid var(--border-color);
            padding: 0.45rem 0.85rem;
            border-radius: 8px;
            font-size: 0.85rem;
        }
        .btn-secondary:hover {
            background: rgba(255, 255, 255, 0.1);
        }

        .btn-danger {
            background: rgba(244, 63, 94, 0.15);
            color: var(--rose);
            border: 1px solid rgba(244, 63, 94, 0.3);
            padding: 0.45rem 0.85rem;
            border-radius: 8px;
            font-size: 0.85rem;
        }
        .btn-danger:hover {
            background: rgba(244, 63, 94, 0.25);
        }

        main {
            padding: 1.25rem;
            display: grid;
            grid-template-columns: 320px 1fr 340px;
            gap: 1.25rem;
            flex: 1;
        }

        @media (max-width: 1200px) {
            main {
                grid-template-columns: 1fr;
            }
        }

        .panel {
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-lg);
            backdrop-filter: blur(16px);
            display: flex;
            flex-direction: column;
            overflow: hidden;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
        }

        .panel-header {
            padding: 0.85rem 1.15rem;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .panel-header h2 {
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--text-main);
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }

        .panel-body {
            padding: 1.15rem;
            display: flex;
            flex-direction: column;
            gap: 1rem;
            overflow-y: auto;
        }

        .metric-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 0.65rem;
        }

        .metric-card {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-md);
            padding: 0.75rem;
            display: flex;
            flex-direction: column;
            gap: 0.2rem;
        }

        .metric-title {
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--text-muted);
        }

        .metric-value {
            font-size: 1.25rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
            color: #fff;
        }

        .progress-bar-container {
            width: 100%;
            height: 8px;
            background: rgba(255, 255, 255, 0.06);
            border-radius: 999px;
            overflow: hidden;
            margin-top: 0.25rem;
        }

        .progress-bar {
            height: 100%;
            border-radius: 999px;
            transition: width 0.4s ease, background-color 0.4s ease;
        }

        .form-group {
            display: flex;
            flex-direction: column;
            gap: 0.35rem;
        }

        .form-group label {
            font-size: 0.75rem;
            font-weight: 500;
            color: var(--text-muted);
        }

        input, select {
            font-family: 'Outfit', sans-serif;
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid var(--border-color);
            color: var(--text-main);
            padding: 0.45rem 0.65rem;
            border-radius: 6px;
            font-size: 0.85rem;
            outline: none;
            transition: border-color 0.2s;
        }
        input:focus, select:focus {
            border-color: var(--primary);
        }

        /* IP Matrix Grid */
        .ip-matrix {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(105px, 1fr));
            gap: 0.5rem;
            max-height: 380px;
            overflow-y: auto;
            padding-right: 0.25rem;
        }

        .ip-card {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 0.45rem 0.55rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            display: flex;
            flex-direction: column;
            gap: 0.25rem;
            transition: all 0.2s;
            cursor: pointer;
        }

        .ip-card:hover {
            transform: translateY(-2px);
            border-color: rgba(255, 255, 255, 0.2);
        }

        .ip-card.status-free {
            border-left: 3px solid var(--green);
        }
        .ip-card.status-leased {
            border-left: 3px solid var(--cyan);
            background: rgba(6, 182, 212, 0.05);
        }
        .ip-card.status-reserved {
            border-left: 3px solid var(--purple);
            background: rgba(139, 92, 246, 0.05);
        }
        .ip-card.status-quarantined {
            border-left: 3px solid var(--rose);
            background: rgba(244, 63, 94, 0.08);
        }

        .badge {
            display: inline-block;
            font-size: 0.65rem;
            padding: 0.15rem 0.4rem;
            border-radius: 4px;
            font-weight: 600;
            width: fit-content;
        }
        .badge-free { background: rgba(16, 185, 129, 0.15); color: var(--green); }
        .badge-leased { background: rgba(6, 182, 212, 0.15); color: var(--cyan); }
        .badge-reserved { background: rgba(139, 92, 246, 0.15); color: var(--purple); }
        .badge-quarantined { background: rgba(244, 63, 94, 0.15); color: var(--rose); }

        /* Scenario Buttons */
        .scenario-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 0.5rem;
        }

        .scenario-btn {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 0.65rem 0.75rem;
            display: flex;
            flex-direction: column;
            align-items: flex-start;
            gap: 0.2rem;
            text-align: left;
            transition: all 0.2s;
        }
        .scenario-btn:hover {
            border-color: var(--primary);
            background: rgba(59, 130, 246, 0.08);
            transform: translateY(-2px);
        }
        .scenario-btn strong {
            font-size: 0.8rem;
            color: var(--text-main);
        }
        .scenario-btn span {
            font-size: 0.68rem;
            color: var(--text-faint);
        }

        /* Benchmark & Event stream */
        .event-stream {
            display: flex;
            flex-direction: column;
            gap: 0.4rem;
            max-height: 480px;
            overflow-y: auto;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
        }

        .event-item {
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 6px;
            padding: 0.4rem 0.6rem;
            display: flex;
            flex-direction: column;
            gap: 0.2rem;
        }
        .event-item:hover {
            background: rgba(255, 255, 255, 0.04);
        }
        .event-meta {
            display: flex;
            justify-content: space-between;
            color: var(--text-faint);
        }

        .benchmark-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.78rem;
        }
        .benchmark-table th, .benchmark-table td {
            padding: 0.45rem 0.55rem;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }
        .benchmark-table th {
            color: var(--text-muted);
            font-weight: 600;
        }

        /* Tabs */
        .tabs {
            display: flex;
            gap: 0.4rem;
            border-bottom: 1px solid var(--border-color);
            padding: 0 1.15rem;
        }
        .tab-btn {
            background: transparent;
            color: var(--text-muted);
            padding: 0.65rem 0.85rem;
            font-size: 0.82rem;
            border-bottom: 2px solid transparent;
        }
        .tab-btn.active {
            color: var(--primary);
            border-bottom-color: var(--primary);
            font-weight: 600;
        }

        .tab-content {
            display: none;
            padding: 1.15rem;
            flex-direction: column;
            gap: 1rem;
            overflow-y: auto;
        }
        .tab-content.active {
            display: flex;
        }
    </style>
</head>
<body>

    <header>
        <div class="brand-group">
            <div class="brand-badge">IP</div>
            <div class="brand-title">
                <h1>Adaptive IPAM & DHCP Optimizer</h1>
                <p>Enterprise Production Simulation Engine</p>
            </div>
        </div>

        <div class="header-controls">
            <div class="sim-clock-card">
                <span class="dot"></span>
                <span>SIM CLOCK: <strong id="simClockDisplay">t=0.0m</strong></span>
            </div>
            <button class="btn-secondary" onclick="advanceSimClock(15)" title="Step forward 15 simulation minutes">+15m</button>
            <button class="btn-secondary" onclick="advanceSimClock(60)" title="Step forward 60 simulation minutes">+60m</button>
            <button class="btn-danger" onclick="resetSimulation()" title="Reset whole environment">Reset</button>
        </div>
    </header>

    <main>
        <!-- LEFT COLUMN: CONTROLS & DORA DISPATCHER -->
        <section class="panel">
            <div class="panel-header">
                <h2>⚡ DORA Handshake Dispatcher</h2>
            </div>
            <div class="panel-body">
                <div class="form-group">
                    <label for="deviceIdInput">Device Identifier</label>
                    <input type="text" id="deviceIdInput" placeholder="e.g. mac-a1-b2-c3" value="device-01">
                </div>
                <div class="form-group">
                    <label for="deviceClassSelect">Device Class</label>
                    <select id="deviceClassSelect">
                        <option value="Guest">Guest (Factor: 0.5)</option>
                        <option value="Employee" selected>Employee (Factor: 1.0)</option>
                        <option value="Server">Server (Factor: 2.0)</option>
                        <option value="Printer/IoT">Printer/IoT (Factor: 2.0)</option>
                    </select>
                </div>
                <button class="btn-primary" onclick="triggerDORA()" style="width: 100%;">
                    Execute Full DORA Flow
                </button>

                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.4rem;">
                    <button class="btn-secondary" onclick="triggerRenew()" style="font-size: 0.75rem;">Renew T1</button>
                    <button class="btn-secondary" onclick="triggerRelease()" style="font-size: 0.75rem;">Release</button>
                    <button class="btn-secondary" onclick="triggerSilentLeave()" style="font-size: 0.75rem;">Silent Leave</button>
                </div>

                <hr style="border: none; border-top: 1px solid var(--border-color); margin: 0.3rem 0;">

                <div class="panel-header" style="padding: 0; border: none;">
                    <h2>🧪 Automated Scenarios</h2>
                </div>
                <div class="scenario-grid">
                    <button class="scenario-btn" onclick="runScenario('guest_burst')">
                        <strong>Guest Burst</strong>
                        <span>25 guests on 20 IP pool</span>
                    </button>
                    <button class="scenario-btn" onclick="runScenario('silent_departures')">
                        <strong>Silent Depart</strong>
                        <span>Disconnections without release</span>
                    </button>
                    <button class="scenario-btn" onclick="runScenario('pool_exhaustion')">
                        <strong>Pool Exhaustion</strong>
                        <span>Cap overflow & rejection</span>
                    </button>
                    <button class="scenario-btn" onclick="runScenario('conflict_quarantine')">
                        <strong>ARP Collision</strong>
                        <span>Isolate rogue address</span>
                    </button>
                </div>

                <button class="btn-primary" onclick="runBenchmark()" style="background: linear-gradient(135deg, #3B82F6, #8B5CF6);">
                    📊 Run Comparative Benchmark
                </button>
            </div>
        </section>

        <!-- CENTER COLUMN: POOL STATUS & IP MATRIX -->
        <section class="panel">
            <div class="panel-header">
                <h2>🌐 IP Pool Utilization & Matrix</h2>
                <div style="display: flex; gap: 0.4rem;" id="modeSelectorBadge">
                    <span class="badge" id="poolModeBadge" style="background: rgba(59, 130, 246, 0.2); color: #93C5FD;">MODE: ADAPTIVE</span>
                </div>
            </div>

            <div class="tabs">
                <button class="tab-btn active" onclick="switchCenterTab('matrixTab', this)">IP Address Matrix</button>
                <button class="tab-btn" onclick="switchCenterTab('benchmarkTab', this)">Benchmark Analysis</button>
                <button class="tab-btn" onclick="switchCenterTab('devicesTab', this)">Device Profiles</button>
                <button class="tab-btn" onclick="switchCenterTab('configTab', this)">Config</button>
            </div>

            <!-- Tab 1: Matrix & Pool Status -->
            <div id="matrixTab" class="tab-content active">
                <div class="metric-grid">
                    <div class="metric-card">
                        <span class="metric-title">Utilization</span>
                        <div class="metric-value" id="utilizationVal">0.0%</div>
                        <div class="progress-bar-container">
                            <div class="progress-bar" id="utilizationBar" style="width: 0%; background: var(--green);"></div>
                        </div>
                    </div>
                    <div class="metric-card">
                        <span class="metric-title">Active Leases</span>
                        <div class="metric-value" id="activeLeasesVal">0</div>
                    </div>
                    <div class="metric-card">
                        <span class="metric-title">Free Addresses</span>
                        <div class="metric-value" id="freeIpsVal">0</div>
                    </div>
                    <div class="metric-card">
                        <span class="metric-title">Quarantined</span>
                        <div class="metric-value" id="quarantinedVal" style="color: var(--rose);">0</div>
                    </div>
                </div>

                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.78rem;">
                    <span style="color: var(--text-muted);">Allocated Pool Grid (<span id="totalIpsVal">0</span> IPs)</span>
                    <div style="display: flex; gap: 0.5rem;">
                        <span style="display: flex; align-items: center; gap: 0.2rem;"><span style="width:8px;height:8px;border-radius:2px;background:var(--green)"></span> Free</span>
                        <span style="display: flex; align-items: center; gap: 0.2rem;"><span style="width:8px;height:8px;border-radius:2px;background:var(--cyan)"></span> Leased</span>
                        <span style="display: flex; align-items: center; gap: 0.2rem;"><span style="width:8px;height:8px;border-radius:2px;background:var(--purple)"></span> Reserved</span>
                        <span style="display: flex; align-items: center; gap: 0.2rem;"><span style="width:8px;height:8px;border-radius:2px;background:var(--rose)"></span> Quarantined</span>
                    </div>
                </div>

                <div class="ip-matrix" id="ipMatrixContainer">
                    <!-- Dynamic IP tiles injected here -->
                </div>
            </div>

            <!-- Tab 2: Benchmark Tab -->
            <div id="benchmarkTab" class="tab-content">
                <div id="benchmarkSummaryArea" style="font-size: 0.85rem; line-height: 1.5;">
                    <p style="color: var(--text-muted);">Click "Run Comparative Benchmark" to execute the identical synthetic enterprise workload under Fixed vs Adaptive lease engines.</p>
                </div>
                <div id="benchmarkResultsArea"></div>
            </div>

            <!-- Tab 3: Device Registry Tab -->
            <div id="devicesTab" class="tab-content">
                <table class="benchmark-table">
                    <thead>
                        <tr>
                            <th>Device ID</th>
                            <th>Class</th>
                            <th>Sessions</th>
                            <th>Avg Dwell</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody id="devicesTableBody">
                        <!-- Populated by JS -->
                    </tbody>
                </table>
            </div>

            <!-- Tab 4: Config Tab -->
            <div id="configTab" class="tab-content">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                    <div class="form-group">
                        <label>Subnet</label>
                        <input type="text" id="cfgSubnet" value="192.168.1.0/24">
                    </div>
                    <div class="form-group">
                        <label>Engine Mode</label>
                        <select id="cfgMode">
                            <option value="ADAPTIVE" selected>ADAPTIVE</option>
                            <option value="FIXED">FIXED</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Start IP</label>
                        <input type="text" id="cfgStartIp" value="192.168.1.10">
                    </div>
                    <div class="form-group">
                        <label>End IP</label>
                        <input type="text" id="cfgEndIp" value="192.168.1.50">
                    </div>
                    <div class="form-group">
                        <label>Base Lease (mins)</label>
                        <input type="number" id="cfgBaseLease" value="120">
                    </div>
                    <div class="form-group">
                        <label>Min Lease (mins)</label>
                        <input type="number" id="cfgMinLease" value="15">
                    </div>
                    <div class="form-group">
                        <label>Max Lease (mins)</label>
                        <input type="number" id="cfgMaxLease" value="480">
                    </div>
                </div>
                <button class="btn-primary" onclick="updateConfig()" style="align-self: flex-start;">Apply Configuration</button>
            </div>
        </section>

        <!-- RIGHT COLUMN: CHRONOLOGICAL EVENT STREAM & AUDIT -->
        <section class="panel">
            <div class="panel-header">
                <h2>📜 Event & Audit Stream</h2>
                <button class="btn-secondary" onclick="fetchEvents()" style="padding: 0.2rem 0.5rem; font-size: 0.7rem;">Refresh</button>
            </div>
            <div class="panel-body">
                <div class="event-stream" id="eventStreamContainer">
                    <!-- Events stream here -->
                </div>
            </div>
        </section>
    </main>

    <script>
        // API helpers
        async function api(path, method = 'GET', body = null) {
            const opts = { method, headers: { 'Content-Type': 'application/json' } };
            if (body) opts.body = JSON.stringify(body);
            const res = await fetch('/api' + path, opts);
            return await res.json();
        }

        async function refreshAll() {
            await Promise.all([fetchPoolStatus(), fetchAddresses(), fetchEvents(), fetchDevices()]);
        }

        async function fetchPoolStatus() {
            const data = await api('/pool/status');
            if (!data.success) return;
            const s = data.status;
            document.getElementById('simClockDisplay').innerText = `t=${s.sim_time}m`;
            document.getElementById('utilizationVal').innerText = `${s.utilization_pct}%`;
            document.getElementById('activeLeasesVal').innerText = s.active_leases_count;
            document.getElementById('freeIpsVal').innerText = s.free_ips;
            document.getElementById('quarantinedVal').innerText = s.quarantined_ips;
            document.getElementById('totalIpsVal').innerText = s.total_ips;

            const bar = document.getElementById('utilizationBar');
            bar.style.width = `${Math.min(100, s.utilization_pct)}%`;
            if (s.utilization_pct > 80) bar.style.backgroundColor = 'var(--rose)';
            else if (s.utilization_pct >= 50) bar.style.backgroundColor = 'var(--amber)';
            else bar.style.backgroundColor = 'var(--green)';

            document.getElementById('poolModeBadge').innerText = `MODE: ${s.config.mode}`;
        }

        async function fetchAddresses() {
            const data = await api('/pool/addresses');
            if (!data.success) return;
            const container = document.getElementById('ipMatrixContainer');
            container.innerHTML = '';

            data.addresses.forEach(item => {
                const card = document.createElement('div');
                card.className = `ip-card status-${item.status.toLowerCase()}`;
                card.onclick = () => showAddressModal(item);

                const statusBadge = `<span class="badge badge-${item.status.toLowerCase()}">${item.status}</span>`;
                const devLabel = item.device_id ? `<div style="color:var(--text-faint);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${item.device_id}</div>` : '';
                
                card.innerHTML = `
                    <div style="font-weight:600;color:var(--text-main);">${item.ip.split('.').slice(-2).join('.')}</div>
                    ${statusBadge}
                    ${devLabel}
                `;
                container.appendChild(card);
            });
        }

        async function fetchDevices() {
            const data = await api('/devices');
            if (!data.success) return;
            const tbody = document.getElementById('devicesTableBody');
            tbody.innerHTML = '';
            data.devices.forEach(d => {
                const tr = document.createElement('tr');
                const stableBadge = d.is_stable 
                    ? '<span class="badge badge-free">STABLE</span>' 
                    : '<span class="badge" style="background:rgba(255,255,255,0.08);color:var(--text-muted)">NEW/UNSTABLE</span>';
                tr.innerHTML = `
                    <td style="font-family:'JetBrains Mono';">${d.device_id}</td>
                    <td>${d.device_class}</td>
                    <td>${d.completed_sessions}</td>
                    <td>${d.avg_dwell_mins}m</td>
                    <td>${stableBadge}</td>
                `;
                tbody.appendChild(tr);
            });
        }

        async function fetchEvents() {
            const data = await api('/events?limit=30');
            if (!data.success) return;
            const stream = document.getElementById('eventStreamContainer');
            stream.innerHTML = '';

            data.events.forEach(evt => {
                const el = document.createElement('div');
                el.className = 'event-item';
                el.innerHTML = `
                    <div class="event-meta">
                        <span style="color:var(--cyan);font-weight:600;">${evt.event_type}</span>
                        <span>t=${evt.sim_time}m</span>
                    </div>
                    <div style="color:var(--text-main);">${evt.message}</div>
                `;
                stream.appendChild(el);
            });
        }

        async function triggerDORA() {
            const did = document.getElementById('deviceIdInput').value || 'device-test';
            const dcls = document.getElementById('deviceClassSelect').value;
            const res = await api('/dhcp/dora', 'POST', { device_id: did, device_class: dcls });
            await refreshAll();
            // Automatically bump device id counter for rapid interactive testing
            const match = did.match(/^(.*?)(\d+)$/);
            if (match) {
                const nextNum = parseInt(match[2]) + 1;
                document.getElementById('deviceIdInput').value = `${match[1]}${String(nextNum).padStart(match[2].length, '0')}`;
            }
        }

        async function triggerRenew() {
            const did = document.getElementById('deviceIdInput').value;
            await api('/dhcp/renew', 'POST', { device_id: did });
            await refreshAll();
        }

        async function triggerRelease() {
            const did = document.getElementById('deviceIdInput').value;
            await api('/dhcp/release', 'POST', { device_id: did });
            await refreshAll();
        }

        async function triggerSilentLeave() {
            const did = document.getElementById('deviceIdInput').value;
            await api('/dhcp/silent-leave', 'POST', { device_id: did });
            await refreshAll();
        }

        async function advanceSimClock(mins) {
            await api('/simulation/advance-time', 'POST', { minutes: mins });
            await refreshAll();
        }

        async function resetSimulation() {
            if (confirm("Reset simulation state back to default?")) {
                await api('/simulation/reset', 'POST');
                await refreshAll();
            }
        }

        async function runScenario(name) {
            const res = await api('/scenarios/run', 'POST', { scenario_name: name });
            await refreshAll();
            alert(`Scenario '${name}' completed successfully! Check the event stream and IP matrix.`);
        }

        async function runBenchmark() {
            switchCenterTab('benchmarkTab', document.querySelectorAll('.tabs .tab-btn')[1]);
            document.getElementById('benchmarkSummaryArea').innerHTML = '<p style="color:var(--cyan);">Running comparative benchmark under Fixed vs Adaptive engines... please wait.</p>';
            
            const res = await api('/benchmark/compare', 'POST', { total_ips: 30, base_lease: 120.0 });
            if (!res.success) {
                alert("Benchmark failed: " + res.message);
                return;
            }

            const rep = res.benchmark_report;
            const comp = rep.comparison;
            const fm = rep.fixed_mode;
            const am = rep.adaptive_mode;

            document.getElementById('benchmarkSummaryArea').innerHTML = `
                <div style="background:rgba(59,130,246,0.1);border:1px solid rgba(59,130,246,0.3);padding:0.85rem;border-radius:8px;margin-bottom:0.75rem;">
                    <strong style="color:#93C5FD;font-size:0.95rem;">🏆 Comparative Benchmark Results</strong>
                    <ul style="margin-top:0.4rem;padding-left:1.2rem;color:var(--text-main);font-size:0.8rem;">
                        ${rep.executive_insights.map(i => `<li>${i}</li>`).join('')}
                    </ul>
                </div>
            `;

            document.getElementById('benchmarkResultsArea').innerHTML = `
                <table class="benchmark-table">
                    <thead>
                        <tr>
                            <th>Metric</th>
                            <th style="color:#9CA3AF;">Fixed Lease Mode</th>
                            <th style="color:#3B82F6;">Adaptive Lease Mode</th>
                            <th style="color:#10B981;">Improvement</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td>Successful Allocations</td>
                            <td>${fm.successful_allocations}</td>
                            <td style="font-weight:700;color:#3B82F6;">${am.successful_allocations}</td>
                            <td style="color:#10B981;">+${comp.additional_successful_allocations} allocations</td>
                        </tr>
                        <tr>
                            <td>Denied Requests (Exhaustion)</td>
                            <td style="color:var(--rose);">${fm.denied_requests}</td>
                            <td style="font-weight:700;color:#10B981;">${am.denied_requests}</td>
                            <td style="color:#10B981;">-${comp.denied_requests_reduction_pct}% denials</td>
                        </tr>
                        <tr>
                            <td>Reclaimed Addresses</td>
                            <td>${fm.reclaimed_addresses}</td>
                            <td style="font-weight:700;color:#3B82F6;">${am.reclaimed_addresses}</td>
                            <td style="color:#10B981;">+${comp.reclamation_advantage} fast reclaims</td>
                        </tr>
                        <tr>
                            <td>Total Renewals</td>
                            <td>${fm.total_renewals}</td>
                            <td>${am.total_renewals}</td>
                            <td>Parity</td>
                        </tr>
                    </tbody>
                </table>
            `;
            await refreshAll();
        }

        async function updateConfig() {
            const body = {
                subnet: document.getElementById('cfgSubnet').value,
                mode: document.getElementById('cfgMode').value,
                start_ip: document.getElementById('cfgStartIp').value,
                end_ip: document.getElementById('cfgEndIp').value,
                base_lease: parseFloat(document.getElementById('cfgBaseLease').value),
                min_lease: parseFloat(document.getElementById('cfgMinLease').value),
                max_lease: parseFloat(document.getElementById('cfgMaxLease').value),
            };
            const res = await api('/pool/configure', 'POST', body);
            if (res.success) {
                alert("Configuration applied!");
                await refreshAll();
            } else {
                alert("Error: " + res.message);
            }
        }

        function showAddressModal(item) {
            const action = prompt(`IP: ${item.ip}\\nStatus: ${item.status}\\nDevice: ${item.device_id || 'None'}\\n\\nType 'reserve' to reserve for a device, 'quarantine' to quarantine, or 'unquarantine' to clear:`);
            if (!action) return;
            const act = action.trim().toLowerCase();
            if (act === 'reserve') {
                const dev = prompt("Enter device_id to reserve for:", "device-reserved");
                if (dev) api('/pool/reserve', 'POST', { ip_address: item.ip, device_id: dev }).then(refreshAll);
            } else if (act === 'quarantine') {
                const reason = prompt("Reason for quarantine:", "Simulated ARP collision / IP conflict");
                if (reason) api('/pool/quarantine', 'POST', { ip_address: item.ip, reason }).then(refreshAll);
            } else if (act === 'unquarantine') {
                api('/pool/unquarantine', 'POST', { ip_address: item.ip }).then(refreshAll);
            }
        }

        function switchCenterTab(tabId, btn) {
            document.querySelectorAll('.tabs .tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(tabId).classList.add('active');
        }

        // Initialize on load
        window.onload = refreshAll;
    </script>
</body>
</html>
"""
