from backend.main import app

print("Checking for work-updates routes in the app...")
routes = []
for route in app.routes:
    if hasattr(route, 'path'):
        if 'work-updates' in route.path:
            routes.append(route.path)

if routes:
    print(f"Found {len(routes)} work-updates routes:")
    for path in routes:
        print(f"  - {path}")
else:
    print("No work-updates routes found!")
    print("\nAll routes in app:")
    for route in app.routes:
        if hasattr(route, 'path'):
            print(f"  {route.path}")
