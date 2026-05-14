# 🎓 Universal Grade Calculator

A lightweight, Python-based grading tool built with Streamlit. It allows TAs and Instructors to merge Gradescope and iClicker data, write custom grading formulas with a built-in code editor, and export the final roster.

## Features
* **Auto-Merging:** Joins Gradescope and iClicker exports by email.
* **Smart IDE:** Built-in code editor with autocomplete and vector math support.
* **Data Safe:** Processes everything locally; no student data is sent to external servers.

## Installation

1. **Clone this repository:**
    ```bash
    git clone [https://github.com/Rainyryan/gradecalc.git](https://github.com/Rainyryan/gradecalc.git)
    cd gradecalc
    ```

2. **Create a virtual environment (optional but recommended):**
    ```bash
    conda create -n grade_app python=3.10 -y
    conda activate grade_app
    ```

3. **Install the requirements:**
    ```bash
    pip install -r requirements.txt
    ```

## Usage

1. **Run the app locally:**
    ```bash
    streamlit run app.py
    ```
2. **Access the app:** A browser tab will open automatically (usually `localhost:8501`).
3. **Upload data:** Drag and drop your Gradescope and iClicker `.csv` files.
4. **Build your formula:** Use the editor to calculate final grades, define custom variables, and drop lowest scores.
5. **Format the output:** Add the `export()` function to the bottom of your formula to define exactly which columns to save.
6. **Download:** Export your finalized roster as a CSV or Excel file.

## Formulas & Functions

The built-in formula editor supports standard Python math and includes the following helper functions:

* `max(a, b)`: Returns the highest score between two or more items for each student.
* `min(a, b)`: Returns the lowest score between two or more items for each student.
* `drop_lowest(k, item1, item2, ...)`: Drops the `k` lowest scores from the provided list of grade items and returns the sum of the remaining scores.
* `export(item1, item2, ...)`: Specifies the exact columns and the order they should appear in the final downloaded file.