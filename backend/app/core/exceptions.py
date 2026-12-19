class BusinessError(Exception):
    pass

class NotFound(BusinessError):
    pass

class Conflict(BusinessError):
    pass

class Forbidden(BusinessError):
    pass


class EmailAlreadyUsed(Conflict):
    pass


class DisplayNameTaken(Conflict):
    pass


class InvalidSession(BusinessError):
    pass
