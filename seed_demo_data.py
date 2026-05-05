"""
seed_demo_data.py
Creates realistic agents, users, and tickets for the presentation.
Run: python seed_demo_data.py
"""
import uuid, sys, os
from datetime import datetime, timedelta
import random

sys.path.insert(0, os.path.dirname(__file__))

from backend.database import SessionLocal, init_db
from backend.models import User, Ticket, StatusEnum, PriorityEnum, Notification
from backend.auth import get_password_hash

db = SessionLocal()
init_db()

# ── helpers ──────────────────────────────────────────────────────
def make_id(): return str(uuid.uuid4())
def days_ago(n): return datetime.utcnow() - timedelta(days=n)
def hours_ago(n): return datetime.utcnow() - timedelta(hours=n)

# ── 1. AGENTS ─────────────────────────────────────────────────────
AGENTS = [
    {"name": "Priya Sharma",    "email": "priya.sharma@support.com",    "dept": "IT Support",        "emp": "EMP001"},
    {"name": "Rahul Mehta",     "email": "rahul.mehta@support.com",     "dept": "Network & Infra",   "emp": "EMP002"},
    {"name": "Sneha Iyer",      "email": "sneha.iyer@support.com",      "dept": "Software & Apps",   "emp": "EMP003"},
    {"name": "Arjun Nair",      "email": "arjun.nair@support.com",      "dept": "Hardware Support",  "emp": "EMP004"},
    {"name": "Divya Reddy",     "email": "divya.reddy@support.com",     "dept": "Security & Access", "emp": "EMP005"},
    {"name": "Kiran Patel",     "email": "kiran.patel@support.com",     "dept": "IT Support",        "emp": "EMP006"},
]

agent_objs = []
for a in AGENTS:
    existing = db.query(User).filter(User.email == a["email"]).first()
    if existing:
        agent_objs.append(existing)
        print(f"  [skip] Agent already exists: {a['name']}")
        continue
    agent = User(
        id=make_id(), name=a["name"], email=a["email"],
        hashed_password=get_password_hash("agent123"),
        role="agent", employee_id=a["emp"], department=a["dept"], is_active=True
    )
    db.add(agent)
    agent_objs.append(agent)
    print(f"  [+] Agent: {a['name']}")

# ── 2. CUSTOMERS / USERS ──────────────────────────────────────────
USERS = [
    {"name": "Ananya Krishnan", "email": "ananya.k@company.com",   "emp": "USR001", "dept": "Finance"},
    {"name": "Rohan Gupta",     "email": "rohan.g@company.com",    "emp": "USR002", "dept": "Marketing"},
    {"name": "Meera Joshi",     "email": "meera.j@company.com",    "emp": "USR003", "dept": "HR"},
    {"name": "Vijay Bose",      "email": "vijay.b@company.com",    "emp": "USR004", "dept": "Operations"},
    {"name": "Lata Pillai",     "email": "lata.p@company.com",     "emp": "USR005", "dept": "Sales"},
    {"name": "Amit Singh",      "email": "amit.s@company.com",     "emp": "USR006", "dept": "Engineering"},
    {"name": "Pooja Das",       "email": "pooja.d@company.com",    "emp": "USR007", "dept": "Legal"},
]

user_objs = []
for u in USERS:
    existing = db.query(User).filter(User.email == u["email"]).first()
    if existing:
        user_objs.append(existing)
        continue
    usr = User(
        id=make_id(), name=u["name"], email=u["email"],
        hashed_password=get_password_hash("user123"),
        role="user", employee_id=u["emp"], department=u["dept"], is_active=True
    )
    db.add(usr)
    user_objs.append(usr)
    print(f"  [+] User: {u['name']}")

db.commit()

# refresh to get IDs
for i, a in enumerate(agent_objs):
    db.refresh(a)
for i, u in enumerate(user_objs):
    db.refresh(u)

