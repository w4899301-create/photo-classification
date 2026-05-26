from jose import JWTError, jwt
from pydantic import BaseModel

from app.config import settings


class TokenUser(BaseModel):
    user_id: int
    email: str
    is_admin: bool


def decode_token(token: str) -> TokenUser | None:
    try:
        data = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        return TokenUser(
            user_id=int(data["user_id"]),
            email=data["sub"],
            is_admin=bool(data.get("is_admin", False)),
        )
    except (JWTError, KeyError, ValueError):
        return None
