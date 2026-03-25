function getToken() { return localStorage.getItem('ai_ticket_token'); }

function getUser() { try { return JSON.parse(localStorage.getItem('ai_ticket_user')); } catch (e) { return null; } }

function authHeaders() { return { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + getToken() }; }

function saveAuth(r) {
    const token = r.access_token || r.token;
    if (!token) { console.error('No token:', r); return false; }
    localStorage.setItem('ai_ticket_token', token);
    localStorage.setItem('ai_ticket_user', JSON.stringify({ 
        name: r.name || 'User', 
        email: r.email || '',
        role: r.role || 'user', 
        user_id: r.user_id || r.id || '',
        employee_id: r.employee_id || null
    }));
    return true;
}

function logout() { localStorage.removeItem('ai_ticket_token');
    localStorage.removeItem('ai_ticket_user');
    window.location.href = 'login.html'; }

function requireAuth(roles = []) {
    const token = getToken();
    const user = getUser();
    if (!token || !user) { window.location.href = 'login.html'; return null; }
    if (roles.length > 0 && !roles.includes(user.role)) { window.location.href = 'login.html'; return null; }
    return user;
}
async function apiGet(url) { try { const r = await fetch(url, { headers: authHeaders() }); if (r.status === 401) { logout(); return null; } return await r.json(); } catch (e) { return null; } }
async function apiPost(url, body) { try { const r = await fetch(url, { method: 'POST', headers: authHeaders(), body: JSON.stringify(body) }); if (r.status === 401) { logout(); return null; } return await r.json(); } catch (e) { return null; } }
async function apiPatch(url, body) { try { const r = await fetch(url, { method: 'PATCH', headers: authHeaders(), body: JSON.stringify(body) }); if (r.status === 401) { logout(); return null; } return await r.json(); } catch (e) { return null; } }