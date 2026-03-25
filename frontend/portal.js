/**
 * Portal.js - Unified State Management
 * v3 - Force Reloaded
 */
console.log("Portal.js v3 Loaded...");

// AI Whisperer Logic
function showWhisper(message, type = 'info') {
    let whisperBox = document.getElementById('ai-whisper-container');
    if (!whisperBox) {
        whisperBox = document.createElement('div');
        whisperBox.id = 'ai-whisper-container';
        whisperBox.className = 'whisper-container';
        document.body.appendChild(whisperBox);
    }

    const toast = document.createElement('div');
    toast.className = `whisper-card ${type}`;
    toast.innerHTML = `
        <div class="whisper-header">
            <span class="whisper-icon">✨</span>
            <span class="whisper-title">AI Whisperer</span>
            <button class="whisper-close" onclick="this.parentElement.parentElement.remove()">✕</button>
        </div>
        <div class="whisper-body">${message}</div>
        <div class="whisper-action">
            <button class="btn btn-sm btn-primary" onclick="copyToChat('${message.replace(/'/g, "\\'")}'); this.parentElement.parentElement.remove()">Apply Suggestion</button>
        </div>
    `;
    whisperBox.appendChild(toast);
    
    // Auto-remove after 10s
    setTimeout(() => { if(toast.parentElement) toast.remove(); }, 10000);
}

function copyToChat(text) {
    const input = document.getElementById('chat-input');
    if (input) {
        input.value = text;
        input.focus();
    }
}

const currentUser = getUser();
requireAuth();

document.addEventListener('DOMContentLoaded', () => {
    if (!currentUser) return;
    
    initTheme();
    initUI();
    setupNavigation();
    loadDashboardForRole();
});

function initUI() {
    document.getElementById('user-display-name').textContent = currentUser.name;
    document.getElementById('user-display-email').textContent = currentUser.email;

    const roleBadge = document.getElementById('user-role-badge');
    roleBadge.textContent = currentUser.role.toUpperCase();
    roleBadge.className = `role-badge role-${currentUser.role}`;

    // Show/Hide Role Sections in Sidebar
    document.querySelectorAll('.role-section').forEach(section => {
        if (section.dataset.role === currentUser.role || (currentUser.role === 'admin' && section.dataset.role === 'agent')) {
            section.classList.remove('hidden');
        } else {
            section.classList.add('hidden');
        }
    });

    // Handle Admin seeing Agent tabs too (Admins often want to see the queue)
}

function setupNavigation() {
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const tabId = item.dataset.tab;
            
            // Update Active Link
            navItems.forEach(i => i.classList.remove('active'));
            item.classList.add('active');

            // Show Page
            document.querySelectorAll('.tab-page').forEach(page => {
                page.classList.add('hidden');
                if (page.id === `tab-${tabId}`) {
                    page.classList.remove('hidden');
                }
            });

            // Specific Tab Loading Logic
            handleTabLoad(tabId);
        });
    });
}

// Global WebSocket for portal
let currentWs = null;

async function handleTabLoad(tabId) {
    console.log(`Loading tab: ${tabId}`);
    if (tabId === 'admin-analytics') {
        loadAnalytics();
    } else if (tabId === 'agent-queue') {
        loadAgentQueue();
    } else if (tabId === 'agent-chat') {
        loadActiveChats();
    } else if (tabId === 'user-history') {
        loadUserHistory();
    } else if (tabId === 'admin-tickets') {
        loadGlobalTickets();
    } else if (tabId === 'admin-team') {
        loadTeam();
    }
}

async function loadDashboardForRole() {
    // Initial load based on role
    if (currentUser.role === 'admin') {
        // Trigger analytics click programmatically
        document.querySelector('[data-tab="admin-analytics"]').click();
    } else if (currentUser.role === 'agent') {
        document.querySelector('[data-tab="agent-queue"]').click();
    }
}

// Track chart instances for cleanup
let chartInstances = {};

function destroyChart(key) {
    if (chartInstances[key]) {
        chartInstances[key].destroy();
        delete chartInstances[key];
    }
}

