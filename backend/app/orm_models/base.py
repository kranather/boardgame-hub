from sqlalchemy.orm import DeclarativeBase
 
 
class Base(DeclarativeBase):
    """
    Shared base class for all SQLAlchemy ORM models.
    Every table model in orm_models/ must inherit from this.
    """
    pass