# ── 3. TICKETS ────────────────────────────────────────────────────
TICKET_DATA = [
    # (title, description, category, priority, status, urgency, ai_response, submitter_idx, agent_idx, created_hours_ago)
    (
        "Cannot access VPN from home",
        "Getting 'authentication failed' when connecting to company VPN using Cisco AnyConnect. Started after password reset yesterday. Tried reinstalling but same error.",
        "Network & VPN", PriorityEnum.HIGH, StatusEnum.ESCALATED, 0.88,
        "VPN auth failures post-password-reset typically require token re-sync. Please ensure your AD password has propagated (allow 15 min) then re-enter credentials. If persists, IT will re-provision your VPN certificate.",
        0, 1, 3
    ),
    (
        "Outlook not syncing emails since morning",
        "My Outlook 365 stopped syncing around 9 AM. I can see emails via webmail but the desktop app shows 'Disconnected'. Tried restarting the app multiple times.",
        "Software & Applications", PriorityEnum.MEDIUM, StatusEnum.PROCESSING, 0.55,
        "This is likely an Outlook cached mode issue. Try: File → Account Settings → Account Settings → Repair. If that fails, delete the OST file and let Outlook rebuild. Estimated 20 min rebuild time.",
        1, 2, 6
    ),
    (
        "Laptop screen flickering after Windows update",
        "Display started flickering intermittently after KB5034441 update installed last night. Happens every few minutes, worse on battery. External monitor works fine.",
        "Hardware", PriorityEnum.MEDIUM, StatusEnum.PROCESSING, 0.62,
        "Known issue with KB5034441 on certain Intel display drivers. Rollback steps: Device Manager → Display Adapters → Update Driver → Browse → Let me pick → Previous driver version.",
        2, 3, 8
    ),
    (
        "Access denied to shared drive Q:",
        "Getting 'You do not have permission to access this resource' when trying to open Q: drive mapped to Finance shared folder. Was working until yesterday.",
        "Access & Permissions", PriorityEnum.HIGH, StatusEnum.ESCALATED, 0.81,
        "Permissions issue detected on the Finance OU. Your account may have been removed from the FinanceShare security group. Escalating to IT Admin to restore group membership.",
        3, 4, 12
    ),
    (
        "Printer in Room 204 offline",
        "The HP LaserJet Pro in conference room 204 shows as offline for everyone on Floor 2. Last print job was at 2 PM yesterday. Print spooler restart didn't help.",
        "Hardware", PriorityEnum.LOW, StatusEnum.RESOLVED, 0.30,
        "Printer IP lease expired causing offline status. Print server config updated, printer back online. Users can now print directly to ROOM204-HP-LJ. Issue resolved.",
        4, 0, 24
    ),
    (
        "Teams video calls dropping every 10 minutes",
        "During video meetings in Microsoft Teams, calls drop exactly after 10 minutes. Audio-only calls work fine. Issue affects the entire Finance department (8 people).",
        "Network & VPN", PriorityEnum.HIGH, StatusEnum.ESCALATED, 0.92,
        "Session timeout at 10 min threshold suggests firewall UDP timeout rule. Network team has been alerted to extend UDP session timeout on the perimeter firewall. Temporary fix: switch to Teams web app.",
        5, 1, 2
    ),
    (
        "Password reset link not arriving in email",
        "Requested password reset 3 times but email never arrives. Checked spam folder. Email address is definitely correct. Need urgent access for client presentation tomorrow.",
        "Access & Permissions", PriorityEnum.HIGH, StatusEnum.PROCESSING, 0.78,
        "Password reset emails may be blocked by your email provider's spam filters. IT will manually reset your password and communicate via alternate contact. Please call ext. 4455.",
        6, 4, 5
    ),
    (
        "Slow internet on Floor 3 - all day",
        "Internet speed on Floor 3 has been extremely slow (under 1 Mbps) since 9 AM. Speed test shows normal on Floor 1 and 2. Affects all 15 users on the floor.",
        "Network & VPN", PriorityEnum.HIGH, StatusEnum.PROCESSING, 0.85,
        "Bandwidth analysis shows the Floor 3 switch port is saturated. A rogue device is broadcasting at high rate. Network team is isolating and will restore normal speeds within 30 minutes.",
        0, 1, 7
    ),
    (
        "Software license expired - AutoCAD",
        "AutoCAD 2024 showing 'Your license has expired' since this morning. I have a project deadline tomorrow. The license was renewed last month per the IT asset list.",
        "Software & Applications", PriorityEnum.HIGH, StatusEnum.RESOLVED, 0.70,
        "License server sync issue resolved. AutoCAD license pool refreshed and your seat has been re-activated. Please restart AutoCAD and sign in with your organizational account. All good!",
        5, 2, 18
    ),
    (
        "New laptop setup request - Onboarding",
        "New employee Priyanka Nair (joining May 8) needs laptop setup with: Windows 11, MS Office 365, AutoCAD 2024, VPN client, and access to Q: and S: drives.",
        "Hardware", PriorityEnum.MEDIUM, StatusEnum.PROCESSING, 0.45,
        "Onboarding setup ticket created. Laptop Dell XPS 15 (Asset #DL-2847) assigned. OS and standard software installation scheduled for May 7. VPN and drive access will be provisioned post-AD account creation.",
        4, 3, 30
    ),
    (
        "Excel crashing when opening large files",
        "Excel 365 crashes without error when opening files larger than 50MB. Happens on any such file. Smaller files open fine. RAM shows 8GB free. OS: Windows 11.",
        "Software & Applications", PriorityEnum.MEDIUM, StatusEnum.RESOLVED, 0.40,
        "Excel Protected View conflict with network-mapped drives identified. Fix: File → Options → Trust Center → Protected View → uncheck 'Enable Protected View for files originating from the internet'. Issue resolved.",
        1, 2, 48
    ),
    (
        "MFA prompting every login despite 'Remember me'",
        "Multi-factor authentication is prompting for code every single login even though I click 'Don't ask again for 30 days'. Happens on Chrome and Edge both.",
        "Access & Permissions", PriorityEnum.MEDIUM, StatusEnum.RESOLVED, 0.35,
        "Browser clearing cookies/session tokens on close is resetting the MFA trust. Configure browser: Settings → Privacy → Don't clear cookies on exit. Also re-register device in MFA portal. Should persist after these changes.",
        2, 4, 36
    ),
    (
        "Keyboard and mouse not working on docking station",
        "After connecting the Dell WD19 docking station, the USB keyboard and mouse don't respond. Works fine when plugged directly into the laptop. Dock charges the laptop fine.",
        "Hardware", PriorityEnum.LOW, StatusEnum.RESOLVED, 0.25,
        "Dock firmware update required. Download Dell Dock Firmware Updater v1.16.01 from IT portal. After update, USB hub will function correctly. Takes 10 minutes. Do not disconnect during update.",
        3, 3, 72
    ),
    (
        "Unable to install approved software from Software Center",
        "Software Center shows Zoom and 7-Zip as available but installation fails with Error 0x87D00607. Tried on two devices. Admin permissions confirmed.",
        "Software & Applications", PriorityEnum.MEDIUM, StatusEnum.ESCALATED, 0.58,
        "SCCM distribution point sync issue affecting your device collection. Escalated to SCCM team. Temporary fix: IT will push install directly. Expected resolution within 2 hours.",
        6, 2, 4
    ),
    (
        "CCTV access portal login broken",
        "The security CCTV web portal gives 'ERR_SSL_PROTOCOL_ERROR' on all browsers. The SSL certificate may have expired. Physical security team needs access urgently.",
        "Security", PriorityEnum.HIGH, StatusEnum.RESOLVED, 0.88,
        "SSL certificate on the CCTV server expired at midnight. Certificate renewed and service restarted. Portal accessible at https://cctv.internal. All historical footage intact.",
        4, 4, 15
    ),
    (
        "Meeting room booking system not loading",
        "The room booking web app (rooms.company.com) just shows a blank page. Affects all staff. Important for scheduling today's board meeting room.",
        "Software & Applications", PriorityEnum.MEDIUM, StatusEnum.RESOLVED, 0.60,
        "IIS application pool crash on booking server resolved. Site is back online. All existing reservations preserved. Apologies for disruption — root cause: memory leak in scheduler service (patch deployed).",
        5, 2, 9
    ),
    (
        "Data backup failed - 3 consecutive days",
        "Automated backup reports show failure for the past 3 nights. Backup log: 'Destination unreachable'. Backup NAS should be on the same subnet. Critical data at risk.",
        "Network & VPN", PriorityEnum.HIGH, StatusEnum.ESCALATED, 0.95,
        "Backup NAS IP conflict detected — another device grabbed the static IP during a subnet reconfiguration. NAS reassigned to 192.168.10.250 (reserved). Backup manually triggered and running. Historical backups intact.",
        0, 1, 50
    ),
    (
        "Cannot print to any network printer",
        "None of the network printers are showing for me after IT migrated the print server. Other colleagues can print fine. My PC seems stuck on old print server.",
        "Hardware", PriorityEnum.LOW, StatusEnum.PROCESSING, 0.30,
        "Your machine needs to be pointed to the new print server (PRTSVR02). Run: Start → Run → \\\\PRTSVR02 and install your floor's printer. Or IT can push the config remotely if needed.",
        1, 0, 20
    ),
    (
        "Suspicious login alert - account may be compromised",
        "Received Microsoft security alert about login from IP 185.220.101.x (Russia) at 3 AM. I did not log in. Concerned my account is compromised. Please help urgently.",
        "Security", PriorityEnum.HIGH, StatusEnum.RESOLVED, 0.97,
        "Account compromised confirmed from login telemetry. Immediate actions taken: (1) Password force-reset, (2) All active sessions revoked, (3) MFA re-enforced, (4) Account flagged for 7-day monitoring. Your data is safe — no exfiltration detected.",
        2, 4, 11
    ),
    (
        "Monitor not detected after moving to new desk",
        "After moving to a new workstation area, my second monitor shows 'No Signal'. Cable is connected. Works on a colleague's laptop. Tried different ports.",
        "Hardware", PriorityEnum.LOW, StatusEnum.RESOLVED, 0.20,
        "DisplayPort cable at new desk is damaged (visible pin bend). Replacement cable dispatched from IT stores. Please collect from IT helpdesk counter. Issue should resolve immediately after swap.",
        3, 3, 60
    ),
]