async function loadAnalytics() {
    try {
        // 1. Stats Cards (animated counters)
        const stats = await fetchJson('/api/analytics/overview');
        const container = document.getElementById('analytics-stats');
        const rate = stats.total > 0 ? Math.round((stats.resolved / stats.total) * 100) : 0;
        container.innerHTML = `
            <div class="glass-card stat-card">
                <div><span class="stat-title">Total Tickets</span>
                <span class="stat-value" style="color: var(--accent-primary)">${stats.total}</span></div>
            </div>
            <div class="glass-card stat-card">
                <div><span class="stat-title">Resolved</span>
                <span class="stat-value" style="color: var(--color-success)">${stats.resolved}</span></div>
            </div>
            <div class="glass-card stat-card">
                <div><span class="stat-title">Pending</span>
                <span class="stat-value" style="color: #00d4ff">${stats.pending}</span></div>
            </div>
            <div class="glass-card stat-card">
                <div><span class="stat-title">Escalated</span>
                <span class="stat-value" style="color: var(--color-warning)">${stats.escalated}</span></div>
            </div>
            <div class="glass-card stat-card">
                <div><span class="stat-title">Resolution Rate</span>
                <span class="stat-value" style="color: var(--accent-secondary)">${rate}%</span></div>
            </div>
        `;

        // 2. Status Donut Chart
        destroyChart('statusDonut');
        const donutCtx = document.getElementById('statusDonutChart');
        if (donutCtx) {
            chartInstances['statusDonut'] = new Chart(donutCtx, {
                type: 'doughnut',
                data: {
                    labels: ['Resolved', 'Pending', 'Escalated'],
                    datasets: [{
                        data: [stats.resolved, stats.pending, stats.escalated],
                        backgroundColor: ['#00e676', '#00d4ff', '#ffab40'],
                        borderColor: 'rgba(0,0,0,0.3)',
                        borderWidth: 2,
                        hoverOffset: 8
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '65%',
                    plugins: {
                        legend: { position: 'bottom', labels: { color: '#a1a1aa', padding: 16, font: { size: 13 } } }
                    },
                    animation: { animateRotate: true, duration: 1200 }
                }
            });
        }

        // 3. Volume Line Chart
        const volumeData = await fetchJson('/api/analytics/volume');
        destroyChart('volumeLine');
        const lineCtx = document.getElementById('volumeLineChart');
        if (lineCtx) {
            const gradient = lineCtx.getContext('2d').createLinearGradient(0, 0, 0, 280);
            gradient.addColorStop(0, 'rgba(108, 99, 255, 0.4)');
            gradient.addColorStop(1, 'rgba(108, 99, 255, 0.02)');
            chartInstances['volumeLine'] = new Chart(lineCtx, {
                type: 'line',
                data: {
                    labels: volumeData.map(d => d.date),
                    datasets: [{
                        label: 'Tickets',
                        data: volumeData.map(d => d.count),
                        borderColor: '#6c63ff',
                        backgroundColor: gradient,
                        fill: true,
                        tension: 0.4,
                        pointBackgroundColor: '#6c63ff',
                        pointRadius: 4,
                        pointHoverRadius: 7
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: { ticks: { color: '#71717a', maxRotation: 45 }, grid: { color: 'rgba(255,255,255,0.05)' } },
                        y: { beginAtZero: true, ticks: { color: '#71717a', stepSize: 1 }, grid: { color: 'rgba(255,255,255,0.05)' } }
                    },
                    plugins: { legend: { display: false } },
                    animation: { duration: 1500 }
                }
            });
        }

        // 4. Agent Performance Bar Chart
        const agentData = await fetchJson('/api/analytics/agent-performance');
        destroyChart('agentBar');
        const barCtx = document.getElementById('agentBarChart');
        if (barCtx && agentData.length > 0) {
            chartInstances['agentBar'] = new Chart(barCtx, {
                type: 'bar',
                data: {
                    labels: agentData.map(a => a.name),
                    datasets: [
                        {
                            label: 'Resolved',
                            data: agentData.map(a => a.resolved_count),
                            backgroundColor: 'rgba(0, 230, 118, 0.7)',
                            borderRadius: 6
                        },
                        {
                            label: 'Open',
                            data: agentData.map(a => a.open_count),
                            backgroundColor: 'rgba(255, 171, 64, 0.7)',
                            borderRadius: 6
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: { ticks: { color: '#71717a' }, grid: { display: false } },
                        y: { beginAtZero: true, ticks: { color: '#71717a', stepSize: 1 }, grid: { color: 'rgba(255,255,255,0.05)' } }
                    },
                    plugins: { legend: { labels: { color: '#a1a1aa' } } },
                    animation: { duration: 1200 }
                }
            });
        }

        // 5. Resolution Time Chart
        const resData = await fetchJson('/api/analytics/resolution-time');
        destroyChart('resolutionBar');
        const resCtx = document.getElementById('resolutionBarChart');
        if (resCtx && resData.length > 0) {
            chartInstances['resolutionBar'] = new Chart(resCtx, {
                type: 'bar',
                data: {
                    labels: resData.map(r => r.category),
                    datasets: [{
                        label: 'Avg Hours',
                        data: resData.map(r => r.avg_hours),
                        backgroundColor: ['rgba(108,99,255,0.7)', 'rgba(0,212,255,0.7)', 'rgba(0,230,118,0.7)', 'rgba(255,171,64,0.7)', 'rgba(255,82,82,0.7)'],
                        borderRadius: 6
                    }]
                },
                options: {
                    indexAxis: 'y',
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: { beginAtZero: true, ticks: { color: '#71717a' }, grid: { color: 'rgba(255,255,255,0.05)' } },
                        y: { ticks: { color: '#a1a1aa' }, grid: { display: false } }
                    },
                    plugins: { legend: { display: false } },
                    animation: { duration: 1200 }
                }
            });
        }

        // 6. Sentiment Line Chart
        const sentimentData = await fetchJson('/api/analytics/sentiment');
        destroyChart('sentimentLine');
        const sentCtx = document.getElementById('sentimentLineChart');
        if (sentCtx) {
            const sentGradient = sentCtx.getContext('2d').createLinearGradient(0, 0, 0, 280);
            sentGradient.addColorStop(0, 'rgba(255, 82, 82, 0.35)');
            sentGradient.addColorStop(1, 'rgba(255, 82, 82, 0.02)');
            chartInstances['sentimentLine'] = new Chart(sentCtx, {
                type: 'line',
                data: {
                    labels: sentimentData.map(d => d.date),
                    datasets: [{
                        label: 'Frustrated %',
                        data: sentimentData.map(d => d.frustrated_percent),
                        borderColor: '#ff5252',
                        backgroundColor: sentGradient,
                        fill: true,
                        tension: 0.4,
                        pointBackgroundColor: '#ff5252',
                        pointRadius: 3,
                        pointHoverRadius: 6
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: { ticks: { color: '#71717a', maxRotation: 45 }, grid: { color: 'rgba(255,255,255,0.05)' } },
                        y: { beginAtZero: true, max: 100, ticks: { color: '#71717a', callback: v => v + '%' }, grid: { color: 'rgba(255,255,255,0.05)' } }
                    },
                    plugins: { legend: { labels: { color: '#a1a1aa' } } },
                    animation: { duration: 1500 }
                }
            });
        }

    } catch (err) {
        console.error('Failed to load analytics', err);
    }
}

async function loadAgentQueue() {
    try {
        const tickets = await fetchJson('/api/my-assigned-tickets');
        const tbody = document.querySelector('#agent-ticket-table tbody');
        tbody.innerHTML = tickets.map(t => `
            <tr onclick="openTicketDetail('${t.id}')" style="cursor: pointer;" title="Click to view details">
                <td class="ticket-id-cell">${t.id.substring(0,8)}</td>
                <td>${t.title}</td>
                <td><span class="badge badge-category">${t.category}</span></td>
                <td><span class="badge badge-${t.priority}">${t.priority}</span></td>
                <td><span class="badge badge-${t.status}">${t.status}</span></td>
                <td style="display: flex; gap: 0.5rem; align-items: center;">
                    <button class="btn btn-ghost" onclick="event.stopPropagation(); openAgentChat('${t.id}', '${t.submitter_name || 'User'}')" style="padding: 4px 10px; font-size: 12px;">Chat</button>
                    ${t.status !== 'resolved' ? `<button class="btn btn-success" onclick="event.stopPropagation(); resolveTicket('${t.id}')" style="padding: 4px 10px; font-size: 12px; border-radius: 4px; border: none; background: #00e676; color: #12121a; font-weight: 600;">Resolve</button>` : ''}
                </td>
            </tr>
        `).join('');
    } catch (err) {
        console.error('Failed to load queue', err);
    }
}

async function loadActiveChats() {
    try {
        const tickets = await fetchJson('/api/my-assigned-tickets');
        const list = document.getElementById('active-chat-list');
        list.innerHTML = tickets.map(t => `
            <div class="nav-item" style="padding: 0.5rem; border: 1px solid var(--glass-border);" onclick="openAgentChat('${t.id}', '${t.submitter_name || 'User'}')">
                <div style="font-size: 0.85rem; font-weight: 600;">${t.submitter_name || 'User'}</div>
                <div style="font-size: 0.75rem; color: var(--text-muted);">${t.title.substring(0, 30)}...</div>
            </div>
        `).join('');
    } catch (err) {
        console.error('Failed to load active chats', err);
    }
}

async function openAgentChat(ticketId, userName) {
    // Switch to chat tab if not already there
    const chatTab = document.querySelector('[data-tab="agent-chat"]');
    if (chatTab) {
        // Find the section and show it even if hidden from sidebar for users
        document.querySelectorAll('.tab-page').forEach(p => p.classList.add('hidden'));
        document.getElementById('tab-agent-chat').classList.remove('hidden');
        
        // Update sidebar active state if possible
        document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
        if (currentUser.role === 'agent' || currentUser.role === 'admin') {
            chatTab.classList.add('active');
        }
    }

    const chatHeader = document.getElementById('chat-header');
    chatHeader.innerHTML = `
        <span id="chat-with-user">Ticket: ${ticketId.substring(0,8)} | Chatting with: ${userName}</span>
        <div style="display: flex; gap: 0.5rem; align-items: center;">
            <button id="header-resolve-btn" class="btn btn-success" onclick="resolveTicket('${ticketId}')" style="padding: 4px 12px; font-size: 12px; display: none;">✅ Resolve Ticket</button>
            <span id="chat-status-dot"></span>
        </div>
    `;

    document.getElementById('chat-input-area').classList.remove('hidden');
    
    // Reset chat view
    const input = document.getElementById('chat-input');
    if (input) {
        input.disabled = false;
        input.placeholder = 'Type a message...';
        input.value = '';
    }
    const sendBtn = document.getElementById('chat-send-btn');
    if (sendBtn) sendBtn.disabled = false;

    // Fetch individual ticket to get latest whisper and status
    try {
        const ticket = await fetchJson(`/api/tickets/${ticketId}`);
        if (ticket) {
            if (currentUser.role !== 'user' && ticket.whisper_suggestion) {
                showWhisper(ticket.whisper_suggestion, ticket.sentiment_alert === 'angry' ? 'alert' : 'info');
            }
            // Show resolve button only if not already resolved AND is staff
            if (ticket.status !== 'resolved' && (currentUser.role === 'agent' || currentUser.role === 'admin')) {
                document.getElementById('header-resolve-btn').style.display = 'block';
            }
            
            // If already resolved, disable input for everyone
            if (ticket.status === 'resolved') {
                if (input) {
                    input.disabled = true;
                    input.placeholder = 'This ticket has been resolved.';
                }
                if (sendBtn) sendBtn.disabled = true;
            }
        }
    } catch (e) {
        console.error('Failed to fetch ticket for whisperer', e);
    }

    loadChatMessages(ticketId);
    initChatWebSocket(ticketId);
}

function initChatWebSocket(ticketId) {
    if (currentWs) currentWs.close();

    const token = getToken();
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    currentWs = new WebSocket(`${protocol}//${window.location.host}/ws/chat/${ticketId}?token=${token}`);

    currentWs.onopen = () => {
        document.getElementById('chat-status-dot').style.background = '#00ff00';
    };

    currentWs.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.ticket_resolved || msg.type === 'ticket_resolved') {
            // Disable input and show resolution message
            const input = document.getElementById('chat-input');
            if (input) {
                input.disabled = true;
                input.placeholder = 'This ticket has been resolved.';
            }
            const sendBtn = document.getElementById('chat-send-btn');
            if (sendBtn) sendBtn.disabled = true;
            
            const resolveBtn = document.getElementById('header-resolve-btn');
            if (resolveBtn) resolveBtn.style.display = 'none';
        }
        appendChatMessage(msg);
    };

    currentWs.onclose = () => {
        document.getElementById('chat-status-dot').style.background = 'gray';
    };

    // Setup send button
    const sendBtn = document.getElementById('chat-send-btn');
    const input = document.getElementById('chat-input');
    
    // Clear old listeners
    const newSendBtn = sendBtn.cloneNode(true);
    sendBtn.parentNode.replaceChild(newSendBtn, sendBtn);
    
    newSendBtn.onclick = () => {
        const content = input.value.trim();
        if (content && currentWs.readyState === WebSocket.OPEN) {
            currentWs.send(JSON.stringify({ content }));
            input.value = '';
        }
    };
    
    input.onkeypress = (e) => { if (e.key === 'Enter') newSendBtn.click(); };
}

async function loadChatMessages(ticketId) {
    const messages = await fetchJson(`/api/tickets/${ticketId}/messages`);
    const container = document.getElementById('chat-messages');
    container.innerHTML = '';
    messages.forEach(msg => appendChatMessage(msg));
}

function appendChatMessage(msg) {
    const container = document.getElementById('chat-messages');
    if (!container) return;
    const div = document.createElement('div');
    div.style.marginBottom = '10px';
    div.style.padding = '8px 12px';
    div.style.borderRadius = '8px';
    div.style.maxWidth = '80%';
    
    if (msg.sender_role === 'agent') {
        div.style.background = 'rgba(108, 99, 255, 0.2)';
        div.style.marginLeft = 'auto';
    } else if (msg.type === 'ticket_resolved' || msg.sender_role === 'system') {
        div.style.background = 'rgba(0, 230, 118, 0.1)';
        div.style.border = '1px solid rgba(0, 230, 118, 0.3)';
        div.style.margin = '10px auto';
        div.style.textAlign = 'center';
        div.style.color = '#00e676';
        div.style.fontWeight = '600';
    } else {
        div.style.background = 'rgba(255, 255, 255, 0.05)';
    }
    
    const sender = msg.sender_name || (msg.is_ai ? 'AI Agent' : 'User');
    div.innerHTML = `
        <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 4px;">${sender}</div>
        <div>${msg.content}</div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

async function loadUserHistory() {
    try {
        const tickets = await fetchJson('/api/tickets/mine');
        const tbody = document.querySelector('#user-ticket-table tbody');
        tbody.innerHTML = tickets.map(t => `
            <tr style="cursor: pointer;" title="Click to view details">
                <td class="ticket-id-cell" onclick="openTicketDetail('${t.id}')">${t.id.substring(0,8)}</td>
                <td onclick="openTicketDetail('${t.id}')">${t.title}</td>
                <td onclick="openTicketDetail('${t.id}')"><span class="badge badge-${t.status}">${t.status}</span></td>
                <td>
                    <button class="btn btn-ghost" onclick="event.stopPropagation(); openAgentChat('${t.id}', 'Support')" style="padding: 4px 10px; font-size: 12px; width: auto;">💬 Chat</button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        console.error('Failed to load history', err);
    }
}

async function loadGlobalTickets() {
    try {
        const tickets = await fetchJson('/api/tickets');
        const tbody = document.querySelector('#admin-ticket-table tbody');
        tbody.innerHTML = tickets.map(t => `
            <tr onclick="openTicketDetail('${t.id}')" class="${t.status === 'resolved' ? 'resolved-row' : ''}" style="cursor: pointer;" title="Click to view details">
                <td class="ticket-id-cell">${t.id.substring(0,8)}</td>
                <td><div style="font-size:0.75rem">${t.submitter_name}</div><div style="font-size:0.7rem; color:var(--text-muted)">${t.submitter_email}</div></td>
                <td>${t.title}</td>
                <td><span class="badge badge-category">${t.category || 'N/A'}</span></td>
                <td><span class="badge badge-${t.priority}">${t.priority || 'N/A'}</span></td>
                <td><span class="badge badge-${t.status}">${t.status}</span></td>
                <td>${t.assigned_agent_name || 'Unassigned'}</td>
                <td>
                    ${(currentUser.role === 'agent' || currentUser.role === 'admin') && 
                      (!t.assigned_agent_name || t.assigned_agent_name === 'Unassigned') ? 
                        `<button class="btn btn-ghost" onclick="event.stopPropagation(); assignTicketToMe('${t.id}')" style="padding: 2px 6px; font-size: 10px; width: auto;">Assign</button>` : 
                        (t.assigned_to_id === currentUser.id && t.status !== 'resolved' ? 
                         `<button class="btn btn-ghost" onclick="event.stopPropagation(); resolveTicket('${t.id}')" style="padding: 2px 6px; font-size: 10px; width: auto; color: var(--color-success);">Resolve</button>` : '')
                    }
                </td>
            </tr>
        `).join('');
    } catch (err) {
        console.error('Failed to load global tickets', err);
    }
}

async function loadTeam() {
    try {
        const data = await fetchJson('/api/analytics/agent-performance');
        const grid = document.getElementById('team-grid');
        grid.innerHTML = data.map(a => `
            <div class="glass-card" style="padding: 1.2rem;">
                <div style="display:flex; justify-content:space-between; align-items:start; margin-bottom: 0.8rem;">
                    <div>
                        <div style="font-weight:600;">${a.name}</div>
                        <div style="font-size:0.75rem; color:var(--text-muted)">${a.department || 'General'}</div>
                    </div>
                    <span class="badge badge-outline">${a.open_count} open</span>
                </div>
                <div style="font-size: 0.75rem; color:var(--text-muted)">
                    Resolved: ${a.resolved_count} | Avg: ${Math.round(a.avg_resolution_minutes || 0)}m
                </div>
            </div>
        `).join('');
    } catch (err) {
        console.error('Failed to load team', err);
    }
}

function toggleAddAgentForm() {
    document.getElementById('add-agent-form').classList.toggle('hidden');
}

async function submitNewAgent() {
    const formData = {
        name: document.getElementById('new-agent-name').value,
        email: document.getElementById('new-agent-email').value,
        password: document.getElementById('new-agent-password').value,
        employee_id: document.getElementById('new-agent-employee-id').value,
        department: document.getElementById('new-agent-department').value,
        role: 'agent'
    };
    
    try {
        const res = await fetch('/api/admin/create-agent', {
            method: 'POST',
            headers: authHeaders(),
            body: JSON.stringify(formData)
        });
        if (res.ok) {
            toggleAddAgentForm();
            loadTeam();
        }
    } catch (err) {
        console.error('Failed to create agent', err);
    }
}

// Ticket Submission Logic
document.getElementById('unified-ticket-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector('button');
    btn.disabled = true;
    btn.textContent = 'Submitting...';

    const ticketData = {
        title: document.getElementById('ticketTitle').value,
        description: document.getElementById('ticketDescription').value,
        submitter_name: currentUser.name,
        submitter_email: currentUser.email
    };

    try {
        const res = await fetch('/api/tickets', {
            method: 'POST',
            headers: authHeaders(),
            body: JSON.stringify(ticketData)
        });
        if (res.ok) {
            const data = await res.json();
            
            // Hide form, show status
            document.getElementById('ticket-submission-container').classList.add('hidden');
            document.getElementById('unified-status-section').classList.remove('hidden');
            
            startPolling(data.id);
        }
    } catch (err) {
        console.error('Submission error', err);
        btn.disabled = false;
        btn.textContent = 'Analyze & Submit';
    }
});

