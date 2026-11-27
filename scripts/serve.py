"""Cloud entrypoint: validate shared configuration and optionally seed a reviewer."""

import os


def main():
    from core.settings import secret

    secret()
    if os.getenv("GIGBID_ENV") == "production":
        for name in ("DATABASE_URL", "CHECKPOINT_DATABASE_URL", "REDIS_URL", "OAUTH_ENCRYPTION_KEY"):
            if not os.getenv(name):
                raise RuntimeError(f"{name} is required for the production web service")
        from cryptography.fernet import Fernet

        Fernet(os.environ["OAUTH_ENCRYPTION_KEY"].encode())
    email = os.getenv("REVIEWER_EMAIL")
    password = os.getenv("REVIEWER_PASSWORD")
    if email or password:
        if not email or not password or len(password) < 12:
            raise RuntimeError("Set REVIEWER_EMAIL and a REVIEWER_PASSWORD of at least 12 characters")
        from core import db
        from apps.api.auth.users import identity, register

        if not db.get("authentication", "user", identity(email)):
            register(email, password)
        print("Reviewer account provisioned; credentials are not logged.", flush=True)
    import uvicorn

    uvicorn.run("apps.api.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), access_log=False)


if __name__ == "__main__":
    main()
