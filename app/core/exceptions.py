from fastapi import HTTPException, status

class ExtractionError(Exception):
    """Exception de base pour les erreurs d'extraction."""
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)

class FileValidationError(HTTPException):
    """Exception levée quand le fichier n'est pas valide."""
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )

class FileTooLargeError(HTTPException):
    """Exception levée quand le fichier dépasse la taille maximale."""
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=detail
        )

class VirusDetectedError(HTTPException):
    """Exception levée quand un virus est détecté."""
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_406_NOT_ACCEPTABLE,
            detail=detail
        )

class ExternalServiceError(HTTPException):
    """Exception levée quand un service externe (ex: MinerU) échoue."""
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=detail
        )