function startPolling(ticketId) {
    const interval = setInterval(async () => {
        try {
            const ticket = await fetchJson(`/api/tickets/${ticketId}`);
            if (ticket.status === 'resolved' || ticket.status === 'escalated') {
                clearInterval(interval);
                showResult(ticket);
            }
        } catch (err) {
            console.error('Polling error', err);
        }
    }, 3000);
}

function showResult(ticket) {
    document.getElementById('unified-processing-view').classList.add('hidden');
    document.getElementById('unified-result-view').classList.remove('hidden');
    
    document.getElementById('res-status').textContent = ticket.status.toUpperCase();
    document.getElementById('res-status').className = `badge badge-${ticket.status}`;
    document.getElementById('res-category').textContent = ticket.category || 'General';
    document.getElementById('res-text').textContent = ticket.ai_response || 'Our agents are looking into this.';
}

async function fetchJson(url) {
    try {
        const res = await fetch(url, { headers: authHeaders() });
        if (res.status === 401) {
            logout();
            return null;
        }
        if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
        return await res.json();
    } catch (err) {
        console.error(`Fetch failed for ${url}:`, err);
        return null;
    }
}

// ==================== FEATURE 4: THEME TOGGLE ====================

function toggleTheme() {
    const html = document.documentElement;
    const current = html.getAttribute('data-theme');
    const newTheme = current === 'light' ? 'dark' : 'light';
    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('ai-ticket-theme', newTheme);
    document.getElementById('theme-icon').textContent = newTheme === 'light' ? '☀️' : '🌙';
}

