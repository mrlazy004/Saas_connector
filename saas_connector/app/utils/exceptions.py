class SaaSConnectorError(Exception):
    pass

class ConnectorError(SaaSConnectorError):
    def __init__(self, connector: str, message: str):
        self.connector = connector
        super().__init__(f"[{connector}] {message}")

class AuthenticationError(ConnectorError):
    pass

class RateLimitError(ConnectorError):
    pass

class DataTransformError(SaaSConnectorError):
    pass

class DatabaseError(SaaSConnectorError):
    pass