# NETMIND Backend Structure

- .env: Environment variables
- requirements.txt: Python dependencies
- netmind.service: systemd unit file
- src/
    - main.py: FastAPI entrypoint
    - db.py: Async SQLAlchemy setup
    - db_init.py: DB schema init
    - models/
        - models.py: ORM models
