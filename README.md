# Smart Recruitment Assistant (SRA)

## Overview
This is a Smart Recruitment Assistant application built with Flask. It helps recruiters manage interviews and match resumes to job descriptions.

## Requirements
- Python 3.14.0
- See `requirements.txt` for python packages.

## Setup
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Application
Run the application with:
```bash
python main.py
```
The application will start on `http://127.0.0.1:5000`.

## Features
- **Recruiter Dashboard**: Schedule interviews, view stats, match resumes.
- **User Dashboard**: Apply for jobs, view notifications.
- **Resume Parsing**: Extracts text from PDF, DOCX, and TXT files.
- **Resume Matching**: Uses TF-IDF and Cosine Similarity to match resumes with job descriptions.
