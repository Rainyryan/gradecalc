import streamlit as st
import pandas as pd
import numpy as np
import re
import io
from streamlit_ace import st_ace  # NEW: Adds IDE-like text editing

st.set_page_config(page_title="Universal Grade Calculator", layout="wide")
st.title("🎓 Universal Grade Calculator")

# --- HELPER FUNCTIONS ---
def clean_var_name(name):
    name = str(name).replace('%', 'pct')
    clean = re.sub(r'\W+', '_', name.strip())
    return clean.strip('_')

def to_excel(df):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Final Grades')
    return output.getvalue()

# --- INITIALIZE SESSION STATE ---
if 'gs_df' not in st.session_state:
    st.session_state.gs_df = pd.DataFrame()
if 'ic_df' not in st.session_state:
    st.session_state.ic_df = pd.DataFrame()

# ==========================================
# STEP 1: GRADESCOPE DATA
# ==========================================
st.header("Step 1: Gradescope Data")
gs_file = st.file_uploader("Upload Gradescope CSV", type=['csv'])

if gs_file:
    df_gs = pd.read_csv(gs_file)
    if 'Email' in df_gs.columns:
        df_gs['Email'] = df_gs['Email'].str.lower().str.strip()
    
    st.session_state.gs_df = df_gs
    
    all_gs_cols = [c for c in df_gs.columns if 'Max Points' not in c and 'Lateness' not in c and 'Submission Time' not in c]
    selected_gs_items = st.multiselect(
        "Select the columns that represent Grade Items:", 
        options=all_gs_cols,
        default=[c for c in all_gs_cols if 'Exam' in c or 'Quiz' in c or 'Project' in c]
    )
    
    if selected_gs_items:
        max_points_data = []
        for item in selected_gs_items:
            max_col = f"{item} - Max Points"
            max_val = df_gs[max_col].dropna().iloc[0] if max_col in df_gs.columns and not df_gs[max_col].dropna().empty else "Unknown"
            
            max_points_data.append({
                "Original Column": item, 
                "Formula Variable": clean_var_name(item),
                "Max Points": max_val
            })
            
        st.write("**Detected Gradescope Variables & Max Points:**")
        # Force the dataframe to be strings so Streamlit/Arrow doesn't crash on % signs
        st.dataframe(pd.DataFrame(max_points_data).astype(str), hide_index=True)

# ==========================================
# STEP 2: ICLICKER DATA
# ==========================================
st.header("Step 2: iClicker Data (Optional)")
ic_file = st.file_uploader("Upload iClicker CSV", type=['csv'])

if ic_file:
    df_ic_raw = pd.read_csv(ic_file)
    
    # Grab "Possible Points"
    possible_points_dict = {}
    possible_row = df_ic_raw[df_ic_raw.iloc[:, 0].astype(str).str.contains("Possible", case=False, na=False)]
    if not possible_row.empty:
        for col in df_ic_raw.columns:
            val = possible_row[col].values[0]
            possible_points_dict[col] = val if pd.notna(val) else "Unknown"

    df_ic = df_ic_raw.copy()
    if 'Email' in df_ic.columns:
        df_ic = df_ic[df_ic['Email'].notna()]
        df_ic['Email'] = df_ic['Email'].str.lower().str.strip()
        
    st.session_state.ic_df = df_ic
    
    selected_ic_items = st.multiselect(
        "Select the iClicker columns to use as Grade Items:", 
        options=[c for c in df_ic.columns if c not in ['Name', 'Email', 'Student ID']],
        default=[c for c in df_ic.columns if 'Quiz' in c or 'Total' in c]
    )
    
    if selected_ic_items:
        ic_vars = []
        for item in selected_ic_items:
            max_val = possible_points_dict.get(item, "Unknown")
            ic_vars.append({
                "Original Column": item, 
                "Formula Variable": clean_var_name(item),
                "Max Points": max_val
            })
            
        st.write("**Detected iClicker Variables & Max Points:**")
        # Force to string to prevent ArrowInvalid conversion errors
        st.dataframe(pd.DataFrame(ic_vars).astype(str), hide_index=True)

