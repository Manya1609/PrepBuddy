# SQLModel is now the base for all models.
# This module is kept for backward compatibility with any imports of Base.
from sqlmodel import SQLModel

Base = SQLModel
