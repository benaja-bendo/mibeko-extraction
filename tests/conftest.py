import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from app.main import app
from app.services.mineru_client import MinerUClient

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_mineru_success():
    with patch.object(MinerUClient, 'extract_pdf') as mock:
        mock.return_value = {
            "markdown": "# Titre de test\n\nCeci est un test.\n\n## Sous-titre\n\nContenu du sous-titre.",
            "metadata": {
                "page_count": 2,
                "confidence_score": 0.95
            }
        }
        yield mock

@pytest.fixture
def mock_clamav():
    with patch('app.services.security.clamd') as mock:
        mock_socket = MagicMock()
        mock_socket.instream.return_value = {'stream': ('OK', None)}
        mock.ClamdNetworkSocket.return_value = mock_socket
        yield mock_socket
