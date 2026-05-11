import sqlite3
import re
import PyPDF2

# Connect to your existing database
conn = sqlite3.connect('icd9_procedures.db')
cursor = conn.cursor()

# Create a NEW table just for the Tabular instructions
cursor.execute('''
    CREATE TABLE IF NOT EXISTS pdf_tabular (
        PROCEDURE_CODE TEXT,
        CLINICAL_CONTEXT TEXT
    )
''')
cursor.execute('DELETE FROM pdf_tabular')

pdf_file = 'ICD-9-CM Procedure 2015.pdf'
print(f"Opening {pdf_file}...")

try:
    with open(pdf_file, 'rb') as file:
        reader = PyPDF2.PdfReader(file)
        total_pages = len(reader.pages)
        print(f"Extracting Tabular data from {total_pages} pages...")
        
        extracted_data = []
        current_code = None
        
        # Regex to find codes at the start of a sentence or in brackets (e.g., "37.34" or "[37.34]")
        code_pattern = re.compile(r'\b(\d{2}\.\d{1,2})\b')
        
        for i in range(total_pages):
            text = reader.pages[i].extract_text()
            if text:
                lines = text.split('\n')
                for line in lines:
                    line = line.strip()
                    if not line: continue
                    
                    # See if this line contains a code
                    match = code_pattern.search(line)
                    if match:
                        current_code = match.group(1).replace('.', '')
                        extracted_data.append((current_code, line))
                    elif current_code and ("Includes:" in line or "Excludes:" in line or "Note:" in line):
                        # Attach important clinical instructions to the most recent code
                        extracted_data.append((current_code, line))

        # Save to database
        cursor.executemany('INSERT INTO pdf_tabular (PROCEDURE_CODE, CLINICAL_CONTEXT) VALUES (?, ?)', extracted_data)
        conn.commit()
        print(f"Success! Extracted {len(extracted_data)} tabular context lines to your database.")

except FileNotFoundError:
    print(f"Error: Could not find '{pdf_file}'.")

conn.close()