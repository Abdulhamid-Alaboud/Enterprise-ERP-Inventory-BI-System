"""Centralized configuration for the Enterprise ERP Inventory & Operations BI System."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Dict, List


BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
CLEAN_DATA_DIR: Path = DATA_DIR / "clean"
QUALITY_DATA_DIR: Path = DATA_DIR / "quality"
EXPORTS_DIR: Path = DATA_DIR / "exports"
SQL_DIR: Path = BASE_DIR / "sql"
LOGS_DIR: Path = BASE_DIR / "logs"


@dataclass(frozen=True)
class PlantConfig:
    """Represents an Eastern Province ERP plant/warehouse."""

    plant_code: str
    plant_name: str
    city: str
    region: str = "Eastern Province"
    plant_type: str = "Distribution Center"


EASTERN_PROVINCE_PLANTS: List[PlantConfig] = [
    PlantConfig("WH-DMM-01", "Dammam Central Hub", "Dammam", plant_type="Central Warehouse"),
    PlantConfig("WH-JUB-02", "Jubail Industrial Depot", "Jubail", plant_type="Industrial Plant"),
    PlantConfig("WH-KHB-03", "Al Khobar Commercial Store", "Al Khobar", plant_type="Distribution Center"),
    PlantConfig("WH-DHA-04", "Dhahran Tech & MRO Center", "Dhahran", plant_type="MRO & IT Hub"),
]

MATERIAL_CATEGORIES: Dict[str, Dict[str, float]] = {
    "MRO Spare Parts": {"min_cost": 85.0, "max_cost": 4500.0},
    "IT & Networking Hardware": {"min_cost": 150.0, "max_cost": 12000.0},
    "Safety & PPE": {"min_cost": 25.0, "max_cost": 950.0},
    "Electrical & Instrumentation": {"min_cost": 110.0, "max_cost": 6800.0},
    "Packaging & Consumables": {"min_cost": 15.0, "max_cost": 420.0},
}

SLA_PRIORITY_HOURS: Dict[str, int] = {
    "Critical": 4,
    "High": 12,
    "Medium": 24,
    "Low": 48,
}


@dataclass(frozen=True)
class DatabaseConfig:
    """SQL Server 2022 connection configuration."""

    server: str = field(default_factory=lambda: os.getenv("ERP_SQL_SERVER", "localhost"))
    database: str = field(default_factory=lambda: os.getenv("ERP_SQL_DATABASE", "EnterpriseERP_BI"))
    driver: str = field(default_factory=lambda: os.getenv("ERP_SQL_DRIVER", "ODBC Driver 17 for SQL Server"))
    trusted_connection: str = field(default_factory=lambda: os.getenv("ERP_SQL_TRUSTED", "yes"))

    def odbc_connection_string(self, database_override: str | None = None) -> str:
        """Build a pyodbc-compatible connection string."""
        target_db = database_override or self.database
        return (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server};"
            f"DATABASE={target_db};"
            f"Trusted_Connection={self.trusted_connection};"
            "TrustServerCertificate=yes;"
        )


def ensure_directories() -> None:
    """Create all required project data and log directories."""
    for directory in (
        RAW_DATA_DIR,
        CLEAN_DATA_DIR,
        QUALITY_DATA_DIR,
        EXPORTS_DIR,
        LOGS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
