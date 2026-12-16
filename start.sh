#!/bin/sh
cd "$(dirname "$0")"
python -m pip install -r requirements.txt && python -m streamlit run main.py
