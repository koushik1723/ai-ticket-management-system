import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Get the database URL from the environment
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./tickets.db")

# Create SQLAlchemy engine
engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)

# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Get the Base imported from models
from backend.models import Base, User

def init_db():
    """Create all tables defined in Base.metadata"""
    Base.metadata.create_all(bind=engine)

def seed_admin(db):
    try:
        from backend.auth import get_password_hash

        admin = db.query(User).filter(User.email == "admin@system.com").first()
        if not admin:
            db_admin = User(
                name="System Admin",
                email="admin@system.com",
                hashed_password=get_password_hash("Admin1234"),
                role="admin"
            )
            db.add(db_admin)
            db.commit()
            print("Admin seeded")
        else:
            print("Admin already exists")

        agent = db.query(User).filter(User.email == "agent@system.com").first()
        if not agent:
            db_agent = User(
                name="Standard Agent",
                email="agent@system.com",
                hashed_password=get_password_hash("Agent1234"),
                role="agent"
            )
            db.add(db_agent)
            db.commit()
            print("Agent seeded")
        else:
            print("Agent already exists")
    except Exception as e:
        print("Error seeding admin:", e)

def get_db():
    """Generator function for FastAPI dependency injection"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully")
