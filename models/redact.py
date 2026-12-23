"""Remove keys, cardholder data and personal data before logging or storing.

Fields are kept only if listed in SAFE_FIELDS, so a new or unexpected field
(an API addition, a renamed CSV column) is redacted rather than leaked.
"""
import re

REDACTED = '[REDACTED]'

# Compared case-insensitively. Expiration date, tokens and masked card numbers
# are permitted by PCI and deliberately kept.
SAFE_FIELDS = frozenset(name.lower() for name in (
    # our log record
    '_id', 'method', 'url', 'content-type',
    # what the browser sends
    'tranzType', 'amount', 'exp', 'invoice', 'refnum', 'dbinvoiceid',
    # account settings
    'username', 'command', 'voidtype', 'ebtcommand', 'lbendpoint',
    'deviceSerialNumber', 'deviceMake', 'deviceFriendlyName', 'deviceId',
    'allowDuplicate', 'allowNonAuthenticated', 'emailInvoice', 'tapToPhone',
    # gateway request
    'xVersion', 'xSoftwareName', 'xSoftwareVersion', 'xVendorID', 'xCommand',
    'xAmount', 'xExp', 'xInvoice', 'xRefNum', 'xIP', 'xAllowDuplicate',
    'xAllowNonAuthenticated', 'xDigitalWalletType', 'xShipMethod',
    'xMobileTapType', 'xSerialNumber', 'xExternalRequestId', 'xDeviceId',
    'xDeviceSerialNumber', 'xDeviceMake', 'xDeviceFriendlyName',
    'x3dsActionCode', 'x3dsAuthenticationStatus', 'xEci',
    # gateway response
    'xResult', 'xStatus', 'xError', 'xErrorCode', 'xRefNumCurrent',
    'xGatewayRefNum', 'xAuthCode', 'xAuthAmount', 'xRemainingBalance',
    'xBatch', 'xDate', 'xCurrency', 'xEntryMethod', 'xCardType', 'xToken',
    'xMaskedCardNumber', 'xAvsResult', 'xAvsResultCode', 'xCvvResult',
    'xCvvResultCode', 'xSessionId', 'xSessionStatus', 'error',
))

# 13-19 digits, optionally separated by single spaces or hyphens.
_CARD_CANDIDATE = re.compile(r'(?<![0-9A-Za-z])\d(?:[ -]?\d){12,18}(?![0-9A-Za-z])')


def _passes_luhn(digits):
    total = 0
    for i, digit in enumerate(reversed(digits)):
        n = int(digit)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def mask_card_numbers(text):
    """Mask card numbers in free text, keeping the first 6 and last 4 digits."""
    def replace(match):
        digits = re.sub(r'\D', '', match.group())
        if not _passes_luhn(digits):
            return match.group()
        return digits[:6] + '*' * (len(digits) - 10) + digits[-4:]
    return _CARD_CANDIDATE.sub(replace, text)


def redact(value, safe=False):
    """Return a redacted copy of `value`; the original is not modified."""
    if isinstance(value, dict):
        return {k: redact(v, str(k).strip().lower() in SAFE_FIELDS) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, safe) for v in value]
    if value is None or value == '' or isinstance(value, bool):
        return value  # says only whether the field was set
    if not safe:
        return REDACTED
    if isinstance(value, (str, int, float)):
        masked = mask_card_numbers(str(value))
        return value if masked == str(value) else masked
    return value
