/* Admin Portal Functions */
async function loadUserManagement(){
    const users=await fetchJson('/api/admin/users');
    const tb=document.getElementById('users-tbody');
    if(!tb||!users)return;
    tb.innerHTML=users.map(u=>`<tr>
        <td style="font-weight:600">${u.name}</td>
        <td>${u.email}</td>
        <td>${u.department||'N/A'}</td>
        <td><span class="badge badge-info">${u.ticket_count}</span></td>
        <td><span class="badge" style="background:${u.is_active?'#dcfce7':'#fee2e2'};color:${u.is_active?'#16a34a':'#dc2626'}">${u.is_active?'Active':'Disabled'}</span></td>
        <td>${u.created_at?new Date(u.created_at).toLocaleDateString():'-'}</td>
        <td style="text-align:right;display:flex;gap:0.4rem;justify-content:flex-end">
            <button class="btn btn-ghost btn-sm" onclick="toggleUserStatus('${u.id}',${!u.is_active})">${u.is_active?'Disable':'Enable'}</button>
            <button class="btn btn-ghost btn-sm" onclick="resetUserPw('${u.id}')">Reset PW</button>
        </td></tr>`).join('');
}
async function toggleUserStatus(id,active){
    await fetch(`/api/admin/users/${id}/status`,{method:'PATCH',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify({is_active:active})});
    showToast(active?'User enabled':'User disabled');loadUserManagement();
}
async function resetUserPw(id){
    const pw=prompt('Enter new password:');if(!pw)return;
    await fetch(`/api/admin/users/${id}/reset-password`,{method:'PATCH',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify({new_password:pw})});
    showToast('Password reset');
}
async function loadAgentManagement(){
    const agents=await fetchJson('/api/admin/agents');
    const tb=document.getElementById('agents-tbody');
    if(!tb||!agents)return;
    tb.innerHTML=agents.map(a=>`<tr>
        <td style="font-weight:600">${a.name}</td>
        <td>${a.email}</td>
        <td style="font-family:monospace;font-size:0.8rem">${a.employee_id||'N/A'}</td>
        <td><span class="badge" style="background:#f1f5f9;color:#64748b">${a.department}</span></td>
        <td><span class="badge badge-info">${a.open_count}</span></td>
        <td>${a.resolved_count}</td>
        <td>${a.avg_resolution_hours}h</td>
        <td><span class="badge" style="background:${a.is_active?'#dcfce7':'#fee2e2'};color:${a.is_active?'#16a34a':'#dc2626'}">${a.is_active?'Active':'Disabled'}</span></td>
        <td style="text-align:right;display:flex;gap:0.4rem;justify-content:flex-end">
            <button class="btn btn-ghost btn-sm" onclick="toggleAgentStatus('${a.id}',${!a.is_active})">${a.is_active?'Disable':'Enable'}</button>
            <button class="btn btn-ghost btn-sm" onclick="editAgent('${a.id}','${a.name}','${a.department}','${a.employee_id||''}')">Edit</button>
        </td></tr>`).join('');
}
function showAddAgentForm(){document.getElementById('add-agent-form-wrap').classList.remove('hidden');}
function hideAddAgentForm(){document.getElementById('add-agent-form-wrap').classList.add('hidden');}
async function toggleAgentStatus(id,active){
    await fetch(`/api/admin/agents/${id}/status`,{method:'PATCH',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify({is_active:active})});
    showToast(active?'Agent enabled':'Agent disabled');loadAgentManagement();
}
function editAgent(id,name,dept,empId){
    const newName=prompt('Agent name:',name);if(!newName)return;
    const newDept=prompt('Department:',dept);
    const newEmp=prompt('Employee ID:',empId);
    fetch(`/api/admin/agents/${id}`,{method:'PATCH',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify({name:newName,department:newDept,employee_id:newEmp})}).then(()=>{showToast('Agent updated');loadAgentManagement();});
}
document.addEventListener('DOMContentLoaded',()=>{
    const af=document.getElementById('add-agent-form');
    if(af)af.addEventListener('submit',async e=>{
        e.preventDefault();
        const body={name:document.getElementById('new-agent-name').value,email:document.getElementById('new-agent-email').value,password:document.getElementById('new-agent-password').value,role:document.getElementById('new-agent-role').value,department:document.getElementById('new-agent-dept').value,employee_id:document.getElementById('new-agent-empid').value};
        const res=await fetch('/api/admin/create-staff',{method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)});
        if(res.ok){showToast('Agent created!');hideAddAgentForm();af.reset();loadAgentManagement();}
        else{const d=await res.json();showToast(d.detail||'Error','alert');}
    });
});
async function loadAISuggestions(){
    const items=await fetchJson('/api/admin/ai-suggestions');
    const tb=document.getElementById('ai-suggestions-tbody');
    if(!tb||!items)return;
    tb.innerHTML=items.map(t=>{
        const urg=t.urgency_score||0;
        const urgColor=urg>0.8?'#ef4444':urg>0.5?'#f59e0b':'#10b981';
        return `<tr>
        <td style="font-weight:600">${t.title.substring(0,40)}...</td>
        <td>${t.submitter_name}</td>
        <td><span class="badge" style="background:#f1f5f9;color:#64748b">${t.ai_category||'N/A'}</span></td>
        <td><span class="badge" style="background:${t.ai_priority==='High'?'#fee2e2':'#fef3c7'};color:${t.ai_priority==='High'?'#ef4444':'#d97706'}">${t.ai_priority||'N/A'}</span></td>
        <td><span style="color:${urgColor};font-weight:700">${(urg*100).toFixed(0)}%</span></td>
        <td><span class="badge">${t.status}</span></td>
        <td style="text-align:right;display:flex;gap:0.4rem;justify-content:flex-end">
            <button class="btn btn-primary btn-sm" onclick="approveAI('${t.id}')">Approve</button>
            <button class="btn btn-ghost btn-sm" onclick="openTicketDetail('${t.id}')">View</button>
        </td></tr>`;
    }).join('');
}
async function approveAI(id){
    await fetch(`/api/admin/tickets/${id}/approve-ai`,{method:'POST',headers:authHeaders()});
    showToast('AI decision approved');loadAISuggestions();
}
async function loadReports(){
    const overview=await fetchJson('/api/analytics/overview');
    const sg=document.getElementById('analytics-stats-grid');
    if(sg&&overview){
        const cards=[{k:'total',l:'Total Tickets',i:'🎫',c:'#16a34a'},{k:'resolved',l:'Resolved',i:'✅',c:'#10b981'},{k:'pending',l:'Pending',i:'⏳',c:'#f59e0b'},{k:'escalated',l:'Escalated',i:'🔥',c:'#ef4444'}];
        sg.innerHTML=cards.map(c=>`<div class="stat-card-admin"><div class="stat-icon-wrap" style="background:${c.c}15">${c.i}</div><div class="stat-number" style="color:${c.c}">${overview[c.k]??0}</div><div class="stat-label-sm">${c.l}</div></div>`).join('');
    }
    const monthly=await fetchJson('/api/admin/reports/monthly');
    destroyChart('report-monthly-chart');
    const mc=document.getElementById('report-monthly-chart');
    if(mc&&monthly){
        chartInstances['report-monthly-chart']=new Chart(mc,{type:'bar',data:{labels:monthly.map(m=>m.month),datasets:[{label:'Total',data:monthly.map(m=>m.total),backgroundColor:'rgba(59,130,246,0.7)'},{label:'Resolved',data:monthly.map(m=>m.resolved),backgroundColor:'rgba(16,185,129,0.7)'}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#64748b'}}},scales:{x:{ticks:{color:'#64748b'},grid:{color:'#f1f5f9'}},y:{ticks:{color:'#64748b'},grid:{color:'#f1f5f9'},beginAtZero:true}}}});
    }
    const cats=await fetchJson('/api/analytics/categories');
    destroyChart('report-category-chart');
    const cc=document.getElementById('report-category-chart');
    if(cc&&cats){
        const colors=['#10b981','#3b82f6','#f59e0b','#ef4444','#8b5cf6','#ec4899','#06b6d4'];
        chartInstances['report-category-chart']=new Chart(cc,{type:'doughnut',data:{labels:cats.map(c=>c.category),datasets:[{data:cats.map(c=>c.count),backgroundColor:colors.slice(0,cats.length),borderWidth:0}]},options:{responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{legend:{position:'bottom',labels:{color:'#64748b',font:{size:11}}}}}});
    }
    const agPerf=await fetchJson('/api/analytics/agent-performance');
    destroyChart('report-agent-chart');
    const ac=document.getElementById('report-agent-chart');
    if(ac&&agPerf){
        chartInstances['report-agent-chart']=new Chart(ac,{type:'bar',data:{labels:agPerf.map(a=>a.name),datasets:[{label:'Open',data:agPerf.map(a=>a.open_count),backgroundColor:'#f59e0b'},{label:'Resolved',data:agPerf.map(a=>a.resolved_count),backgroundColor:'#10b981'}]},options:{responsive:true,maintainAspectRatio:false,indexAxis:'y',plugins:{legend:{labels:{color:'#64748b'}}},scales:{x:{ticks:{color:'#64748b'},grid:{color:'#f1f5f9'},beginAtZero:true},y:{ticks:{color:'#64748b'},grid:{display:false}}}}});
    }
    const sla=await fetchJson('/api/admin/reports/sla');
    const sg2=document.getElementById('sla-compliance-grid');
    if(sg2&&sla){
        sg2.innerHTML=sla.map(s=>{
            const c=s.compliance_rate>=90?'#10b981':s.compliance_rate>=70?'#f59e0b':'#ef4444';
            return `<div class="card" style="padding:1rem;display:flex;justify-content:space-between;align-items:center">
                <div><div style="font-weight:700">${s.priority} Priority</div><div style="font-size:0.78rem;color:var(--text-muted)">SLA: ${s.sla_hours}h · ${s.total} tickets</div></div>
                <div style="text-align:right"><div style="font-size:1.5rem;font-weight:800;color:${c}">${s.compliance_rate}%</div><div style="font-size:0.7rem;color:var(--text-muted)">${s.within_sla} within / ${s.breached} breached</div></div></div>`;
        }).join('');
    }
}
async function loadKnowledgeBase(){
    const articles=await fetchJson('/api/kb/articles');
    const list=document.getElementById('kb-articles-list');
    if(!list)return;
    if(!articles||articles.length===0){list.innerHTML='<div class="card" style="text-align:center;padding:3rem"><p style="color:var(--text-muted)">No articles yet. Click "+ New Article" to add one.</p></div>';return;}
    list.innerHTML=articles.map(a=>`<div class="card" style="margin-bottom:1rem">
        <div style="display:flex;justify-content:space-between;align-items:flex-start">
            <div style="flex:1;min-width:0">
                <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:0.5rem">
                    <span style="font-weight:700;font-size:1rem">${a.title}</span>
                    <span class="badge" style="background:#f1f5f9;color:#64748b">${a.category||'General'}</span>
                    <span class="badge" style="background:${a.is_active?'#dcfce7':'#fef3c7'};color:${a.is_active?'#16a34a':'#b45309'}">${a.is_active?'Active':'Draft'}</span>
                </div>
                <div style="color:var(--text-secondary);font-size:0.875rem;margin-bottom:0.5rem"><strong>Q:</strong> ${a.question}</div>
                <div style="color:var(--text-muted);font-size:0.82rem;line-height:1.6;max-height:80px;overflow:hidden">${a.answer.substring(0,200)}${a.answer.length>200?'...':''}</div>
                ${a.keywords?`<div style="margin-top:0.5rem">${a.keywords.split(',').map(k=>`<span class="badge" style="background:#eff6ff;color:#3b82f6;margin-right:0.25rem">${k.trim()}</span>`).join('')}</div>`:''}
            </div>
            <div style="display:flex;gap:0.4rem;flex-shrink:0;margin-left:1rem">
                <button class="btn btn-ghost btn-sm" onclick="editKBArticle('${a.id}')">Edit</button>
                <button class="btn btn-danger btn-sm" onclick="deleteKBArticle('${a.id}')">Delete</button>
            </div>
        </div>
    </div>`).join('');
}
function showAddKBForm(){
    document.getElementById('kb-article-form-wrap').classList.remove('hidden');
    document.getElementById('kb-form-title').textContent='Create New Article';
    document.getElementById('kb-submit-btn').textContent='Create Article';
    document.getElementById('kb-edit-id').value='';
    document.getElementById('kb-article-form').reset();
}
function hideKBForm(){document.getElementById('kb-article-form-wrap').classList.add('hidden');}
async function editKBArticle(id){
    const articles=await fetchJson('/api/kb/articles');
    const a=articles?.find(x=>x.id===id);if(!a)return;
    document.getElementById('kb-article-form-wrap').classList.remove('hidden');
    document.getElementById('kb-form-title').textContent='Edit Article';
    document.getElementById('kb-submit-btn').textContent='Update Article';
    document.getElementById('kb-edit-id').value=id;
    document.getElementById('kb-title').value=a.title;
    document.getElementById('kb-category').value=a.category||'General';
    document.getElementById('kb-keywords').value=a.keywords||'';
    document.getElementById('kb-question').value=a.question;
    document.getElementById('kb-answer').value=a.answer;
}
async function deleteKBArticle(id){
    if(!confirm('Delete this article?'))return;
    await fetch(`/api/kb/articles/${id}`,{method:'DELETE',headers:authHeaders()});
    showToast('Article deleted');loadKnowledgeBase();
}
document.addEventListener('DOMContentLoaded',()=>{
    const kf=document.getElementById('kb-article-form');
    if(kf)kf.addEventListener('submit',async e=>{
        e.preventDefault();
        const editId=document.getElementById('kb-edit-id').value;
        const body={title:document.getElementById('kb-title').value,question:document.getElementById('kb-question').value,answer:document.getElementById('kb-answer').value,category:document.getElementById('kb-category').value,keywords:document.getElementById('kb-keywords').value};
        if(editId){
            await fetch(`/api/kb/articles/${editId}`,{method:'PUT',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)});
            showToast('Article updated');
        }else{
            const res=await fetch('/api/kb/articles',{method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)});
            if(res.ok)showToast('Article created!');else{const d=await res.json();showToast(d.detail||'Error','alert');}
        }
        hideKBForm();loadKnowledgeBase();
    });
});
async function loadNotificationsCenter(){
    const data=await fetchJson('/api/admin/alerts');
    if(!data)return;
    const sm=document.getElementById('alerts-summary');
    if(sm){
        sm.innerHTML=[
            {l:'Critical',v:data.total_critical,c:'#ef4444',i:'🚨'},
            {l:'SLA Breach',v:data.total_sla,c:'#f59e0b',i:'⏰'},
            {l:'Overload',v:data.total_overload,c:'#3b82f6',i:'👤'}
        ].map(s=>`<div class="stat-card-admin" style="min-width:160px"><div class="stat-icon-wrap" style="background:${s.c}15">${s.i}</div><div class="stat-number" style="color:${s.c}">${s.v}</div><div class="stat-label-sm">${s.l}</div></div>`).join('');
    }
    const al=document.getElementById('alerts-list');
    if(al){
        if(!data.alerts||data.alerts.length===0){al.innerHTML='<div class="card" style="text-align:center;padding:2rem;color:var(--text-muted)">✅ No alerts — system is healthy!</div>';return;}
        al.innerHTML=data.alerts.map(a=>{
            const bc=a.severity==='danger'?'#fef2f2':a.severity==='warning'?'#fffbeb':'#f0f9ff';
            const tc=a.severity==='danger'?'#ef4444':a.severity==='warning'?'#f59e0b':'#3b82f6';
            return `<div class="card" style="margin-bottom:0.75rem;border-left:4px solid ${tc};background:${bc}">
                <div style="display:flex;align-items:flex-start;gap:0.75rem">
                    <span style="font-size:1.25rem">${a.icon}</span>
                    <div><div style="font-weight:700;color:${tc}">${a.title}</div><div style="font-size:0.85rem;color:var(--text-secondary);margin-top:0.25rem">${a.message}</div></div>
                    ${a.ticket_id?`<button class="btn btn-ghost btn-sm" style="margin-left:auto" onclick="openTicketDetail('${a.ticket_id}')">View</button>`:''}
                </div></div>`;
        }).join('');
    }
}
async function loadAlertCount(){
    const data=await fetchJson('/api/admin/alerts');
    const badge=document.getElementById('alert-count-badge');
    if(badge&&data){const total=data.alerts?data.alerts.length:0;badge.textContent=total>0?total:'';badge.style.display=total>0?'inline-block':'none';}
}
async function loadSystemSettings(){
    const s=await fetchJson('/api/admin/settings');if(!s)return;
    document.getElementById('set-sla-high').value=s.sla_high_hours||4;
    document.getElementById('set-sla-medium').value=s.sla_medium_hours||24;
    document.getElementById('set-sla-low').value=s.sla_low_hours||72;
    document.getElementById('set-departments').value=s.departments||'';
    document.getElementById('set-categories').value=s.ticket_categories||'';
    document.getElementById('set-max-tickets').value=s.max_tickets_per_agent||10;
    document.getElementById('set-escalation').value=s.escalation_threshold_hours||48;
    document.getElementById('set-mail').checked=s.mail_notifications_enabled==='true';
    document.getElementById('set-auto-assign').checked=s.auto_assign_enabled==='true';
}
document.addEventListener('DOMContentLoaded',()=>{
    const sf=document.getElementById('settings-form');
    if(sf)sf.addEventListener('submit',async e=>{
        e.preventDefault();
        const body={sla_high_hours:document.getElementById('set-sla-high').value,sla_medium_hours:document.getElementById('set-sla-medium').value,sla_low_hours:document.getElementById('set-sla-low').value,departments:document.getElementById('set-departments').value,ticket_categories:document.getElementById('set-categories').value,max_tickets_per_agent:document.getElementById('set-max-tickets').value,escalation_threshold_hours:document.getElementById('set-escalation').value,mail_notifications_enabled:document.getElementById('set-mail').checked?'true':'false',auto_assign_enabled:document.getElementById('set-auto-assign').checked?'true':'false'};
        await fetch('/api/admin/settings',{method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)});
        showToast('Settings saved!');
    });
});
async function loadAgentDashboard(){
    const stats=await fetchJson('/api/agent/dashboard-stats');if(!stats)return;
    const grid=document.getElementById('agent-dashboard-stats');
    if(grid){
        const cards=[{k:'assigned',l:'Assigned',i:'📋',c:'#3b82f6'},{k:'open',l:'Open',i:'📬',c:'#f59e0b'},{k:'in_progress',l:'In Progress',i:'⚙️',c:'#8b5cf6'},{k:'resolved',l:'Resolved',i:'✅',c:'#10b981'},{k:'high_priority',l:'High Priority',i:'🔥',c:'#ef4444'},{k:'escalated',l:'Escalated',i:'⚠️',c:'#f97316'},{k:'today_closed',l:'Closed Today',i:'📊',c:'#06b6d4'}];
        grid.innerHTML=cards.map(c=>`<div class="stat-card-admin"><div class="stat-icon-wrap" style="background:${c.c}15">${c.i}</div><div class="stat-number" style="color:${c.c}">${stats[c.k]??0}</div><div class="stat-label-sm">${c.l}</div></div>`).join('');
    }
    const tickets=await fetchJson('/api/agent/my-tickets');
    const tb=document.querySelector('#agent-recent-table tbody');
    if(tb&&tickets){
        tb.innerHTML=tickets.slice(0,8).map(t=>{
            const sc={resolved:'#10b981',escalated:'#f59e0b',pending:'#3b82f6',processing:'#8b5cf6'};
            const col=sc[t.status]||'#64748b';
            return `<tr onclick="openTicketDetail('${t.id}')" style="cursor:pointer">
                <td style="font-family:monospace;font-size:0.8rem">${t.id.substring(0,8)}</td>
                <td style="font-weight:600">${t.title}</td>
                <td><span class="badge" style="background:${t.priority==='High'?'#fee2e2':'#fef3c7'};color:${t.priority==='High'?'#ef4444':'#d97706'}">${t.priority||'N/A'}</span></td>
                <td><span class="badge" style="background:${col}20;color:${col}">${t.status}</span></td>
                <td>${t.is_overdue?'<span style="color:#ef4444;font-weight:700">⚠ Overdue</span>':'<span style="color:#10b981">On track</span>'}</td></tr>`;
        }).join('');
    }
}
async function loadAgentPerformance(){
    const p=await fetchJson('/api/agent/performance');if(!p)return;
    const grid=document.getElementById('agent-perf-stats');
    if(grid){
        grid.innerHTML=[
            {l:'Total Resolved',v:p.total_resolved,i:'✅',c:'#10b981'},
            {l:'Pending',v:p.total_pending,i:'⏳',c:'#f59e0b'},
            {l:'Avg Resolution',v:p.avg_resolution_hours+'h',i:'⏱️',c:'#3b82f6'},
            {l:'Satisfaction',v:p.customer_satisfaction+'%',i:'⭐',c:'#8b5cf6'}
        ].map(c=>`<div class="stat-card-admin"><div class="stat-icon-wrap" style="background:${c.c}15">${c.i}</div><div class="stat-number" style="color:${c.c}">${c.v}</div><div class="stat-label-sm">${c.l}</div></div>`).join('');
    }
    destroyChart('agent-perf-chart');
    const ctx=document.getElementById('agent-perf-chart');
    if(ctx){
        chartInstances['agent-perf-chart']=new Chart(ctx,{type:'doughnut',data:{labels:['Resolved','Pending'],datasets:[{data:[p.total_resolved,p.total_pending],backgroundColor:['#10b981','#f59e0b'],borderWidth:0}]},options:{responsive:true,maintainAspectRatio:false,cutout:'70%',plugins:{legend:{position:'bottom',labels:{color:'#64748b'}}}}});
    }
}
async function loadAgentKB(){
    const search=document.getElementById('agent-kb-search')?.value||'';
    const url=search?`/api/agent/kb-articles?search=${encodeURIComponent(search)}`:'/api/agent/kb-articles';
    const articles=await fetchJson(url);
    const list=document.getElementById('agent-kb-list');
    if(!list)return;
    if(!articles||articles.length===0){list.innerHTML='<div class="card" style="text-align:center;padding:3rem;color:var(--text-muted)">No articles found.</div>';return;}
    list.innerHTML=articles.map(a=>`<div class="card" style="margin-bottom:1rem">
        <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:0.5rem">
            <span style="font-weight:700">${a.title}</span>
            <span class="badge" style="background:#f1f5f9;color:#64748b">${a.category||'General'}</span>
        </div>
        <div style="color:var(--text-secondary);font-size:0.875rem;margin-bottom:0.5rem"><strong>Q:</strong> ${a.question}</div>
        <div style="color:var(--text-muted);font-size:0.85rem;line-height:1.6;white-space:pre-line">${a.answer}</div>
    </div>`).join('');
}
function applyTicketFilters(){loadTicketManagement();}
function clearTicketFilters(){
    document.getElementById('tm-search').value='';
    document.getElementById('tm-status').value='';
    document.getElementById('tm-priority').value='';
    loadTicketManagement();
}
async function exportCSV(){
    const res=await fetch('/api/export/tickets/csv',{headers:authHeaders()});
    if(!res.ok){showToast('Export failed','alert');return;}
    const blob=await res.blob();
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a');a.href=url;a.download='tickets_export.csv';a.click();URL.revokeObjectURL(url);
    showToast('CSV exported!');
}
function toggleTheme(){document.body.classList.toggle('dark-mode');}
