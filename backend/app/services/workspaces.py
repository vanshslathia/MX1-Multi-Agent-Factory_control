"""Resolve the authenticated account to its factory, simulator and replay storage."""
from hashlib import sha256
from pathlib import Path
from threading import Lock

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.database.session import Base, engine
from app.models.db_models import User
from app.services.auth_service import get_current_user
from app.services.data_loader import seed_initial_database
from app.services.simulation_manager import SimulationManager, sim_manager

_clients: dict[Path, SimulationManager] = {}
_lock = Lock()


def get_plant(user: User = Depends(get_current_user)) -> SimulationManager:
    if user.role != "client" or user.email == "client@mx1-factory.local":
        return sim_manager

    # The local SQLite demo uses one server worker. Derive the directory from the
    # authenticated database row only. Include creation time to avoid reused IDs.
    root = Path(engine.url.database).resolve()
    key = sha256(f"{user.id}/{user.created_at.isoformat()}".encode()).hexdigest()[:24]
    directory = root.parent / (root.name + ".clients") / key
    with _lock:
        if directory not in _clients:
            directory.mkdir(parents=True, exist_ok=True)
            url = engine.url.set(database=str(directory / "plant.db"))
            plant_engine = create_engine(url, poolclass=NullPool,
                                         connect_args={"check_same_thread": False})
            Base.metadata.create_all(plant_engine)
            sessions = sessionmaker(bind=plant_engine, autoflush=False)
            with sessions() as db:
                seed_initial_database(db, demo=False)
            _clients[directory] = SimulationManager(sessions, workspace=directory)
        return _clients[directory]


def get_plant_db(plant: SimulationManager = Depends(get_plant)):
    with plant.sessions() as db:
        yield db
