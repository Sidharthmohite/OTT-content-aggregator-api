from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.core.database import Base
from src.models.associations import title_genres, title_platforms


class Title(Base):
    __tablename__ = "titles"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    content_type = Column(String(20), nullable=False)
    release_year = Column(Integer, nullable=False)
    language = Column(String(100), nullable=False)
    duration_minutes = Column(Integer, nullable=True)
    number_of_seasons = Column(Integer, nullable=True)
    minimum_age = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    genres = relationship(
        "Genre",
        secondary=title_genres,
        back_populates="titles",
    )
    platforms = relationship(
        "Platform",
        secondary=title_platforms,
        back_populates="titles",
    )

    __table_args__ = (
        CheckConstraint(
            "minimum_age IN (0, 7, 13, 16, 18)",
            name="ck_titles_minimum_age",
        ),
        CheckConstraint(
            "content_type IN ('movie', 'web_series')",
            name="check_content_type",
        ),
        UniqueConstraint(
            "title",
            "content_type",
            "release_year",
            "language",
            name="uq_titles_identity",
        ),
    )
