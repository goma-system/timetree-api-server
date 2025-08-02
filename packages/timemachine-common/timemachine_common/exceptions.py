class StorageCapacityException(Exception):
    """Raised when all storage nodes are at maximum capacity"""
    def __init__(self, message="All storage nodes at maximum capacity"):
        self.message = message
        super().__init__(self.message)

class NodeUnavailableException(Exception):
    """Raised when assigned node is unavailable"""
    def __init__(self, node_id: str, message=None):
        self.node_id = node_id
        self.message = message or f"Node {node_id} is unavailable"
        super().__init__(self.message)

class UserAlreadyExistsException(Exception):
    """Raised when user already has storage allocated"""
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.message = f"Storage already allocated for user {user_id}"
        super().__init__(self.message)