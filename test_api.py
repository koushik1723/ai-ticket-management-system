import requests
r = requests.post('http://localhost:8000/api/auth/login', json={'email':'admin@admin.com','password':'admin123'})
d = r.json()
t = d['access_token']
h = {'Authorization': f'Bearer {t}'}

print('=== USERS ===')
u = requests.get('http://localhost:8000/api/admin/users', headers=h)
print(f'Count: {len(u.json())}')
for x in u.json()[:3]:
    print(f"  {x['name']} - {x['email']} - tickets:{x['ticket_count']}")

print('=== AGENTS ===')
a = requests.get('http://localhost:8000/api/admin/agents', headers=h)
print(f'Count: {len(a.json())}')
for x in a.json()[:3]:
    print(f"  {x['name']} - {x['department']} - open:{x['open_count']} resolved:{x['resolved_count']}")

print('=== KB ARTICLES ===')
k = requests.get('http://localhost:8000/api/kb/articles', headers=h)
print(f'Count: {len(k.json())}')

print('=== DASHBOARD ===')
ds = requests.get('http://localhost:8000/api/admin/dashboard-stats', headers=h)
print(ds.json())

print('=== ALERTS ===')
al = requests.get('http://localhost:8000/api/admin/alerts', headers=h)
alerts = al.json()['alerts']
print(f'Alert count: {len(alerts)}')

print('=== ANALYTICS ===')
cat = requests.get('http://localhost:8000/api/analytics/categories', headers=h)
print(f'Categories: {len(cat.json())}')
