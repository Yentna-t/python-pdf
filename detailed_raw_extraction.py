import pdfplumber
import pandas as pd
import re
import sys

# Output settings
sys.stdout.reconfigure(encoding='utf-8')

pdf_path = r"2024_2025_Statistic\1. Vientiane Capital 2024-2025.pdf"

data = []
current_school = "Unknown"
province = "Unknown"
academic_year = "Unknown"

# Regex patterns
school_pattern = re.compile(r"ມາຈາກ\s*:\s*(.+)")
province_pattern = re.compile(r"ແຂວງ\s*:\s*([^\s]+)")
year_pattern = re.compile(r"ສົກຮຽນ\s*:\s*([\d-]+)")

def parse_score(val):
    try:
        if isinstance(val, str):
            val = val.replace(',', '')
        return float(val)
    except:
        return 0.0

try:
    print(f"Opening PDF: {pdf_path}")
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"Processing {total_pages} pages...")
        
        for i, page in enumerate(pdf.pages):
            # Extract text to find metadata
            text = page.extract_text()
            if text:
                for line in text.split('\n'):
                    # Match School (ມາຈາກ)
                    if "ມາຈາກ" in line:
                        match = re.search(r"ມາຈາກ\s*:\s*(.+)", line)
                        if match:
                            current_school = match.group(1).strip()
                    
                    # Match Province (ແຂວງ)
                    if "ແຂວງ" in line:
                        match = re.search(r"ແຂວງ\s*:\s*([^\s]+)", line)
                        if match:
                            province = match.group(1).strip()
                    
                    # Match Academic Year (ສົກຮຽນ or ສກົ ຮຽນ)
                    if "ຮຽນ" in line and ":" in line:
                        match = re.search(r"ຮຽນ\s*:\s*([\d\s-]+)", line)
                        if match:
                            academic_year = match.group(1).strip()
            
            # Extract tables for student data
            tables = page.extract_tables()
            
            for table in tables:
                for row in table:
                    if not row: continue
                    row = ['' if x is None else str(x).strip() for x in row]
                    
                    if len(row) < 30: 
                        continue
                        
                    if 'ຊ່ ືและ' in row[1] or 'ເພດ' in row[2]:
                        continue
                    
                    if not row[0].replace('\n','').isdigit():
                        continue

                    full_name = row[1].replace('\n', ' ')
                    birth_info = row[6].split('\n')
                    birth_date = birth_info[0] if len(birth_info) > 0 else ""

                    female_mark = row[2]
                    male_mark = row[3]
                    gender = 'Female' if female_mark and not male_mark else 'Male'

                    score_str = row[-2]
                    score = parse_score(score_str)
                    
                    data.append({
                        'No': f"{len(data) + 1:04d}",
                        'Name': full_name,
                        'Birth_Date': birth_date,
                        'Gender': gender,
                        'Province': province,
                        'Academic_Year': academic_year,
                        'School': current_school,
                        'Score': score
                    })

            if (i + 1) % 50 == 0:
                print(f"Processed {i + 1} pages...")

    # Create DataFrame
    df = pd.DataFrame(data)
    
    # Logic to find the first available filename
    import os
    base_name = 'Vientiane_Capital_student_data_detailed'
    index = 1
    while True:
        output_file = f"{base_name}{index}.csv"
        if not os.path.exists(output_file):
            break
        index += 1
    
    # Save to CSV
    df.to_csv(output_file, index=False, encoding='utf-8-sig')
    
    print(f"\nSuccessfully extracted {len(df)} students.")
    print(f"File saved to: {output_file}")
    print("\nPreview of extracted data:")
    print(df.head())

except Exception as e:
    print(f"An error occurred: {e}")
    import traceback
    traceback.print_exc()
