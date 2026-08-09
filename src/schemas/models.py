from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


# =========================================================
# SOURCE
# =========================================================

class Source(BaseModel):
    name: str
    url: str


# =========================================================
# STARTUP
# =========================================================

class StartupData(BaseModel):
    entityName: str
    employeeCount: Optional[int] = None


class StartupEntity(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True
    )

    schemaVersion: str = "1.0"
    recordType: str = "STARTUP"
    source: Source
    content: StartupData
    collectedAt: datetime


# =========================================================
# PRODUCT
# =========================================================

class PricingModel(str, Enum):
    FREE = "FREE"
    FREEMIUM = "FREEMIUM"
    PAID = "PAID"
    ENTERPRISE = "ENTERPRISE"


class ProductData(BaseModel):
    productName: str
    startupName: str
    pricingModel: PricingModel


class ProductEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "PRODUCT"
    source: Source
    content: ProductData
    collectedAt: datetime


# =========================================================
# RESEARCH PAPER
# =========================================================

class ResearchPaperData(BaseModel):
    title: str
    authors: List[str]
    paper_url: str
    github_url: Optional[str] = None
    github_stars: Optional[int] = None
    published_date: datetime


class ResearchPaperEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "RESEARCH_PAPER"
    content: ResearchPaperData


# =========================================================
# JOB
# =========================================================

class JobData(BaseModel):
    company: str
    title: str
    date: datetime
    is_remote: bool
    role_family: str
    url: str
    source: str = "Unknown"


class JobEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "JOB"
    content: JobData


# =========================================================
# NEWS
# =========================================================

class NewsData(BaseModel):
    title: str
    source: str
    url: str
    published_at: datetime


class NewsEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "NEWS"
    content: NewsData