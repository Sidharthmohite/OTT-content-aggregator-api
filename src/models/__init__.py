from src.models.title import Title
from src.models.genre import Genre
from src.models.platform import Platform
from src.models.user import User
from src.models.movie import Movie  # legacy table retained for migration safety
from src.models.web_series import WebSeries  # legacy table retained for migration safety
from src.models.profile import Profile

__all__ = [
    "Title",
    "Genre",
    "Platform",
    "User",
    "Movie",
    "WebSeries",
    "Profile",
]
