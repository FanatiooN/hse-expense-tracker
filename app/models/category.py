"""Категория дохода или расхода."""

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import CategoryKind, enum_column


class Category(Base):
    """Системная (user_id IS NULL) или пользовательская категория."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "name", "kind", name="uq_categories_user_name_kind"
        ),
        # для системных категорий user_id = NULL, поэтому уникальность —
        # отдельным индексом
        Index(
            "ix_categories_system_name_kind",
            "name",
            "kind",
            unique=True,
            postgresql_where=text("user_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[CategoryKind] = mapped_column(enum_column(CategoryKind))
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    @property
    def is_system(self) -> bool:
        return self.user_id is None
