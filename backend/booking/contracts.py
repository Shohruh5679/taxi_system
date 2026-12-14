class BookingError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code


def money(amount):
    return {"amount_minor": amount, "currency": "UZS"}
