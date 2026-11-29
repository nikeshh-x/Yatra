from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings

from apps.payouts.models import CommissionRule, CommissionRuleTarget

SOURCE_VENDOR_PROFILE = "VENDOR_PROFILE"
SOURCE_VENDOR_RULE = "VENDOR_RULE"
SOURCE_GLOBAL_RULE = "GLOBAL_RULE"
SOURCE_SETTINGS_DEFAULT = "SETTINGS_DEFAULT"


def _as_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _pick_rate(vendor):
    if vendor is not None and vendor.commission_rate is not None:
        return _as_decimal(vendor.commission_rate), SOURCE_VENDOR_PROFILE

    if vendor is not None:
        rule = CommissionRule.objects.filter(
            applies_to=CommissionRuleTarget.VENDOR,
            vendor=vendor,
            is_active=True,
        ).first()
        if rule is not None:
            return rule.percentage, SOURCE_VENDOR_RULE

    rule = CommissionRule.objects.filter(
        applies_to=CommissionRuleTarget.GLOBAL,
        is_active=True,
    ).first()
    if rule is not None:
        return rule.percentage, SOURCE_GLOBAL_RULE

    default_rate = getattr(settings, "DEFAULT_COMMISSION_RATE", "10.00")
    return _as_decimal(default_rate), SOURCE_SETTINGS_DEFAULT


def resolve_commission(vendor, gross_amount):

    gross = _as_decimal(gross_amount)
    if gross <= Decimal("0"):
        raise ValueError(f"gross_amount must be > 0, got {gross}")

    rate, source = _pick_rate(vendor)
    rate = _as_decimal(rate).quantize(Decimal("0.01"))

    commission = (gross * rate / Decimal("100")).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    net = gross - commission

    return {
        "rate": rate,
        "commission_amount": commission,
        "net_amount": net,
        "source": source,
    }
