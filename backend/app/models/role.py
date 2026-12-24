from enum import StrEnum

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RoleName(StrEnum):
    """Perfis de acesso. As linhas correspondentes são criadas por migration."""

    CUSTOMER = "customer"
    TECHNICIAN = "technician"
    ADMIN = "admin"


# Perfis que atendem chamados.
STAFF_ROLES = (RoleName.TECHNICIAN, RoleName.ADMIN)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )