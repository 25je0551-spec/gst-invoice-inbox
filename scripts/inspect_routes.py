
import inspect

from app.main import app


print("\n========== REGISTERED FASTAPI ROUTES ==========\n")

for route in app.routes:

    path = getattr(route, "path", None)
    methods = getattr(route, "methods", None)
    endpoint = getattr(route, "endpoint", None)

    print("Route type:", type(route).__name__)
    print("Path:", path)
    print("Methods:", methods)

    if endpoint:

        print("Function:", endpoint.__name__)
        print("Module:", endpoint.__module__)
        print("Signature:", inspect.signature(endpoint))

    print("-" * 60)


print("\n========== REVIEW ROUTES ==========\n")

for route in app.routes:

    path = getattr(route, "path", "")

    if path and "/review/" in path:

        print(path, getattr(route, "methods", None))
