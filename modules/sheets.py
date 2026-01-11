import os
import logging
import gspread
from google.oauth2.service_account import Credentials

logger = logging.getLogger("pipeline.sheets")
SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']

def _client():
    creds_path = os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON_PATH', 'credentials.json')
    if not os.path.exists(creds_path):
        logger.error(f'Service account file not found at {creds_path}')
        return None
    try:
        creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
        return gspread.authorize(creds)
    except Exception as e:
        logger.exception('Failed to initialize gspread client')
        return None

def fetch_pending_quote():
    channel = os.environ.get("CHANNEL", "DefaultChannel")
    sheet_id = os.environ.get(f'{channel}_GOOGLE_SHEET_ID')
    if not sheet_id:
        logger.warning('No sheet id set')
        return None
    gc = _client()
    if gc is None:
        return None
    sh = gc.open_by_key(sheet_id)
    worksheet = sh.sheet1
    rows = worksheet.get_all_records()
    for idx, r in enumerate(rows, start=2):
        if r.get('status') == 'Pending':
            r['_row'] = idx
            return r
    return None

def find_row_by_folder(folder_name):
    channel = os.environ.get("CHANNEL", "DefaultChannel")
    sheet_id = os.environ.get(f'{channel}_GOOGLE_SHEET_ID')
    if not sheet_id:
        logger.warning('No sheet id set')
        return None
    gc = _client()
    if gc is None:
        return None
    sh = gc.open_by_key(sheet_id)
    worksheet = sh.sheet1
    rows = worksheet.get_all_records()
    for idx, r in enumerate(rows, start=2):
        if r.get('folderName') == f'{folder_name}':
            r['_row'] = idx
            return r
    return None

def update_sheet(row, youtube_id=None, publish_at=None, title=None, description=None, tags=None, fbtags=None):
    channel = os.environ.get("CHANNEL", "DefaultChannel")
    sheet_id = os.environ.get(f'{channel}_GOOGLE_SHEET_ID')
    gc = _client()
    if gc is None:
        logger.error('Cannot update sheet; gspread client init failed.')
        return
    sh = gc.open_by_key(sheet_id)
    worksheet = sh.sheet1

    header_row = worksheet.row_values(1)
    col_map = {name: idx for idx, name in enumerate(header_row, start=1)}

    if 'status' in col_map:
        worksheet.update_cell(row['_row'], col_map['status'], 'Uploaded')
    if 'publish' in col_map and publish_at:
        worksheet.update_cell(row['_row'], col_map['publish'], publish_at)
    if 'youtubeId' in col_map and youtube_id:
        worksheet.update_cell(row['_row'], col_map['youtubeId'], youtube_id)
    if 'title' in col_map and title:
        worksheet.update_cell(row['_row'], col_map['title'], title)
    if 'description' in col_map and description:
        worksheet.update_cell(row['_row'], col_map['description'], description)
    if 'tags' in col_map and tags:
        worksheet.update_cell(row['_row'], col_map['tags'], ', '.join(tags))
    if 'fbtags' in col_map and fbtags:
        worksheet.update_cell(row['_row'], col_map['fbtags'], fbtags)

    logger.info(
        f"Row {row['_row']} updated: status='Published', youtubeId={youtube_id}, publish={publish_at}, title={title}"
    )
