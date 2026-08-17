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


class NextBillingPeriodNotFoundError(FinancialDomainError):
    pass


class RequestingUnitRequiredError(FinancialDomainError):
    pass


class BuildingHasNoUnitsError(FinancialDomainError):
    pass


class InsufficientWalletBalanceError(FinancialDomainError):
    pass


class BillingPeriodOverlapError(FinancialDomainError):
    pass


class BillingPeriodAlreadyExistsError(FinancialDomainError):
    pass


class InvalidBillingPeriodDatesError(FinancialDomainError):
    pass


class WalletCreditAmountError(FinancialDomainError):
    pass


class UnitChargeNotFoundError(FinancialDomainError):
    pass


class UnitChargeAccessDeniedError(FinancialDomainError):
    pass


class UnitChargeAlreadyPaidError(FinancialDomainError):
    pass


class PersonalWalletInsufficientBalanceError(FinancialDomainError):
    pass