# ==========================================
# STEP 3: MERGE & FORMULA ENGINE
# ==========================================
if not st.session_state.gs_df.empty:
    st.header("Step 3: Define Grading Formula")
    
    # Merge datasets
    if not st.session_state.ic_df.empty:
        merged_df = pd.merge(st.session_state.gs_df, st.session_state.ic_df, on='Email', how='outer')
    else:
        merged_df = st.session_state.gs_df.copy()
        
    # Guarantee Unique Variable Names
    new_columns = []
    seen = set()
    for col in merged_df.columns:
        base_name = clean_var_name(col)
        if base_name in seen:
            i = 1
            while f"{base_name}_{i}" in seen:
                i += 1
            base_name = f"{base_name}_{i}"
        seen.add(base_name)
        new_columns.append(base_name)
        
    merged_df.columns = new_columns
    
    # Ensure numeric types
    for col in merged_df.columns:
        if col not in ['First_Name', 'Last_Name', 'Email', 'Name', 'SID']:
            merged_df[col] = pd.to_numeric(merged_df[col], errors='coerce').fillna(0)

    st.info("💡 **Formula Builder:** Start typing a variable name below and the editor will **autocomplete** it for you.")
    
    # --- UPDATED AUTOCOMPLETE LOGIC ---
    # 1. Get the cleaned names of the SPECIFICALLY selected items from Step 1 and 2
    gs_vars = [clean_var_name(item) for item in selected_gs_items]
    ic_vars = [clean_var_name(item) for item in selected_ic_items] if ic_file else []
    
    # 2. Define helpful Python keywords for math
    math_keywords = ["sum", "max", "min", "abs", "round"]
    
    # 3. Combine into a clean list for the editor
    all_allowed_vars = sorted(list(set(gs_vars + ic_vars + math_keywords)))
    
    # 4. Inject them as comments at the top
    # Ace Editor will prioritize these words for autocomplete
    available_vars_str = ", ".join(all_allowed_vars)
    autocomplete_seed = f"# --- VALID VARIABLES & KEYWORDS --- \n# {available_vars_str}\n\n"
    
    default_formula = """# Write your formulas here (Autocomplete is ON!):
# Drops the 6 lowest scores among all 31 quizzes (excluding first two weeks, 4 quizzes)
Attendance_total = drop_lowest(6,\
    Quiz_06_Optimization, Quiz_07_Gradient, Quiz_08_Hypothesis, Quiz_09_Separable, \
    Quiz_10_Bayesian, Quiz_11_False_Alarm, Quiz_12_MLE, Quiz_13_Connection, \
    Quiz_14_Perturbation, Quiz_15_Attack, Quiz_16_Min_Max, Quiz_17_Defense, \
    Quiz_18_VAE, Quiz_20_Reparameterization, Quiz_21_DDPM_Building_Block, \
    Quiz_22_DDMP_ELBO, Quiz_23_DDPM_Training, Quiz_24_CLIP, Quiz_25_Transformer,\
    Quiz_26_Application, Quiz_27_Score_Langevin, Quiz_28_Score_Matching, \
    Quiz_29_Inverse, Quiz_30_Training, Quiz_31_Probability, Quiz_32_PAC, \
    Quiz_33_Growth, Quiz_34_VC, Quiz_35_Bias, Quiz_36_Overfit, Quiz_37_Regularization\
)

Attendance = Attendance_total
Exams_Total = max(Exam_1, Exam_1_Make_up) + max(Exam_2, Exam_2_Make_up) +max(Exam_3, Exam_3_Make_up)
Day_One = max(Day_One_Exam, Day_One_Exam_Makeup)*100/6


Project = Project_Initial_Submission+Project_Final_Submission_Part_1_Research_paper+Project_Final_Submission_Part_2_LLM_reflection_report

Final_Grade = 0.02*Day_One+0.18 * Attendance + 0.2 * (Exams_Total+Project) + Course_Evaluation_Bonus

export(Attendance, Exams_Total, Project, Final_Grade)
"""

    # --- RENDER EDITOR ---
    formulas = st_ace(
        value=autocomplete_seed + default_formula,
        language='python',
        theme='dark',
        keybinding='vscode',
        show_gutter=True,
        auto_update=True,
        height=500,
        wrap=True
    )
    
    if st.button("🧮 Calculate Final Grades"):
        try:
            # 1. Prepare the math environment
            # We create a dictionary that contains all our columns as variables
            context = {col: merged_df[col] for col in merged_df.columns}
            
            # Add powerful helper functions to the environment
            context['max'] = np.maximum
            context['min'] = np.minimum
            context['np'] = np
            
            # New Helper: export(col1, col2, col3...)
            # This just stores the list of names for us to use later
            context['export_list'] = []
            def export_func(*args):
                context['export_list'] = list(args)
            context['export'] = export_func
            
            # Custom helper: drop_lowest(k, quiz1, quiz2, quiz3...)
            def drop_lowest(k, *args):
                # 1. Convert all arguments to a numpy array, forcing any None/NaN to 0
                # This fixes the 'NoneType' subscriptable error
                data = np.nan_to_num(np.array(args), nan=0.0)
                
                num_items = data.shape[0]
                k_int = int(k)
                
                # 2. Safety check: if k is too large, return 0s rather than crashing
                if k_int >= num_items:
                    return np.zeros(data.shape[1])
                    
                # 3. Sort and drop
                sorted_data = np.sort(data, axis=0)
                return np.sum(sorted_data[k_int:], axis=0)
            
            context['drop_lowest'] = drop_lowest
            
            user_created_vars = []

            # --- NEW: PRE-PROCESS MULTILINE FORMULAS ---
            raw_lines = formulas.split('\n')
            processed_lines = []
            buffer = ""

            for line in raw_lines:
                clean_line = line.strip()
                if clean_line.endswith('\\'):
                    # Remove the backslash and add to buffer
                    buffer += clean_line[:-1] + " "
                else:
                    # No backslash, end of this specific formula
                    processed_lines.append(buffer + clean_line)
                    buffer = ""

            user_created_vars = []

            # --- EXECUTE PROCESSED LINES ---
            for line in processed_lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                if '=' in line:
                    var_name, expression = line.split('=', 1)
                    var_name = var_name.strip()
                    expression = expression.strip()
                    
                    # Execute math using context
                    context[var_name] = eval(expression, {"__builtins__": None}, context)
                    merged_df[var_name] = context[var_name]
                    user_created_vars.append(var_name)
            
            st.success("✅ Grades calculated successfully!")
            
            # --- STEP 4: REVIEW & TARGET GRADE ---
            st.header("Step 4: Review and Download")
            
            if not user_created_vars:
                st.warning("No custom variables detected. Did you write an equation like `Final_Grade = ...`?")
                user_created_vars = merged_df.columns.tolist()
            
            # User tags the ultimate Final Grade
            final_grade_target = st.selectbox(
                "🎯 Which variable represents the ultimate Final Grade?", 
                options=user_created_vars,
                index=len(user_created_vars)-1
            )
            
            # 1. Start with basic identity
            identity_cols = ['First_Name', 'Last_Name', 'Email', 'SID']
            identity_cols = [c for c in identity_cols if c in merged_df.columns]

            # 2. Check if the user used the export() function in their formula
            if context.get('export_list'):
                # Use exactly what the user requested
                export_cols = identity_cols + context['export_list']
            else:
                # Default behavior if export() wasn't used
                selected_items_cleaned = [clean_var_name(c) for c in selected_gs_items]
                if ic_file:
                    selected_items_cleaned += [clean_var_name(c) for c in selected_ic_items]
                intermediate_vars = [v for v in user_created_vars if v != final_grade_target]
                export_cols = identity_cols + selected_items_cleaned + intermediate_vars + [final_grade_target]

            # Final Cleanup: Remove duplicates and non-existent columns
            export_cols = [c for c in list(dict.fromkeys(export_cols)) if c in merged_df.columns]
            
            final_export_df = merged_df[export_cols].copy()

            st.write(f"### Final Roster (Sorted by `{final_grade_target}`)")
            st.dataframe(final_export_df.sort_values(by=final_grade_target, ascending=False), use_container_width=True)
            
            # --- DOWNLOAD BUTTONS ---
            col1, col2 = st.columns(2)
            with col1:
                # We export the final_export_df instead of the whole merged_df
                csv_data = final_export_df.to_csv(index=False).encode('utf-8')
                st.download_button("⬇️ Download as CSV", data=csv_data, file_name="Final_Grades.csv", mime="text/csv", use_container_width=True)
            with col2:
                xlsx_data = to_excel(final_export_df)
                st.download_button("⬇️ Download as Excel (.xlsx)", data=xlsx_data, file_name="Final_Grades.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
        except Exception as e:
            st.error(f"⚠️ Error in formula: {str(e)}")
            st.warning("Please check your variable names for typos.")