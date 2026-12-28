"""Domain enumerations and explicit UNKNOWN sentinel."""

from enum import StrEnum

UNKNOWN_VALUE = "UNKNOWN"


class ConfidenceLevel(StrEnum):
    """Provenance confidence classification."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    USER_SUPPLIED = "user_supplied"


class RegulatoryRegion(StrEnum):
    """Supported cosmetic regulatory jurisdictions."""

    EU = "EU"
    US_FDA = "US_FDA"
    INDIA_CDSCO_BIS = "INDIA_CDSCO_BIS"


class RegulatoryStatus(StrEnum):
    """Ingredient regulatory status in a jurisdiction."""

    ALLOWED = "allowed"
    RESTRICTED = "restricted"
    BANNED = "banned"
    ALLERGEN_DECLARATION = "allergen_declaration"
    UNKNOWN = "UNKNOWN"


class FunctionalRole(StrEnum):
    """Cosmetic ingredient functional roles."""

    EMULSIFIER = "emulsifier"
    EMOLLIENT = "emollient"
    HUMECTANT = "humectant"
    THICKENER = "thickener"
    ACTIVE = "active"
    PRESERVATIVE = "preservative"
    CHELATOR = "chelator"
    PH_ADJUSTER = "ph_adjuster"
    ANTIOXIDANT = "antioxidant"
    FRAGRANCE = "fragrance"
    SOLVENT = "solvent"
    OTHER = "other"


class ProductType(StrEnum):
    """Supported personal-care product categories."""

    CREAM = "cream"
    LOTION = "lotion"
    SERUM = "serum"
    GEL = "gel"
    SUNSCREEN = "sunscreen"
    CLEANSER = "cleanser"
    SHAMPOO = "shampoo"
    LIP_BALM = "lip_balm"
    OTHER = "other"


class IonicCharge(StrEnum):
    """Ionic character for compatibility checks."""

    ANIONIC = "anionic"
    CATIONIC = "cationic"
    NONIONIC = "nonionic"
    AMPHOTERIC = "amphoteric"
    UNKNOWN = "UNKNOWN"
