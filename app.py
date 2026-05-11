import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import glob
import os

# ==========================================
# PAGE SETUP & CONFIGURATION
# ==========================================
st.set_page_config(page_title="ICD-9-CM Mapping", layout="wide")
st.title("ICD-9-CM Comprehensive Mapping Tool")

# Initialize Session State to track history
if 'history' not in st.session_state:
    st.session_state.history = []

def log_history(action_type, query):
    if query:
        if not st.session_state.history or st.session_state.history[-1]['Search Term'] != query:
            st.session_state.history.append({
                "Time": datetime.now().strftime("%H:%M:%S"),
                "Action Type": action_type,
                "Search Term": query
            })

def get_db_connection():
    return sqlite3.connect('icd9_procedures.db')

# Create FIVE separate tabs for a clean workspace
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🔍 Manual Search", 
    "⚙️ Phase 2 Auto Map", 
    "📚 Tabular PDF Search",
    "🕒 Search History",
    "📊 Raw Excel Viewer"
])

# ==========================================
# TAB 1: MANUAL DATABASE SEARCH
# ==========================================
with tab1:
    st.markdown("### Manual Database Search (Excel Core)")
    search_term = st.text_input("Enter Procedure Code (ID) or Keyword:", key="manual_search")
    
    if search_term:
        log_history("Manual Search", search_term)
        conn = get_db_connection()
        query = f"""
        SELECT PROCEDURE_CODE as "Target Code", LONG_DESCRIPTION as "Target Long Desc"
        FROM procedures 
        WHERE PROCEDURE_CODE LIKE '%{search_term}%' 
           OR LONG_DESCRIPTION LIKE '%{search_term}%'
        """
        results = pd.read_sql(query, conn)
        
        if not results.empty:
            # Force the Target Code to be treated as TEXT so zeros are not dropped
            results["Target Code"] = results["Target Code"].astype(str)
            
            view_mode = st.radio("View Options:", ["Data Table (View All)", "Individual Copy (Row-by-Row)"], key="view_tab1", horizontal=True)
            
            if view_mode == "Data Table (View All)":
                st.dataframe(results, use_container_width=True, hide_index=True)
            else:
                st.markdown("#### Click the icon in the top right of any box to copy that specific row:")
                for index, row in results.iterrows():
                    copy_string = f"{row['Target Code']}\t{row['Target Long Desc']}"
                    st.code(copy_string, language="text")
        else:
            st.warning("No matches found.")
        conn.close()

# ==========================================
# TAB 2: SEMANTIC MAPPING RULES (PHASE 2)
# ==========================================
with tab2:
    st.markdown("### Semantic Mapping Rules (Scenarios 1, 2, & 3)")
    
    abbreviation_dict = {
        "l-prp": "laser photocoagulation chorioretinal",
        "l-ip": "laser iridoplasty",
        "jensen": "jensen eye"
    }

    col1, col2 = st.columns(2)
    with col1:
        local_code = st.text_input("Local Code ID (Optional):", key="tab2_code")
    with col2:
        local_term = st.text_input("Local Procedure Name (Type and press Enter):", key="tab2_term")
        
    if local_term:
        log_history("Phase 2 Semantic Map", local_term)
        conn = get_db_connection()
        local_term_lower = local_term.lower().strip()
        
        if local_term_lower in abbreviation_dict:
            search_query = abbreviation_dict[local_term_lower]
            st.info(f"Abbreviation Expanded: '{search_query}'")
        else:
            search_query = local_term_lower
            
        valid_keywords = [word for word in search_query.split() if len(word) > 2]
        conditions = [f"LONG_DESCRIPTION LIKE '%{word}%'" for word in valid_keywords]
        
        if conditions:
            where_clause = " OR ".join(conditions)
            query = f"SELECT PROCEDURE_CODE as 'Target Code', LONG_DESCRIPTION as 'Target Description' FROM procedures WHERE {where_clause}"
            df = pd.read_sql(query, conn)
            
            if not df.empty:
                # Force the Target Code to be treated as TEXT
                df["Target Code"] = df["Target Code"].astype(str)
                
                map_categories, map_types = [], []
                local_word_set = set(valid_keywords)
                
                for index, row in df.iterrows():
                    target_desc = str(row["Target Description"]).lower().strip()
                    target_word_set = set([w for w in target_desc.split() if len(w) > 2])
                    
                    if search_query == target_desc:
                        map_categories.append("Exact Match")
                        map_types.append("1")
                    elif target_desc in search_query and len(target_desc) < len(search_query):
                        map_categories.append("Broader Match")
                        map_types.append("2")
                    else:
                        intersection = local_word_set.intersection(target_word_set)
                        if len(intersection) > 0:
                            map_categories.append(f"Partial Match")
                            map_types.append("3")
                        else:
                            map_categories.append("Unmapped")
                            map_types.append("4")
                
                df["Map Category"] = map_categories
                df["Map Type"] = map_types
                df = df.sort_values(by="Map Type")
                
                st.success(f"Analysis Complete! Found {len(df)} potential mappings.")
                
                view_mode_2 = st.radio("View Options:", ["Data Table (View All)", "Individual Copy (Row-by-Row)"], key="view_tab2", horizontal=True)
                
                if view_mode_2 == "Data Table (View All)":
                    st.dataframe(df, use_container_width=True, hide_index=True)
                else:
                    st.markdown("#### Click the icon in the top right of any box to copy that specific row:")
                    for index, row in df.iterrows():
                        st.caption(f"**Map Type {row['Map Type']} - {row['Map Category']}**")
                        copy_string = f"{row['Target Code']}\t{row['Target Description']}\t{row['Map Category']}"
                        st.code(copy_string, language="text")
            else:
                st.error("Scenario 3: Unmapped. No keywords matched the core database.")
        else:
            st.warning("Please enter longer descriptive words.")
        conn.close()

