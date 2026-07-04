"""First-run admin initialization."""

import logging
import os
import secrets
import string
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User

logger = logging.getLogger(__name__)
settings = get_settings()

ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*"


def _generate_password(length: int = 20) -> str:
    """Generate a strong random password."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


async def init_admin_if_needed() -> None:
    """If no admin exists, create one with a random password."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).limit(1))
        existing = result.scalar_one_or_none()
        if existing is not None:
            logger.info("Admin user already exists, skipping initialization.")
            return

        password = _generate_password()
        admin = User(
            username="admin",
            password_hash=hash_password(password),
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)

        # Write to data/INITIAL_PASSWORD (mode 0600)
        data_dir = Path(settings.data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        # Tighten the directory itself
        try:
            os.chmod(data_dir, 0o700)
        except OSError:
            pass  # Windows may not support chmod fully

        pw_file = data_dir / "INITIAL_PASSWORD"
        pw_file.write_text(
            f"username: admin\npassword: {password}\n"
            f"generated_at: {admin.created_at.isoformat()}\n",
            encoding="utf-8",
        )
        try:
            os.chmod(pw_file, 0o600)
        except OSError:
            pass

        logger.warning("=" * 60)
        logger.warning("Initial admin account created.")
        logger.warning("  username: admin")
        logger.warning("  password: %s", password)
        logger.warning("  saved to: %s", pw_file)
        logger.warning("Please change the password after first login!")
        logger.warning("=" * 60)
        print(f"\n*** Initial admin password: {password} ***\n", flush=True)