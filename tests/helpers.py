import uuid


def unique_email(prefix: str = "u") -> str:
    return f"{prefix}{uuid.uuid4().hex[:8]}@test.example"
