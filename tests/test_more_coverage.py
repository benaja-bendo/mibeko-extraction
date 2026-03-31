import pytest
from httpx import AsyncClient, Response, RequestError, HTTPStatusError
from unittest.mock import patch, AsyncMock
from app.services.mineru_client import MinerUClient
from app.core.exceptions import ExternalServiceError
from app.services.security import SecurityService
from app.core.exceptions import VirusDetectedError, FileValidationError, FileTooLargeError
from fastapi import UploadFile

@pytest.mark.asyncio
async def test_mineru_client_success():
    client = MinerUClient()
    mock_response = AsyncMock(spec=Response)
    mock_response.json.return_value = {"markdown": "test"}
    mock_response.raise_for_status.return_value = None
    
    with patch("httpx.AsyncClient.post", return_value=mock_response):
        result = await client.extract_pdf(b"test", "test.pdf")
        assert result == {"markdown": "test"}

@pytest.mark.asyncio
async def test_mineru_client_http_error():
    client = MinerUClient()
    mock_response = AsyncMock(spec=Response)
    mock_response.status_code = 400
    mock_response.text = "Bad Request"
    
    # raise_for_status raises HTTPStatusError
    mock_response.raise_for_status.side_effect = HTTPStatusError(
        "Error", request=AsyncMock(), response=mock_response
    )
    
    with patch("httpx.AsyncClient.post", return_value=mock_response):
        with pytest.raises(ExternalServiceError):
            await client.extract_pdf(b"test", "test.pdf")

@pytest.mark.asyncio
async def test_security_virus_detected():
    import clamd
    with patch('app.core.config.settings.CLAMAV_ENABLED', True):
        with patch('clamd.ClamdNetworkSocket') as mock_socket:
            mock_cd = mock_socket.return_value
            mock_cd.instream.return_value = {'stream': ('FOUND', 'Eicar-Test')}
            
            svc = SecurityService()
            mock_file = AsyncMock(spec=UploadFile)
            mock_file.filename = "test.pdf"
            mock_file.content_type = "application/pdf"
            mock_file.read.return_value = b"infected_content"
            
            with pytest.raises(VirusDetectedError):
                await svc.validate_file(mock_file)

@pytest.mark.asyncio
async def test_security_clamav_error():
    import clamd
    with patch('app.core.config.settings.CLAMAV_ENABLED', True):
        with patch('clamd.ClamdNetworkSocket') as mock_socket:
            mock_cd = mock_socket.return_value
            mock_cd.instream.side_effect = Exception("Connection error")
            
            svc = SecurityService()
            mock_file = AsyncMock(spec=UploadFile)
            mock_file.filename = "test.pdf"
            mock_file.content_type = "application/pdf"
            mock_file.read.return_value = b"content"
            
            with pytest.raises(ExternalServiceError):
                await svc.validate_file(mock_file)

@pytest.mark.asyncio
async def test_security_empty_file():
    svc = SecurityService()
    mock_file = AsyncMock(spec=UploadFile)
    mock_file.filename = "test.pdf"
    mock_file.content_type = "application/pdf"
    mock_file.read.return_value = b""
    
    with pytest.raises(FileValidationError, match="Le fichier est vide"):
        await svc.validate_file(mock_file)
