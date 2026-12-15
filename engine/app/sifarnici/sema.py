from marshmallow import Schema, fields


class StavkaSifarnikaSema(Schema):
    """Jedna riba ili jedna oznaka: id i naziv."""
    id = fields.Integer()
    vrsta = fields.String()
