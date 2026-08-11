class FinancialDomainError(Exception):
    """Base exception for expected financial-domain failures."""


class FinancialAccessDeniedError(FinancialDomainError):
    pass


class ServiceRequestNotFoundError(FinancialDomainError):
    pass


class ServiceRequestNotCompletedError(FinancialDomainError):
    pass


class ServiceCostAlreadySettledError(FinancialDomainError):
    pass


class OpenBillingPeriodNotFoundError(FinancialDomainError):
    pass


class RequestingUnitRequiredError(FinancialDomainError):
    pass


class BuildingHasNoUnitsError(FinancialDomainError):
    pass


class InsufficientWalletBalanceError(FinancialDomainError):
    pass
