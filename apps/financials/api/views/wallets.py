"""Wallet API views."""

from ._legacy import (
    BuildingWalletCreditAPIView,
    BuildingWalletListAPIView,
    PersonalWalletAPIView,
)

__all__ = [
    "BuildingWalletCreditAPIView",
    "BuildingWalletListAPIView",
    "PersonalWalletAPIView",
]
