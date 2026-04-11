"""
app/schemas/transaction_schema.py — Transaction / Account marshmallow schemas.
"""

from marshmallow import Schema, fields, validate


class AccountSchema(Schema):
    id             = fields.Str(dump_only=True)
    account_number = fields.Str(dump_only=True)
    account_name   = fields.Str(dump_only=True)
    account_type   = fields.Str(dump_only=True)
    currency       = fields.Str(dump_only=True)
    balance        = fields.Decimal(dump_only=True, as_string=True)
    ledger_balance = fields.Decimal(dump_only=True, as_string=True)
    is_active      = fields.Bool(dump_only=True)
    is_frozen      = fields.Bool(dump_only=True)
    tier           = fields.Int(dump_only=True)
    created_at     = fields.DateTime(dump_only=True)


class TransactionSchema(Schema):
    id                   = fields.Str(dump_only=True)
    reference            = fields.Str(dump_only=True)
    type                 = fields.Str(dump_only=True)
    amount               = fields.Decimal(dump_only=True, as_string=True)
    fee                  = fields.Decimal(dump_only=True, as_string=True)
    vat                  = fields.Decimal(dump_only=True, as_string=True)
    total                = fields.Decimal(dump_only=True, as_string=True)
    currency             = fields.Str(dump_only=True)
    direction            = fields.Str(dump_only=True)
    balance_before       = fields.Decimal(dump_only=True, as_string=True)
    balance_after        = fields.Decimal(dump_only=True, as_string=True)
    status               = fields.Str(dump_only=True)
    counterparty_account = fields.Str(dump_only=True)
    counterparty_name    = fields.Str(dump_only=True)
    counterparty_bank    = fields.Str(dump_only=True)
    description          = fields.Str(dump_only=True)
    narration            = fields.Str(dump_only=True)
    created_at           = fields.DateTime(dump_only=True)


class TransferSchema(Schema):
    account_id        = fields.Str(required=True)
    recipient_account = fields.Str(required=True, validate=validate.Length(equal=10))
    recipient_bank    = fields.Str(required=True)
    amount            = fields.Decimal(required=True)
    narration         = fields.Str(load_default="")
    pin               = fields.Str(required=True, load_only=True)
    save_beneficiary  = fields.Bool(load_default=False)


class AirtimeSchema(Schema):
    account_id = fields.Str(required=True)
    phone      = fields.Str(required=True)
    network    = fields.Str(required=True, validate=validate.OneOf(["MTN", "Airtel", "Glo", "9mobile"]))
    amount     = fields.Decimal(required=True)
    pin        = fields.Str(required=True, load_only=True)


class BillPaymentSchema(Schema):
    account_id  = fields.Str(required=True)
    biller_name = fields.Str(required=True)
    biller_code = fields.Str(load_default=None)
    category    = fields.Str(required=True, validate=validate.OneOf(["electricity", "tv", "internet", "water", "other"]))
    customer_id = fields.Str(required=True)
    amount      = fields.Decimal(required=True)
    pin         = fields.Str(required=True, load_only=True)


class LoanApplicationSchema(Schema):
    account_id       = fields.Str(required=True)
    amount_requested = fields.Decimal(required=True)
    tenure_months    = fields.Int(required=True, validate=validate.Range(min=1, max=60))
    purpose          = fields.Str(load_default="")


class AdminSettingSchema(Schema):
    key   = fields.Str(required=True)
    value = fields.Str(required=True)
    label = fields.Str(load_default=None)
    group = fields.Str(load_default="general")