print(f"\n[*] Seeding {len(TICKET_DATA)} tickets...")

for i, td in enumerate(TICKET_DATA):
    title, desc, cat, priority, status, urgency, ai_resp, u_idx, a_idx, hrs = td
    
    agent  = agent_objs[a_idx % len(agent_objs)]
    user   = user_objs[u_idx % len(user_objs)]
    tid    = make_id()
    created = hours_ago(hrs)
    updated = created + timedelta(hours=random.randint(1, max(2, hrs//2)))
    resolved_at = updated if status == StatusEnum.RESOLVED else None
    
    ticket = Ticket(
        id=tid,
        title=title,
        description=desc,
        submitter_name=user.name,
        submitter_email=user.email,
        user_id=user.id,
        assigned_to_id=agent.id,
        assigned_agent_name=agent.name,
        category=cat,
        priority=priority,
        status=status,
        ai_response=ai_resp,
        department=agent.department,
        urgency_score=urgency,
        sentiment_score=round(random.uniform(0.3, 0.9), 2),
        sentiment_label="neutral" if urgency < 0.6 else ("frustrated" if urgency < 0.85 else "angry"),
        created_at=created,
        updated_at=updated,
        resolved_at=resolved_at,
        resolution_minutes=(updated - created).seconds // 60 if resolved_at else None,
    )
    db.add(ticket)
    print(f"  [+] Ticket {i+1:02d}: {title[:55]}... [{status.value}]")

db.commit()
print("\n✅ Demo data seeded successfully!")
print(f"   • {len(agent_objs)} agents  (password: agent123)")
print(f"   • {len(user_objs)} users   (password: user123)")
print(f"   • {len(TICKET_DATA)} tickets across all statuses")
print("\nAgent logins:")
for a in AGENTS:
    print(f"   {a['email']} / agent123")
print("\nUser logins:")
for u in USERS[:3]:
    print(f"   {u['email']} / user123")
db.close()
