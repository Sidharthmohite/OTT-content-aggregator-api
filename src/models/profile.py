from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    false,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from src.core.database import Base


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(80), nullable=False)
    is_kids_profile = Column(Boolean, nullable=False, default=False, server_default=false())
    max_age = Column(Integer, nullable=False, default=18, server_default="18")
    is_default = Column(Boolean, nullable=False, default=False, server_default=false())
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user = relationship("User", back_populates="profiles")

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_profiles_user_name"),
        CheckConstraint("max_age IN (0, 7, 13, 16, 18)", name="ck_profiles_max_age"),
        CheckConstraint(
            "is_kids_profile = false OR max_age <= 13",
            name="ck_kids_profile_max_age",
        ),
    )
