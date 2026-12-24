"""Role-played support messages with a label, for the eval and tune tests. Written for the tests; not real mail."""
import csv

OPENERS = ["", "Hello, ", "Hi there, ", "Quick question: ", "Sorry to bother you, "]
MESSAGES = {
    "billing": ["I was charged twice for the same order", "my card shows a payment I did not make",
                "the invoice has the wrong amount on it", "I need a refund for the double charge"],
    "shipping": ["where is my parcel, it was due on Tuesday", "the tracking page has not moved for a week",
                 "my delivery went to the wrong address", "the courier says delivered but nothing arrived"],
    "sign-in": ["I forgot my password and the reset email never comes", "my account is locked after three tries",
                "the two-factor code is rejected every time", "I cannot log in on my new phone"],
    "returns": ["the coat is too small, how do I send it back", "I want to exchange these shoes for a larger size",
                "the mug arrived cracked and I want to return it", "please send a label so I can return the jacket"],
}
ANSWERS = {"billing": "charges, payments, invoices, refunds of money", "shipping": "parcels, delivery, tracking, couriers",
           "sign-in": "passwords, locked accounts, login codes", "returns": "send an item back, exchange it for another"}
QUESTION = "Which team should handle this message?"


def rows(openers=OPENERS):
    """[(text, label)]: 4 labels x 4 messages x the openers, in a mixed order that is the same every time."""
    out = [(f"{o}{m}" if o else m[0].upper() + m[1:], label) for o in openers for label, ms in MESSAGES.items() for m in ms]
    return out[::3] + out[1::3] + out[2::3]


def write_csv(path, data=None, header=("text", "label")):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows() if data is None else data)
    return str(path)


if __name__ == "__main__":
    import sys
    write_csv(sys.argv[1])
