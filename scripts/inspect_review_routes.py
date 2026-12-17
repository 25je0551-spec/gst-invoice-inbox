
import inspect
import json
import fastapi

from app.main import app
from app.routers import review


print("FASTAPI VERSION:", fastapi.__version__)


# ==========================================
# 1. INSPECT REVIEW ROUTER DIRECTLY
# ==========================================

print("\n========== REVIEW ROUTER FUNCTIONS ==========\n")

for route in review.router.routes:

    print("PATH:", route.path) # type: ignore
    print("METHODS:", route.methods) # type: ignore

    if hasattr(route, "endpoint"):

        print("FUNCTION:", route.endpoint.__name__) # type: ignore

        print(
            "SIGNATURE:",
            inspect.signature(route.endpoint) # type: ignore
        )

    print("-" * 50)


# ==========================================
# 2. INSPECT GENERATED OPENAPI
# ==========================================

print("\n========== REVIEW OPENAPI PARAMETERS ==========\n")

schema = app.openapi()

for path, operations in schema["paths"].items():

    if path.startswith("/review/"):

        print("\nPATH:", path)

        for method, operation in operations.items():

            print("METHOD:", method.upper())

            print(
                "PARAMETERS:",
                json.dumps(
                    operation.get("parameters", []),
                    indent=2
                )
            )
