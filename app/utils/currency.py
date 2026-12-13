from PySide6.QtCore import QSettings
from app.core.config import settings

class CurrencyManager:
    def __init__(self):
        self._qsettings = QSettings(settings.APP_NAME, "Settings")
        self.currency = "USD"
        # Initial default exchange rate, but load from settings if exists
        try:
            val = self._qsettings.value("exchange_rate", 36.62)
            self.exchange_rate = float(val)
        except (TypeError, ValueError):
            self.exchange_rate = 36.62

    def set_currency(self, currency: str):
        if currency in ["USD", "NIO"]:
            self.currency = currency

    def update_exchange_rate(self, new_rate: float):
        self.exchange_rate = new_rate
        self._qsettings.setValue("exchange_rate", new_rate)

    def get_symbol(self) -> str:
        return "$" if self.currency == "USD" else "C$"

    def convert_to_current(self, amount: float, from_currency: str) -> float:
        """Converts an amount from a specific currency to the currently selected global currency."""
        if from_currency == self.currency:
            return amount
        
        # Normalize to USD first
        usd_amount = amount
        safe_rate = max(0.0001, self.exchange_rate)
        if from_currency == "NIO":
            usd_amount = amount / safe_rate
        
        # Convert from USD to current
        if self.currency == "NIO":
            return usd_amount * self.exchange_rate
        return usd_amount

    def format_amount(self, amount: float, from_currency: str) -> str:
        """Formats an amount in its original currency into the currently selected global currency string."""
        converted = self.convert_to_current(amount, from_currency)
        symbol = self.get_symbol()
        return f"{symbol}{converted:,.2f}"

    def format_in(self, amount: float, currency: str) -> str:
        """Formats an amount directly in the specified currency (NO conversion)."""
        symbol = "$" if currency == "USD" else "C$"
        return f"{symbol}{amount:,.2f}"

    def convert_between(self, amount: float, from_currency: str, to_currency: str) -> float:
        """Convert amount from one explicit currency to another."""
        if from_currency == to_currency:
            return amount
        safe_rate = max(0.0001, self.exchange_rate)
        if from_currency == "USD" and to_currency == "NIO":
            return amount * safe_rate
        elif from_currency == "NIO" and to_currency == "USD":
            return amount / safe_rate
        return amount

    def symbol_for(self, currency: str) -> str:
        """Return the symbol for a specific currency."""
        return "$" if currency == "USD" else "C$"

    def format(self, amount_usd: float) -> str:
        if self.currency == "USD":
            return f"${amount_usd:,.2f}"
        else:
            return f"C${(amount_usd * self.exchange_rate):,.2f}"

currency_manager = CurrencyManager()
