import re
from loguru import logger
from typing import List, Dict, Any, Optional, Tuple
from app.models.schemas import (
    ExtractionResponse, 
    ExtractionMetadata, 
    DocumentJournalOfficiel,
    DivisionHierarchique,
    Article,
    ArticleContentItem,
    Reference
)

class JSONTransformer:
    """Transformateur JSON convertissant le Markdown nettoyé en structure JSON hiérarchique conforme au Journal Officiel."""
    
    # Regex patterns for text detection
    PATTERNS = {
        'loi': r'(?:Loi|LOI)\s+(?:N°|n°|No|n\s*°)\s*([0-9-]+)(?:\s+(?:DU|du)\s+([^\n]+))?',
        'decret': r'(?:Décret|DECRET|Decret|Décrêt|DECRÊT)\s+(?:N°|n°|No|n\s*°)\s*([0-9-]+)(?:\s+(?:DU|du)\s+([^\n]+))?',
        'arrete': r'(?:Arrêté|ARRETE|Arrete|Arreté|Arrête)\s+(?:N°|n°|No|n\s*°)\s*([0-9-]+)(?:\s+(?:DU|du)\s+([^\n]+))?',
        'date': r'(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre)\s+(\d{4})',
    }

    def sanitize_content(self, content: str) -> str:
        """Sanitize content to fix common OCR errors and normalize text"""
        replacements = [
            (r'\bL0I\b', 'LOI'),
            (r'\bArtide\b', 'Article'),
            (r'\bDÉCRÊT\b', 'DECRET'),
            (r'\bARRETÊ\b', 'ARRETE'),
            (r'\bN°\s*o\b', 'N°'),
        ]
        
        sanitized = content
        for pattern, replacement in replacements:
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
            
        return sanitized

    def find_sommaire_boundaries(self, content: str) -> Tuple[int, int]:
        """Find table of contents boundaries"""
        lines = content.split('\n')
        sommaire_start = None
        sommaire_end = None
        
        for i, line in enumerate(lines):
            if re.match(r'^#\s*SOMMAIRE\s*$', line.strip(), re.IGNORECASE):
                sommaire_start = i
                break
        
        if sommaire_start is None:
            return (0, 0)
        
        page_number_pattern = re.compile(r'.*\s+\d{3,4}\s*$')
        section_repetitions = {}
        
        for i in range(sommaire_start + 1, len(lines)):
            line = lines[i].strip()
            
            if line.startswith('#') and not line.startswith('##'):
                section_title = line[1:].strip()
                if section_title not in section_repetitions:
                    section_repetitions[section_title] = []
                section_repetitions[section_title].append(i)
            
            if i > sommaire_start + 15:
                for section_title, occurrences in section_repetitions.items():
                    if len(occurrences) >= 2:
                        if occurrences[1] - occurrences[0] > 5:
                            has_real_content = False
                            for j in range(occurrences[1] + 1, min(occurrences[1] + 20, len(lines))):
                                check_line = lines[j].strip()
                                if len(check_line) > 50 and not page_number_pattern.match(check_line):
                                    has_real_content = True
                                    break
                            
                            if has_real_content:
                                sommaire_end = occurrences[1]
                                break
                
                if sommaire_end:
                    break
            
            if i > sommaire_start + 20:
                if any(marker in line.lower() for marker in [
                    "l'assemblée nationale",
                    "promulgue la loi",
                    "article premier :"
                ]):
                    for j in range(i - 1, max(sommaire_start, i - 10), -1):
                        if lines[j].startswith('#'):
                            sommaire_end = j
                            break
                    break
        
        if sommaire_end is None:
            last_page_line = sommaire_start
            for i in range(sommaire_start + 1, min(sommaire_start + 150, len(lines))):
                if page_number_pattern.match(lines[i].strip()):
                    last_page_line = i
            sommaire_end = last_page_line + 2
        
        return (sommaire_start, sommaire_end)
    
    def detect_texte_type(self, title: str) -> Optional[str]:
        """Detect type of legal text from title"""
        title_stripped = title.strip()
        
        if re.match(r'^(?:Loi constitutionnelle|LOI CONSTITUTIONNELLE)', title_stripped, re.IGNORECASE):
            return 'LOI_CONSTITUTIONNELLE'
        elif re.match(r'^(?:Loi|LOI)\b', title_stripped, re.IGNORECASE):
            return 'LOI'
        elif re.match(r'^(?:Décret|Decret|DECRET|DÉCRET|Décrêt|DECRÊT)\b', title_stripped, re.IGNORECASE):
            return 'DECRET'
        elif re.match(r'^(?:Arrêté|Arrete|Arreté|Arrête|ARRETE|ARRÊTÉ|ARRETÉ)\b', title_stripped, re.IGNORECASE):
            return 'ARRETE'
        elif re.match(r'^(?:Convention|CONVENTION)\b', title_stripped, re.IGNORECASE):
            return 'CONVENTION'
        elif re.match(r'^(?:Délibération|Deliberation|DELIBERATION|DÉLIBÉRATION)\b', title_stripped, re.IGNORECASE):
            return 'DELIBERATION'
        elif re.match(r'^(?:Protocole|PROTOCOLE)\b', title_stripped, re.IGNORECASE):
            return 'PROTOCOLE'
            
        # Fallback
        title_upper = title.upper()
        if 'LOI' in title_upper: return 'LOI'
        if 'DECRET' in title_upper or 'DÉCRET' in title_upper: return 'DECRET'
        if 'ARRETE' in title_upper or 'ARRÊTÉ' in title_upper or 'ARRETÉ' in title_upper: return 'ARRETE'
        if 'CONSTITUTION' in title_upper: return 'CONSTITUTION'
        
        return 'TEXTE'
    
    def normalize_date(self, date_str: str) -> Optional[str]:
        """Normalize date to ISO format (YYYY-MM-DD)"""
        mois_mapping = {
            'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03',
            'avril': '04', 'mai': '05', 'juin': '06', 'juillet': '07',
            'août': '08', 'aout': '08', 'septembre': '09', 'octobre': '10',
            'novembre': '11', 'décembre': '12', 'decembre': '12'
        }
        
        match = re.search(r'(\d{1,2})\s+(\w+)\s+(\d{4})', date_str, re.IGNORECASE)
        if match:
            jour, mois, annee = match.groups()
            mois_lower = mois.lower()
            if mois_lower in mois_mapping:
                return f"{annee}-{mois_mapping[mois_lower]}-{jour.zfill(2)}"
        
        return date_str
    
    def extract_numero_date(self, text: str, type_texte: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract numero and date from text"""
        numero = None
        date = None
        
        if type_texte in ['LOI', 'LOI_CONSTITUTIONNELLE']:
            match = re.search(self.PATTERNS['loi'], text, re.IGNORECASE)
        elif type_texte == 'DECRET':
            match = re.search(self.PATTERNS['decret'], text, re.IGNORECASE)
        elif type_texte == 'ARRETE':
            match = re.search(self.PATTERNS['arrete'], text, re.IGNORECASE)
        else:
            match = None
        
        if match:
            numero = match.group(1).strip()
            date_str = match.group(2).strip() if len(match.groups()) > 1 else None
            
            if date_str:
                date = self.normalize_date(date_str)
        
        return numero, date
    
    def split_into_texts(self, content: str) -> List[Tuple[str, str]]:
        """Split MD content into individual legal texts"""
        sommaire_start, sommaire_end = self.find_sommaire_boundaries(content)
        lines = content.split('\n')
        relevant_lines = lines[sommaire_end:] if sommaire_end > 0 else lines
        
        texts = []
        current_title = ""
        current_content = []
        in_text = False
        
        for line in relevant_lines:
            line_stripped = line.strip()
            is_text_title = False
            
            title_line = line_stripped.lstrip('#').strip()
            if re.search(r'^(?:Loi|Décret|Arrêté|Arrete|Arreté|Convention|Protocole)\s+(?:N°|n°|No)\s*[0-9-]+', title_line, re.IGNORECASE):
                is_text_title = True
            
            if is_text_title:
                if current_title and current_content:
                    content_text = '\n'.join(current_content).strip()
                    if content_text:
                        texts.append((current_title, content_text))
                
                current_title = title_line
                current_content = []
                in_text = True
            elif in_text:
                if line.startswith('# PARTIE ') or line.startswith('# - DECRETS') or \
                   (line.startswith('# - ') and 'LOIS' not in line and 'DECRET' not in line):
                    if current_title and current_content:
                        content_text = '\n'.join(current_content).strip()
                        if content_text:
                            texts.append((current_title, content_text))
                        current_title = ""
                        current_content = []
                        in_text = False
                else:
                    current_content.append(line)
        
        if current_title and current_content:
            content_text = '\n'.join(current_content).strip()
            if content_text:
                texts.append((current_title, content_text))
        
        if not texts:
            content_text = '\n'.join(relevant_lines).strip()
            if content_text:
                texts.append(("Document non classifié", content_text))
        
        return texts
    
    def parse_article_content(self, article_text: str) -> List[ArticleContentItem]:
        """Parse article content into structured items"""
        lines = [line.strip() for line in article_text.split('\n') if line.strip()]
        structured_content = []
        
        for line in lines:
            enum_match = re.match(r'^(\d+[°\.]|[a-z]\)|\-)\s+(.*)', line, re.DOTALL)
            if enum_match:
                marker = enum_match.group(1)
                content = enum_match.group(2)
                structured_content.append(ArticleContentItem(
                    type="enumeration",
                    marker=marker,
                    content=content
                ))
            else:
                structured_content.append(ArticleContentItem(
                    type="alinea",
                    content=line
                ))
        
        return structured_content

    def extract_references(self, text: str) -> List[Reference]:
        """Extract legal references from text"""
        references = []
        ref_pattern = r'(Loi|Décret|Arrêté)\s+(?:n°|N°)\s*([0-9-]+(?:\s+du\s+\d{1,2}\s+\w+\s+\d{4})?)'
        
        matches = re.finditer(ref_pattern, text, re.IGNORECASE)
        for match in matches:
            full_ref = match.group(0)
            ref_type = match.group(1).lower()
            if ref_type == 'décret': ref_type = 'decret'
            if ref_type == 'arrêté': ref_type = 'arrete'
            
            references.append(Reference(
                type=ref_type, # type: ignore
                texte_cite=full_ref
            ))
            
        return references

    def parse_hierarchical_content(self, content: str) -> List[Any]:
        """Parse content into schema-compliant hierarchical structure"""
        lines = content.split('\n')
        result = []
        
        division_stack = []
        current_article = None
        current_article_lines = []
        
        def save_article():
            nonlocal current_article, current_article_lines
            if current_article:
                article_text = '\n'.join(current_article_lines).strip()
                structured_text = self.parse_article_content(article_text)
                references = self.extract_references(article_text)
                
                article_obj = Article(
                    numero=current_article,
                    texte=structured_text,
                    references=references if references else None
                )
                
                if division_stack:
                    division_stack[-1].elements.append(article_obj)
                else:
                    result.append(article_obj)
                
                current_article = None
                current_article_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                if current_article:
                    current_article_lines.append("")
                continue
            
            division_match = re.match(
                r'^#?\s*(TITRE|Titre|Chapitre|Section|Sous-section|Paragraphe)\s+([IVX0-9]+(?:er|ème|e)?|premier|un)(?:\s*[:：.-]\s*(.+))?$',
                line_stripped,
                re.IGNORECASE
            )
            
            if division_match:
                save_article()
                
                div_type = division_match.group(1).capitalize()
                if div_type.lower() == 'titre':
                    div_type = 'Titre'
                
                numero = division_match.group(2)
                intitule_text = division_match.group(3).strip() if division_match.group(3) else ""
                
                if intitule_text:
                    full_intitule = f"{div_type.upper()} {numero} : {intitule_text}"
                else:
                    full_intitule = f"{div_type.upper()} {numero}"
                
                division_obj = DivisionHierarchique(
                    type=div_type, # type: ignore
                    intitule=full_intitule,
                    elements=[]
                )
                
                division_levels = ['Titre', 'Chapitre', 'Section', 'Sous-section', 'Paragraphe']
                current_level = division_levels.index(div_type) if div_type in division_levels else 0
                
                while division_stack and division_levels.index(division_stack[-1].type) >= current_level:
                    completed_div = division_stack.pop()
                    if division_stack:
                        division_stack[-1].elements.append(completed_div)
                    else:
                        result.append(completed_div)
                
                division_stack.append(division_obj)
                continue
            
            article_match = re.match(
                r'^(?:Article|Art\.|ART\.)\s+([\d]+(?:er|ème|°|re)?|premier|un)\s*[.：:]?\s*(?:[-–—]\s*)?(.*)$',
                line_stripped,
                re.IGNORECASE
            )
            
            if article_match:
                save_article()
                
                current_article = article_match.group(1)
                content_start = article_match.group(2).strip()
                current_article_lines = [content_start] if content_start else []
                continue
            
            if current_article:
                current_article_lines.append(line)
        
        save_article()
        
        while division_stack:
            completed_div = division_stack.pop()
            if division_stack:
                division_stack[-1].elements.append(completed_div)
            else:
                result.append(completed_div)
        
        return result
    
    def extract_formule_promulgation(self, content: str) -> Optional[str]:
        """Extract promulgation formula"""
        promulgation_patterns = [
            r"(L'Assemblée nationale.*?promulgue.*?:)",
            r"(Le Président de la République promulgue.*?:)",
            r"(L'Assemblée nationale et le Sénat ont délibéré.*?promulgue.*?:)"
        ]
        
        for pattern in promulgation_patterns:
            match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if match:
                formula = match.group(1).strip()
                formula = re.sub(r'\s+', ' ', formula)
                return formula
        
        return None
    
    def extract_signatures(self, content: str) -> List[str]:
        """Extract signatures as simple string array"""
        signatures = []
        fait_match = re.search(r'Fait à ([^,]+), le ([^\n]+)', content)
        if not fait_match:
            return signatures
        
        fait_pos = fait_match.start()
        signature_block = content[fait_pos:]
        lines = signature_block.split('\n')
        
        current_function = None
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            if re.match(r'^(?:Le|La|Pour le|Par le)\s+', line, re.IGNORECASE):
                current_function = line.rstrip(',;.')
                continue
            
            if re.match(r'^[A-Z][a-zA-Z\s\'-]+$', line) and len(line.split()) <= 5:
                if current_function:
                    signatures.append(f"{line}, {current_function}")
                else:
                    signatures.append(line)
                current_function = None
        
        return signatures
    
    def convert_text(self, title: str, content: str, original_title: str = "") -> Optional[DocumentJournalOfficiel]:
        """Convert single legal text to schema-compliant DocumentJournalOfficiel"""
        type_texte = self.detect_texte_type(title)
        if not type_texte or type_texte == 'TEXTE':
            type_texte = self.detect_texte_type(original_title)
            if not type_texte:
                type_texte = 'TEXTE'
            
        numero, date = self.extract_numero_date(title + '\n' + content[:300], type_texte)
        if not numero:
            # S'il n'y a pas de numéro, on génère un numéro à partir du titre ou on retourne None
            # Pour l'instant, on va utiliser "0" ou extraire autrement si possible
            # On va modifier extract_numero_date pour être plus permissif
            pass
        
        if type_texte == 'LOI':
            numero_texte = f"Loi n° {numero}" if numero else "Loi"
        elif type_texte == 'DECRET':
            numero_texte = f"Décret n° {numero}" if numero else "Décret"
        elif type_texte == 'ARRETE':
            numero_texte = f"Arrêté n° {numero}" if numero else "Arrêté"
        elif type_texte == 'CONSTITUTION':
            numero_texte = "Constitution"
        else:
            numero_texte = original_title if original_title else (f"{type_texte} n° {numero}" if numero else type_texte)
        
        # Nettoyer l'intitulé long pour enlever le type, le numéro et la date au début
        intitule_long = title if title != "Document non classifié" else original_title
        prefix_pattern = r'^(?:Loi|Décret|Arrêté|Arrete|Arreté|Convention|Protocole|LOI|DECRET|ARRETE)\s+(?:n°|N°|No|n\s*°)?\s*[\d/-]*\s*(?:du|DU)?\s*(?:\d{1,2}\s+\w+\s+\d{4})?\s*(?:portant|fixant|relatif|relative|approuvant)?\s*'
        
        # On essaie d'abord d'enlever toute l'introduction (jusqu'à "portant", etc.)
        match_prefix = re.search(r'^(?:Loi|Décret|Arrêté|Arrete|Arreté|Convention|Protocole|LOI|DECRET|ARRETE)\s+(?:n°|N°|No|n\s*°)?\s*[\d/-]*\s*(?:du|DU)?\s*(?:\d{1,2}\s+\w+\s+\d{4})?\s*', intitule_long, re.IGNORECASE)
        if match_prefix:
            intitule_long = intitule_long[match_prefix.end():].strip()
            # Si la première lettre est en minuscule, on la met en majuscule
            if intitule_long:
                intitule_long = intitule_long[0].upper() + intitule_long[1:]
        
        formule_promulgation = self.extract_formule_promulgation(content)
        contenu = self.parse_hierarchical_content(content)
        signatures = self.extract_signatures(content)
        
        return DocumentJournalOfficiel(
            numero_texte=numero_texte,
            date_publication=date,
            intitule_long=intitule_long.strip(),
            formule_promulgation=formule_promulgation,
            contenu=contenu,
            signatures=signatures if signatures else None
        )

    def transform(self, markdown_text: str, title: str, metadata: dict) -> ExtractionResponse:
        """
        Convertit un texte Markdown en structure de textes JSON.
        - markdown_text: le contenu texte nettoyé
        - title: le nom du fichier ou titre extrait
        - metadata: métadonnées additionnelles de MinerU
        """
        logger.debug(f"Début de la transformation JSON pour le document: {title}")
        
        content = self.sanitize_content(markdown_text)
        texts_raw = self.split_into_texts(content)
        
        parsed_texts = []
        for text_title, text_content in texts_raw:
            schema_obj = self.convert_text(text_title, text_content, title)
            if schema_obj:
                parsed_texts.append(schema_obj)
        
        meta = ExtractionMetadata(
            page_count=metadata.get("page_count", 0),
            confidence_score=metadata.get("confidence_score", 1.0)
        )
        
        logger.debug(f"Transformation JSON terminée. {len(parsed_texts)} textes générés.")
        return ExtractionResponse(
            id=title,
            source_file=f"{title}.pdf",  # Approximation, we might not have the original file name extension here if not passed
            metadata=meta,
            textes=parsed_texts
        )

json_transformer = JSONTransformer()
