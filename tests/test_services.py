import pytest
from app.services.markdown_cleaner import markdown_cleaner
from app.services.json_transformer import json_transformer
from app.services.security import security_service
from app.core.exceptions import FileValidationError, FileTooLargeError
from fastapi import UploadFile
from unittest.mock import AsyncMock, patch

def test_markdown_cleaner():
    raw_md = "Page 1 of 10\n\n# Titre\n\n\n\n1/10\n\n* liste 1\n- liste 2\n\n##Sous-titre"
    cleaned = markdown_cleaner.clean(raw_md)
    
    assert "Page 1 of 10" not in cleaned
    assert "1/10" not in cleaned
    assert "## Sous-titre" in cleaned  # Espace ajouté
    assert "\n\n\n" not in cleaned # Multiples lignes réduites

def test_json_transformer():
    md = "# Section 1\nContenu 1\n## Section 1.1\nContenu 1.1\n# Section 2\nContenu 2"
    metadata = {"page_count": 5, "confidence_score": 0.9}
    
    result = json_transformer.transform(md, "test_doc", metadata)
    
    assert result.title == "test_doc"
    assert result.metadata.page_count == 5
    assert result.metadata.confidence_score == 0.9
    assert len(result.sections) == 3
    
    assert result.sections[0].heading == "Section 1"
    assert result.sections[0].level == 1
    assert result.sections[0].content == "Contenu 1"
    
    assert result.sections[1].heading == "Section 1.1"
    assert result.sections[1].level == 2
    
    assert result.sections[2].heading == "Section 2"

@pytest.mark.asyncio
async def test_security_validate_file_invalid_extension():
    mock_file = AsyncMock(spec=UploadFile)
    mock_file.filename = "test.txt"
    mock_file.content_type = "text/plain"
    
    with pytest.raises(FileValidationError):
        await security_service.validate_file(mock_file)

@pytest.mark.asyncio
async def test_security_validate_file_too_large():
    mock_file = AsyncMock(spec=UploadFile)
    mock_file.filename = "test.pdf"
    mock_file.content_type = "application/pdf"
    mock_file.read.return_value = b"0" * (51 * 1024 * 1024) # 51 MB
    
    with pytest.raises(FileTooLargeError):
        await security_service.validate_file(mock_file)
