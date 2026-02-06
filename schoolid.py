import pdfplumber
import polars as pl
import re
import sys
import os
import time

# Output settings
sys.stdout.reconfigure(encoding='utf-8')

# Regex patterns
SCHOOL_PATTERN = re.compile(r"ມາຈາກ\s*:\s*(.+)")
PROVINCE_PATTERN = re.compile(r"ແຂວງ\s*:\s*([^\s]+)")
EXAM_CENTER_PATTERN = re.compile(r"ສູນສອບເສັງ\s*:\s*(.+?)(?=\s*ມາຈາກ|$)")

def parse_score(val):
    try:
        if isinstance(val, str):
            val = val.replace(',', '')
        return float(val)
    except:
        return 0.0

def process_single_page(pdf, page_idx, shared_state):
    """Process a single page using shared PDF object."""
    page = pdf.pages[page_idx]
    results = []
    
    current_school = shared_state.get('school', 'Unknown')
    province = shared_state.get('province', 'Unknown')
    academic_year = shared_state.get('academic_year', 'Unknown')
    exam_center = shared_state.get('exam_center', 'Unknown')
    
    text = page.extract_text()
    
    if text:
        for line in text.split('\n'):
            if "ມາຈາກ" in line:
                match = SCHOOL_PATTERN.search(line)
                if match: 
                    current_school = match.group(1).strip()
                    shared_state['school'] = current_school
            
            if "ແຂວງ" in line:
                p_match = PROVINCE_PATTERN.search(line)
                if p_match: 
                    province = p_match.group(1).strip()
                    shared_state['province'] = province
            
            if "ສູນສອບເສັງ" in line:
                ec_match = EXAM_CENTER_PATTERN.search(line)
                if ec_match: 
                    exam_center = ec_match.group(1).strip()
                    shared_state['exam_center'] = exam_center

            if "ຮຽນ" in line and ":" in line:
                match = re.search(r"ຮຽນ\s*:\s*([\d\s-]+)", line)
                if match: 
                    academic_year = match.group(1).strip()
                    shared_state['academic_year'] = academic_year
    
    tables = page.extract_tables()
    for table in tables:
        for row in table:
            if not row: continue
            row = ['' if x is None else str(x).strip() for x in row]
            
            if len(row) < 20: continue
            if 'ຊ່ ືແລະ' in row[1] or 'ເພດ' in row[2]: continue
            if not row[0].replace('\n','').isdigit(): continue

            female_mark = row[2]
            male_mark = row[3]
            is_female = (female_mark and not male_mark) or (female_mark and male_mark)
            gender = 'F' if is_female else 'M'

            score = parse_score(row[-2])
            
            results.append({
                'School': current_school,
                'Province': province,
                'AcademicYear': academic_year,
                'ExamCenter': exam_center,
                'Gender': gender,
                'Score': score
            })
    
    return results

def main():
    pdf_path = r"2024_2025_Statistic\1. Vientiane Capital 2024-2025.pdf"
    output_filename = 'school_statistics_detailed1.csv'
    
    if not os.path.exists(pdf_path):
        print(f"Error: File not found at {pdf_path}")
        return

    start_time = time.time()
    print(f"Opening PDF: {pdf_path}")
    print("Using Polars for faster data processing...")
    
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"Total pages: {total_pages}")
        
        shared_state = {
            'school': 'Unknown',
            'province': 'Unknown', 
            'academic_year': 'Unknown',
            'exam_center': 'Unknown'
        }
        
        all_data = []
        batch_size = 50
        
        for batch_start in range(0, total_pages, batch_size):
            batch_end = min(batch_start + batch_size, total_pages)
            
            for page_idx in range(batch_start, batch_end):
                results = process_single_page(pdf, page_idx, shared_state)
                all_data.extend(results)
            
            progress = (batch_end / total_pages) * 100
            elapsed = time.time() - start_time
            eta = (elapsed / batch_end) * (total_pages - batch_end) if batch_end > 0 else 0
            print(f"Progress: {batch_end}/{total_pages} pages ({progress:.1f}%) - ETA: {eta:.0f}s")

    if not all_data:
        print("No data extracted.")
        return

    # Convert to Polars DataFrame (much faster than Pandas!)
    df = pl.DataFrame(all_data)
    print(f"Extracted {len(df)} students in {time.time() - start_time:.1f}s")

    # Processing Statistics using Polars (blazingly fast!)
    # Group by and aggregate
    stats_df = df.group_by(['School', 'Province', 'AcademicYear', 'ExamCenter']).agg([
        pl.len().alias('Total'),
        (pl.col('Gender') == 'M').sum().alias('Male'),
        (pl.col('Gender') == 'F').sum().alias('Female'),
        
        # Score >= 45
        (pl.col('Score') >= 45).sum().alias('Score >= 45'),
        ((pl.col('Score') >= 45) & (pl.col('Gender') == 'M')).sum().alias('Male >= 45'),
        ((pl.col('Score') >= 45) & (pl.col('Gender') == 'F')).sum().alias('Female >= 45'),
        
        # 35 <= Score < 45
        ((pl.col('Score') >= 35) & (pl.col('Score') < 45)).sum().alias('35 <= Score < 45'),
        ((pl.col('Score') >= 35) & (pl.col('Score') < 45) & (pl.col('Gender') == 'M')).sum().alias('35 <= Male < 45'),
        ((pl.col('Score') >= 35) & (pl.col('Score') < 45) & (pl.col('Gender') == 'F')).sum().alias('35 <= Female < 45'),
        
        # 25 <= Score < 35
        ((pl.col('Score') >= 25) & (pl.col('Score') < 35)).sum().alias('25 <= Score < 35'),
        ((pl.col('Score') >= 25) & (pl.col('Score') < 35) & (pl.col('Gender') == 'M')).sum().alias('25 <= Male < 35'),
        ((pl.col('Score') >= 25) & (pl.col('Score') < 35) & (pl.col('Gender') == 'F')).sum().alias('25 <= Female < 35'),
        
        # Score < 25
        (pl.col('Score') < 25).sum().alias('Score < 25'),
        ((pl.col('Score') < 25) & (pl.col('Gender') == 'M')).sum().alias('Male < 25'),
        ((pl.col('Score') < 25) & (pl.col('Gender') == 'F')).sum().alias('Female < 25'),
    ])
    
    # Add SchoolID column
    final_df = stats_df.with_row_index('SchoolID', offset=1)
    final_df = final_df.with_columns(
        pl.col('SchoolID').cast(pl.Utf8).str.zfill(2)
    )
    
    # Reorder columns
    cols = ['SchoolID', 'School', 'Province', 'AcademicYear', 'ExamCenter', 
            'Total', 'Male', 'Female',
            'Score >= 45', 'Male >= 45', 'Female >= 45',
            '35 <= Score < 45', '35 <= Male < 45', '35 <= Female < 45',
            '25 <= Score < 35', '25 <= Male < 35', '25 <= Female < 35',
            'Score < 25', 'Male < 25', 'Female < 25']
    final_df = final_df.select(cols)
    
    # Save to CSV
    final_df.write_csv(output_filename)
    
    total_time = time.time() - start_time
    print(f"\n=== Completed ===")
    print(f"Total time: {total_time:.1f} seconds")
    print(f"Detailed statistics saved to {output_filename}")
    print(final_df.head())

if __name__ == '__main__':
    main()
