from fastapi import WebSocket
import json


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, ticket_id: str):
        await websocket.accept()
        if ticket_id not in self.active_connections:
            self.active_connections[ticket_id] = []
        self.active_connections[ticket_id].append(websocket)

    def disconnect(self, websocket: WebSocket, ticket_id: str):
        connections = self.active_connections.get(ticket_id)
        if not connections:
            return
        try:
            connections.remove(websocket)
        except ValueError:
            return
        if not connections:
            del self.active_connections[ticket_id]

    async def broadcast_to_ticket(self, ticket_id: str, message: dict):
        connections = list(self.active_connections.get(ticket_id, []))
        for connection in connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception:
                self.disconnect(connection, ticket_id)

    async def send_personal(self, websocket: WebSocket, message: dict):
        await websocket.send_text(json.dumps(message))


manager = ConnectionManager()
