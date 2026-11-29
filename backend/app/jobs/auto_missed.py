from app.services import appointment_service


def run(db) -> int:
    return appointment_service.auto_missed(db)
