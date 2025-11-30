from fastapi import HTTPException, status


class DhandhasuruException(Exception):
    """Base exception for Dhandhasuru platform."""
    def __init__(self, message: str, code: str = None):
        self.message = message
        self.code = code
        super().__init__(self.message)


class InsufficientCreditException(DhandhasuruException):
    """Raised when retailer doesn't have enough credit."""
    def __init__(self, available: float, required: float):
        message = f"Insufficient credit. Available: {available}, Required: {required}"
        super().__init__(message, code="INSUFFICIENT_CREDIT")
        self.available = available
        self.required = required


class KYCNotCompletedException(DhandhasuruException):
    """Raised when KYC is not complete."""
    def __init__(self, retailer_id: int):
        message = f"KYC not completed for retailer {retailer_id}"
        super().__init__(message, code="KYC_NOT_COMPLETED")


class CreditLimitNotAssignedException(DhandhasuruException):
    """Raised when credit limit is not assigned."""
    def __init__(self, retailer_id: int):
        message = f"Credit limit not assigned for retailer {retailer_id}"
        super().__init__(message, code="CREDIT_LIMIT_NOT_ASSIGNED")


class InvoiceNotFoundException(DhandhasuruException):
    """Raised when invoice is not found."""
    def __init__(self, invoice_id: int):
        message = f"Invoice {invoice_id} not found"
        super().__init__(message, code="INVOICE_NOT_FOUND")


class ExposureNotFoundException(DhandhasuruException):
    """Raised when exposure is not found."""
    def __init__(self, exposure_id: int):
        message = f"Exposure {exposure_id} not found"
        super().__init__(message, code="EXPOSURE_NOT_FOUND")


class GuaranteeAlreadyActivatedException(DhandhasuruException):
    """Raised when guarantee is already activated."""
    def __init__(self, invoice_id: int):
        message = f"Guarantee already activated for invoice {invoice_id}"
        super().__init__(message, code="GUARANTEE_ALREADY_ACTIVATED")


class LoanAlreadyRequestedException(DhandhasuruException):
    """Raised when loan is already requested."""
    def __init__(self, invoice_id: int):
        message = f"Loan already requested for invoice {invoice_id}"
        super().__init__(message, code="LOAN_ALREADY_REQUESTED")


class PaymentAlreadyProcessedException(DhandhasuruException):
    """Raised when payment is already processed."""
    def __init__(self, invoice_id: int):
        message = f"Payment already processed for invoice {invoice_id}"
        super().__init__(message, code="PAYMENT_ALREADY_PROCESSED")


def raise_http_exception(exc: DhandhasuruException, status_code: int = status.HTTP_400_BAD_REQUEST):
    raise HTTPException(
        status_code=status_code,
        detail={"message": exc.message, "code": exc.code}
    )
