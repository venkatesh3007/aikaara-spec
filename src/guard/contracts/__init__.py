"""Guard contract definitions."""
from .base import Contract, Rule, RuleResult
from .infrastructure import INFRASTRUCTURE_CONTRACTS
from .database import DATABASE_CONTRACTS
from .filesystem import FILESYSTEM_CONTRACTS
from .deployment import DEPLOYMENT_CONTRACTS
from .secrets import SECRETS_CONTRACTS

ALL_CONTRACTS = (
    INFRASTRUCTURE_CONTRACTS +
    DATABASE_CONTRACTS +
    FILESYSTEM_CONTRACTS +
    DEPLOYMENT_CONTRACTS +
    SECRETS_CONTRACTS
)
