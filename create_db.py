import pandas as pd
import sqlite3

# 1. Load the Excel file
excel_file = 'CMS32_DESC_LONG_SHORT_SG.xlsx'
print("Loading Excel data (this might take a few seconds)...")
df = pd.read_excel(excel_file)

# 2. Keep only the first 3 columns
df = df.iloc[:, :3]
df.columns = ['PROCEDURE_CODE', 'LONG_DESCRIPTION', 'SHORT_DESCRIPTION']

# 3. Create the database
conn = sqlite3.connect('icd9_procedures.db')
df.to_sql('procedures', conn, if_exists='replace', index=False)
conn.close()

print("Success! Database 'icd9_procedures.db' has been created.")