import pytest
from app.core.config import settings
from unittest.mock import patch
from app.core.exceptions import ExternalServiceError

def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_extract_pdf_success(client, mock_mineru_success, mock_clamav):
    # Créer un faux fichier PDF
    file_content = b"%PDF-1.4\nTest PDF content"
    files = {"file": ("test_doc.pdf", file_content, "application/pdf")}
    
    response = client.post(f"{settings.API_V1_STR}/extract/pdf", files=files)
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "test_doc"
    assert data["source_file"] == "test_doc.pdf"
    assert data["metadata"]["page_count"] == 2
    assert len(data["textes"]) == 1
    assert data["textes"][0]["numero_texte"] == "Loi n° 2025-156"

@pytest.mark.asyncio
async def test_extract_pdf_invalid_file(client):
    files = {"file": ("test_doc.txt", b"texte", "text/plain")}
    response = client.post(f"{settings.API_V1_STR}/extract/pdf", files=files)
    
    assert response.status_code == 400
    assert "Seuls les fichiers PDF sont acceptés" in response.json()["detail"]

@pytest.mark.asyncio
async def test_extract_pdf_mineru_error(client):
    file_content = b"%PDF-1.4\nTest PDF content"
    files = {"file": ("test_doc.pdf", file_content, "application/pdf")}
    
    with patch('app.services.mineru_client.MinerUClient.extract_pdf') as mock_extract:
        mock_extract.side_effect = ExternalServiceError("Erreur API MinerU")
        response = client.post(f"{settings.API_V1_STR}/extract/pdf", files=files)
        
        assert response.status_code == 502
        assert "Erreur API MinerU" in response.json()["detail"]
