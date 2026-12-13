"""Design pattern: State. Each order state knows which actions it allows (SRS 6.3, BR-02, BR-03)."""


class InvalidTransition(Exception):
    pass


class OrderState:
    name = ""
    transitions = {}

    def next(self, action):
        if action not in self.transitions:
            raise InvalidTransition(f"An order that is {self.name.replace('_', ' ')} cannot be changed with '{action}'.")
        return self.transitions[action]

    @property
    def terminal(self):
        return not self.transitions


class Placed(OrderState):
    name = "placed"
    transitions = {"accept": "preparing", "reject": "rejected", "cancel": "cancelled"}


class Preparing(OrderState):
    name = "preparing"
    transitions = {"ready": "ready"}


class Ready(OrderState):
    name = "ready"
    transitions = {"pickup": "picked_up"}


class PickedUp(OrderState):
    name = "picked_up"
    transitions = {"deliver": "delivered"}


class Delivered(OrderState):
    name = "delivered"


class Cancelled(OrderState):
    name = "cancelled"


class Rejected(OrderState):
    name = "rejected"


STATES = {s.name: s() for s in (Placed, Preparing, Ready, PickedUp, Delivered, Cancelled, Rejected)}


def state_of(order):
    return STATES[order["status"]]
