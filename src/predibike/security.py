"""Authentification commune aux API (OAuth2 password flow + JWT, mots de passe bcrypt)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from predibike import config
from predibike.database.models import Utilisateur

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def authenticate(db: Session, email: str, password: str) -> Utilisateur | None:
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == email.lower().strip()))
    if user and verify_password(password, user.mot_de_passe_hash):
        user.dernier_acces = datetime.now(UTC).replace(tzinfo=None)
        db.commit()
        return user
    return None


def create_access_token(user: Utilisateur) -> str:
    payload = {
        "sub": str(user.id_utilisateur),
        "role": user.role,
        "exp": datetime.now(UTC) + timedelta(minutes=config.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_token(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        return jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def bootstrap_admin() -> None:
    """Au démarrage d'une API : garantit l'existence du compte admin (sans bloquer si la base est vide)."""
    from predibike.database.session import get_session_factory

    try:
        with get_session_factory()() as db:
            ensure_admin(db)
    except Exception as exc:  # base pas encore initialisée : l'ETL créera le compte
        from predibike.logging_config import get_logger

        get_logger("predibike.security").warning(f"Compte admin non initialisé : {exc.__class__.__name__}")


def ensure_admin(db: Session) -> None:
    """Crée le compte administrateur initial s'il n'existe pas (mot de passe issu du .env)."""
    email = config.ADMIN_EMAIL.lower()
    if not db.scalar(select(Utilisateur).where(Utilisateur.email == email)):
        db.add(Utilisateur(email=email, mot_de_passe_hash=hash_password(config.ADMIN_PASSWORD),
                           role="admin", collectivite="Région", consentement_rgpd=True))
        db.commit()