// Auto-detect theme on load
function initTheme() {
    const saved = localStorage.getItem('ai-ticket-theme');
    if (saved) {
        document.documentElement.setAttribute('data-theme', saved);
        const icon = document.getElementById('theme-icon');
        if (icon) icon.textContent = saved === 'light' ? '☀️' : '🌙';
    } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
        document.documentElement.setAttribute('data-theme', 'light');
        const icon = document.getElementById('theme-icon');
        if (icon) icon.textContent = '☀️';
    }
}

// ==================== FEATURE 6: NOTIFICATIONS ====================

let notifPanelOpen = false;

async function loadNotifications() {
    try {
        const data = await fetchJson('/api/notifications/unread-count');
        const badge = document.getElementById('notif-badge');
        if (badge && data) {
            badge.textContent = data.count || '0';
            badge.style.display = data.count > 0 ? 'flex' : 'none';
        }
    } catch (err) { /* ignore */ }
}

function toggleNotificationPanel() {
    const panel = document.getElementById('notif-panel');
    notifPanelOpen = !notifPanelOpen;
    panel.classList.toggle('hidden', !notifPanelOpen);
    if (notifPanelOpen) {
        loadNotificationList();
    }
}

async function loadNotificationList() {
    try {
        const notifications = await fetchJson('/api/notifications');
        const list = document.getElementById('notif-list');
        if (!notifications || notifications.length === 0) {
            list.innerHTML = '<div style="padding: 1.5rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">No notifications</div>';
            return;
        }
        list.innerHTML = notifications.map(n => {
            const icons = { info: 'ℹ️', success: '✅', warning: '⚠️', assignment: '📋' };
            const time = n.created_at ? new Date(n.created_at).toLocaleString() : '';
            return `
                <div class="notif-item ${n.is_read ? '' : 'unread'}" onclick="onNotifClick('${n.id}', '${n.ticket_id || ''}')">
                    <span>${icons[n.type] || 'ℹ️'}</span>
                    <div>
                        <div>${n.message}</div>
                        <div class="notif-time">${time}</div>
                    </div>
                </div>`;
        }).join('');
    } catch (err) {
        console.error('Failed to load notifications', err);
    }
}

