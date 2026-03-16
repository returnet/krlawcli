class KlawError(Exception):
    exit_code: int = 1


class NetworkError(KlawError):
    exit_code = 1


class ParseError(KlawError):
    exit_code = 2


class LawNotFoundError(KlawError):
    exit_code = 3


class InvalidArgsError(KlawError):
    exit_code = 4
