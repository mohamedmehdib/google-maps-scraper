#!/usr/bin/env python3
import os
import json
import subprocess
import csv
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

METADATA_PATH = "/tmp/gmaps_current_job.json"
TOKENS_PATH = os.path.expanduser("~/.hermes/google_tokens.json")

# OAuth client credentials are supplied via environment variables; never hardcode them.
CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

def get_metadata():
    if not os.path.exists(METADATA_PATH):
        return None
    with open(METADATA_PATH, 'r') as f:
        return json.load(f)

def is_container_running():
    result = subprocess.run(["docker", "ps", "--filter", "name=gmaps-scraper", "--format", "{{.Names}}"], 
                           capture_output=True, text=True)
    return "gmaps-scraper" in result.stdout

def load_credentials():
    """Load credentials from token file, handling the '1|' prefix."""
    with open(TOKENS_PATH, 'r') as f:
        raw = f.read()
        if "|" in raw:
            json_str = raw.split('|', 2)[-1]
        else:
            json_str = raw
        tokens_data = json.loads(json_str)
    # tokens_data is a dict with access_token, refresh_token, etc.
    # Build credentials with refresh token and client id/secret
    creds = Credentials(
        token=tokens_data.get('access_token'),
        refresh_token=tokens_data.get('refresh_token'),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    return creds

def clean_phone(phone):
    if not phone:
        return ""
    import re
    cleaned = re.sub(r'^(\\+216|00216)', '', phone).strip()
    return cleaned

def clean_address(address_json):
    if not address_json:
        return ""
    try:
        data = json.loads(address_json)
        city = data.get('city', '').strip()
        borough = data.get('borough', '').strip()
        state = data.get('state', '').strip()
        parts = []
        if city: parts.append(city)
        if borough: parts.append(borough)
        if state and state not in parts: parts.append(state)
        return ", ".join(parts)
    except:
        return address_json

def upload_to_sheets(csv_path, title):
    try:
        creds = load_credentials()
        service = build('sheets', 'v4', credentials=creds)
        
        # Create a new spreadsheet
        spreadsheet = service.spreadsheets().create(body={'properties': {'title': title}}).execute()
        spreadsheet_id = spreadsheet.get('spreadsheetId')
        url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
        
        # Read CSV and prepare data
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = []
            for row in reader:
                name = row.get('title', '')
                category = row.get('category', '')
                address_raw = row.get('complete_address', '')
                address = clean_address(address_raw)
                website = row.get('website', '')
                phone = clean_phone(row.get('phone', ''))
                rows.append([name, category, address, website, phone])
        
        # Header
        final_values = [["Name", "Category", "Adresse", "Website", "Phone"]] + rows
        
        # Upload data
        body = {'values': final_values}
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range="Sheet1!A1",
            valueInputOption="RAW",
            body=body
        ).execute()
        
        return url
    except Exception as e:
        return f"Error uploading to Sheets: {str(e)}"

def cleanup(job_id):
    if os.path.exists(METADATA_PATH):
        os.remove(METADATA_PATH)
    if job_id:
        try:
            subprocess.run(["hermes", "cron", "remove", job_id], check=True, capture_output=True)
        except subprocess.CalledProcessError:
            pass

def main():
    metadata = get_metadata()
    if not metadata:
        return

    if is_container_running():
        return

    topic = metadata.get('topic', '').lower()
    city = metadata.get('city', '').lower()
    ext = metadata.get('ext', 'csv').lower()
    file_path = f"/tmp/gmaps_{topic}_{city}.{ext}"
    
    if not os.path.exists(file_path):
        file_path = f"/tmp/gmaps_{metadata.get('topic')}_{metadata.get('city')}.{metadata.get('ext')}"

    if not os.path.exists(file_path):
        print(f"❌ Scraper stopped but no result file found at {file_path}. The job may have failed.")
        cleanup(metadata.get('job_id'))
        return

    # Process results
    title = f"Gmaps Leads - {metadata.get('topic')} ({metadata.get('city')})"
    url = upload_to_sheets(file_path, title)

    if "https://docs.google.com" in url:
        print(f"✅ **Scraping Complete!**\\n\\nI've extracted the leads for {metadata.get('topic')} in {metadata.get('city')} and uploaded them to your Google Sheet:\\n\\n{url}")
    else:
        print(f"❌ Scraper finished, but I encountered an error uploading the results: {url}")

    cleanup(metadata.get('job_id'))

if __name__ == "__main__":
    main()