async function onNotifClick(notifId, ticketId) {
    try {
        await fetch(`/api/notifications/${notifId}/read`, {
            method: 'PATCH',
            headers: authHeaders()
        });
        loadNotifications();
        if (ticketId) openTicketDetail(ticketId);
        toggleNotificationPanel();
    } catch (err) { /* ignore */ }
}

async function markAllNotificationsRead() {
    try {
        await fetch('/api/notifications/mark-all-read', {
            method: 'POST',
            headers: authHeaders()
        });
        loadNotifications();
        loadNotificationList();
    } catch (err) { /* ignore */ }
}

// Poll notifications every 15 seconds
setInterval(loadNotifications, 15000);
loadNotifications();

// ==================== FEATURE 3: TICKET DETAIL MODAL ====================

async function openTicketDetail(ticketId) {
    const modal = document.getElementById('ticket-detail-modal');
    modal.classList.remove('hidden');

    // Loading state
    document.getElementById('modal-ticket-title').textContent = 'Loading...';
    document.getElementById('modal-ticket-meta').innerHTML = '';
    document.getElementById('modal-ai-summary').innerHTML = '<em>Generating AI summary...</em>';
    document.getElementById('modal-timeline').innerHTML = '';

    try {
        // Fetch ticket data
        const ticket = await fetchJson(`/api/tickets/${ticketId}`);
        if (!ticket) { closeTicketModal(); return; }

        document.getElementById('modal-ticket-title').textContent = ticket.title || 'Ticket Detail';
        document.getElementById('modal-ticket-meta').innerHTML = `
            <span class="badge badge-${ticket.status}">${(ticket.status || '').toUpperCase()}</span>
            <span class="badge" style="background: rgba(108,99,255,0.2); color: #a5b4fc;">${ticket.category || 'N/A'}</span>
            <span class="badge" style="background: rgba(255,171,64,0.2); color: #ffab40;">${ticket.priority || 'N/A'}</span>
            <span class="badge" style="background: rgba(0,230,118,0.2); color: #00e676;">Agent: ${ticket.assigned_agent_name || 'Unassigned'}</span>
            ${(currentUser.role === 'agent' || currentUser.role === 'admin') && 
              (!ticket.assigned_agent_name || ticket.assigned_agent_name === 'Unassigned') ? 
                `<button class="btn btn-ghost" onclick="assignTicketToMe('${ticket.id}'); closeTicketModal();" style="margin-left: auto; width: auto; padding: 4px 12px; font-size: 12px; border: 1px solid var(--accent-primary);">Assign to Me</button>` : ''}
            ${(ticket.assigned_to_id === currentUser.id && ticket.status !== 'resolved') ? 
                `<button class="btn btn-success" onclick="resolveTicket('${ticket.id}'); closeTicketModal();" style="margin-left: auto; width: auto; padding: 4px 12px; font-size: 12px;">✅ Mark Resolved</button>` : ''}
        `;

        // Fetch and render timeline
        const timeline = await fetchJson(`/api/tickets/${ticketId}/timeline`);
        if (timeline && timeline.length > 0) {
            document.getElementById('modal-timeline').innerHTML = timeline.map(t => `
                <div class="timeline-item">
                    <div class="timeline-dot ${t.status}"></div>
                    <div class="timeline-title">${t.icon} ${t.title}</div>
                    <div class="timeline-desc">${t.description}</div>
                    ${t.timestamp ? `<div class="timeline-time">${new Date(t.timestamp).toLocaleString()}</div>` : ''}
                </div>
            `).join('');
        } else {
            document.getElementById('modal-timeline').innerHTML = '<p style="color: var(--text-muted);">No timeline data available</p>';
        }

        // Fetch AI summary
        const summaryData = await fetchJson(`/api/tickets/${ticketId}/ai-summary`);
        document.getElementById('modal-ai-summary').innerHTML = `
            <div style="font-size: 0.8rem; color: var(--accent-secondary); margin-bottom: 4px;">🤖 AI Summary</div>
            <div style="font-size: 0.9rem;">${summaryData?.summary || 'No summary available.'}</div>
        `;

    } catch (err) {
        console.error('Failed to load ticket detail', err);
        document.getElementById('modal-ai-summary').innerHTML = '<p>Failed to load ticket details.</p>';
    }
}