# ==========================================
# TAB 3: TABULAR PDF REFERENCE ENGINE
# ==========================================
with tab3:
    st.markdown("### Tabular PDF Reference Engine")
    st.info("Search the official PDF Tabular Instructions to discover synonyms, 'Includes', and 'Excludes' notes.")
    
    pdf_search = st.text_input("Enter a clinical term to find hidden PDF references:", key="pdf_search")
    
    if pdf_search:
        log_history("PDF Reference Search", pdf_search)
        conn = get_db_connection()
        
        try:
            tabular_query = f"SELECT PROCEDURE_CODE as 'Code', CLINICAL_CONTEXT as 'Clinical Instruction' FROM pdf_tabular WHERE CLINICAL_CONTEXT LIKE '%{pdf_search}%'"
            tabular_df = pd.read_sql(tabular_query, conn)
            
            if not tabular_df.empty:
                # Force Code column to string
                tabular_df["Code"] = tabular_df["Code"].astype(str)
                
                view_mode_3 = st.radio("View Options:", ["Data Table (View All)", "Individual Copy (Row-by-Row)"], key="view_tab3", horizontal=True)
                
                if view_mode_3 == "Data Table (View All)":
                    st.dataframe(tabular_df, use_container_width=True, hide_index=True)
                else:
                    st.markdown("#### Click the icon in the top right of any box to copy that specific row:")
                    for index, row in tabular_df.iterrows():
                        copy_string = f"{row['Code']}\t{row['Clinical Instruction']}"
                        st.code(copy_string, language="text")
            else:
                st.warning("No matches found in the Tabular Instructions.")
        except Exception as e:
            st.error("Tabular List table not found. Make sure you successfully ran 'add_tabular.py'.")
            
        conn.close()

# ==========================================
# TAB 4: SEARCH HISTORY
# ==========================================
with tab4:
    st.markdown("### 🕒 Your Session History")
    
    if st.session_state.history:
        history_df = pd.DataFrame(st.session_state.history)
        st.dataframe(history_df, use_container_width=True, hide_index=True)
        
        with st.expander("Show Copyable History Format"):
            st.caption("📋 **Copy Full History to Excel:**")
            st.code(history_df.to_csv(index=False, sep='\t'), language="text")
        
        if st.button("Clear History"):
            st.session_state.history = []
            st.rerun()
    else:
        st.write("No history yet. Run a few searches in the other tabs to start tracking!")

# ==========================================
# TAB 5: RAW EXCEL VIEWER
# ==========================================
with tab5:
    st.markdown("### 📊 Raw Excel Viewer")
    st.info("View your original Excel datasets. All columns are loaded as text to preserve leading and trailing zeros in procedure codes!")

    # Find any Excel files (.xlsx or .xls) in the folder
    available_excels = glob.glob("*.xlsx") + glob.glob("*.xls")

    if not available_excels:
        st.warning("⚠️ No Excel files were found in this folder. Please upload one below:")
        uploaded_excel = st.file_uploader("Upload Excel File", type=["xlsx", "xls"])
        
        if uploaded_excel is not None:
            try:
                xls = pd.ExcelFile(uploaded_excel)
                sheet_name = st.selectbox("Select a Sheet to view:", xls.sheet_names)
                
                # CRITICAL FIX: dtype=str forces pandas to read all codes exactly as they are written
                df = pd.read_excel(xls, sheet_name=sheet_name, dtype=str)
                st.dataframe(df, use_container_width=True)
            except Exception as e:
                st.error(f"Error reading Excel file: {e}. Make sure you have 'openpyxl' installed.")
    else:
        # Create a dropdown to select the file
        selected_excel = st.selectbox("Select an Excel file to view:", available_excels)
        
        try:
            xls = pd.ExcelFile(selected_excel)
            sheet_name = st.selectbox("Select a Sheet to view:", xls.sheet_names)
            
            with open(selected_excel, "rb") as f:
                excel_bytes = f.read()
            st.download_button(
                label="📥 Download / Open this Excel file natively",
                data=excel_bytes,
                file_name=selected_excel,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            
            # CRITICAL FIX: dtype=str forces pandas to read all codes exactly as they are written
            df = pd.read_excel(xls, sheet_name=sheet_name, dtype=str)
            st.dataframe(df, use_container_width=True)
            
        except Exception as e:
            st.error(f"Error reading Excel file: {e}. If it says missing dependency, run 'pip install openpyxl' in your terminal.")