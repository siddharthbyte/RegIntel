from pathlib import Path
import json
from pdf_parser import parse_pdf, save_parsed_document

from pathlib import Path
from pdf_parser import parse_pdf, save_parsed_document

pdf_path = Path(
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\raw\rbi\RBI_2026-2027_309.pdf"
)

output_path = Path(
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\processed\rbi\test_pdf.json"
)

parsed = parse_pdf(pdf_path)
save_parsed_document(parsed, output_path)

metadata = parsed['document_metadata']
assert metadata['rbi_identifiers'][0]['normalized'] == 'RBI/2026-27/309'
assert metadata['department_reference_numbers'][0]['normalized'] == 'DoR.AML.REC.261/14.06.001/2026-27'
assert metadata['document_date']['normalized'] == '2026-11-26'
assert len(parsed['pages']) == 3
assert parsed['pages'][0]['footer_detected'] is True
assert parsed['pages'][1]['footer_detected'] is False
assert parsed['pages'][2]['footer_detected'] is False
assert all(page['raw_text'] for page in parsed['pages'])
assert all(page['cleaned_text'] for page in parsed['pages'])
assert parsed['parsing_info']['ocr_pages'] == []

print('TESTS PASSED')
print('JSON:', output_path)
print('RBI identifiers:', metadata['rbi_identifiers'])
print('Department references:', metadata['department_reference_numbers'])
print('Document date:', metadata['document_date'])
print('Page count:', metadata['total_pages'])
print('Footer detected per page:', [p['footer_detected'] for p in parsed['pages']])
print('Body references:', len(parsed['body_references']))
print('JSON size:', output_path.stat().st_size, 'bytes')