function closeTicketModal() {
    document.getElementById('ticket-detail-modal').classList.add('hidden');
}

// ==================== FEATURE 5: CSV EXPORT ====================

async function exportCSV() {
    try {
        const res = await fetch('/api/export/tickets/csv', { headers: authHeaders() });
        if (!res.ok) throw new Error('Export failed');
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `tickets_export_${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } catch (err) {
        console.error('Export failed', err);
        alert('Export failed. Please try again.');
    }
}

async function resolveTicket(ticketId) {
    if (!confirm('Are you sure you want to mark this ticket as resolved? This will notify the user via email.')) return;
    
    try {
        const res = await fetch(`/api/tickets/${ticketId}/status`, {
            method: 'PATCH',
            headers: authHeaders(),
            body: JSON.stringify({ status: 'resolved' })
        });
        
        if (res.ok) {
            // Refresh counts and all relevant views
            loadAnalytics();
            loadAgentQueue();
            loadGlobalTickets();
            
            // If we are in chat header, hide the button
            const headerBtn = document.getElementById('header-resolve-btn');
            if (headerBtn) headerBtn.style.display = 'none';

            alert('Ticket marked as resolved and user notified!');
        } else {
            const err = await res.json();
            alert(`Failed: ${err.detail || 'Unknown error'}`);
        }
    } catch (err) {
        console.error('Resolution error', err);
        alert('Error communicating with the server.');
    }
}

async function assignTicketToMe(ticketId) {
    try {
        const agentId = currentUser.user_id || currentUser.id;
        console.log('Assigning ticket:', ticketId, 'to agent:', agentId);
        
        const res = await fetch(`/api/tickets/${ticketId}/assign`, {
            method: 'POST',
            headers: authHeaders(),
            body: JSON.stringify({ agent_id: agentId || "" })
        });
        
        if (res.ok) {
            alert('Ticket assigned to you!');
            loadGlobalTickets();
            if (currentUser.role === 'agent') loadAgentQueue();
        } else {
            const err = await res.json();
            alert(`Failed to assign: ${err.detail || 'Unknown error'}`);
        }
    } catch (err) {
        console.error('Assignment error', err);
        alert('Error communicating with the server.');
    }
}
