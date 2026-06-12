from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine("sqlite:///./identity.db")
SessionLocal = sessionmaker(bind=engine)
