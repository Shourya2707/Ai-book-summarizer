import os
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote
import google.generativeai as genai
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('summaries.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_title TEXT NOT NULL,
            author TEXT NOT NULL,
            summary_text TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Configure Gemini 1.5 Flash
api_key = os.environ.get("GEMINI_API_KEY")
if api_key and api_key != "YOUR_API_KEY_HERE":
    genai.configure(api_key=api_key)
else:
    print("WARNING: GEMINI_API_KEY is not set correctly in the .env file.")

model = genai.GenerativeModel('gemini-flash-latest')

# CORS Setup - Might not be needed anymore since frontend and backend are on same origin, 
# but keeping it just in case someone hits the API directly from another origin.
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'POST,OPTIONS')
    return response

def clean_text(text):
    """Remove citations and clean whitespace"""
    return re.sub(r'\[\d+\]', '', text).strip()

def fetch_book_data(book_title, author):
    """Multi-source scraper optimized for plot extraction using APIs"""
    collected_data = []
    headers = {'User-Agent': 'BookSummarizerApp/1.0 (test@example.com)'}
    
    # Wikipedia API
    try:
        wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&prop=extracts&exintro&titles={quote(book_title)}&format=json"
        wiki_res = requests.get(wiki_url, headers=headers, timeout=5)
        if wiki_res.status_code == 200:
            data = wiki_res.json()
            pages = data['query']['pages']
            for page_id in pages:
                extract = pages[page_id].get('extract', '')
                if extract:
                    soup = BeautifulSoup(extract, 'html.parser')
                    clean_ext = clean_text(soup.get_text())
                    collected_data.append(f"Wikipedia Intro:\n{clean_ext}")
                    break
    except:
        pass
    
    # Open Library API
    try:
        ol_url = f"https://openlibrary.org/search.json?title={quote(book_title)}&author={quote(author)}"
        ol_res = requests.get(ol_url, headers=headers, timeout=5)
        if ol_res.status_code == 200:
            data = ol_res.json()
            docs = data.get('docs', [])
            if docs:
                first = docs[0]
                if 'key' in first:
                    work_url = f"https://openlibrary.org{first['key']}.json"
                    work_res = requests.get(work_url, headers=headers, timeout=5)
                    if work_res.status_code == 200:
                        work_data = work_res.json()
                        desc = work_data.get('description')
                        if isinstance(desc, dict):
                            desc = desc.get('value', '')
                        if desc:
                            collected_data.append(f"Open Library Description:\n{clean_text(desc)}")
    except:
        pass
    
    return "\n\n".join(collected_data) if collected_data else None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/summarize', methods=['POST', 'OPTIONS'])
def summarize():
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json()
        book_title = data.get('bookTitle', '').strip()
        author = data.get('author', '').strip()

        if not book_title:
            return jsonify({'error': 'Book title is required'}), 400

        # Step 1: Fetch raw data
        raw_data = fetch_book_data(book_title, author)
        if not raw_data:
            return jsonify({'error': 'No book data found'}), 404

        # Step 2: Generate summary with Gemini 1.5 Flash
        load_dotenv(override=True)
        current_api_key = os.environ.get("GEMINI_API_KEY")
        if not current_api_key or current_api_key == "YOUR_API_KEY_HERE":
             return jsonify({'error': 'Gemini API key is not configured on the server.'}), 500
        else:
             genai.configure(api_key=current_api_key)
             
        prompt = f"""
        Generate a comprehensive 6-8 paragraph book summary with these points:

1. Introduction: (1 paragraph):
   - Book title and author context
   - Main theme or premise

2. Plot Summary: (3-4 paragraphs):
   - Detailed chronological plot progression
   - Key events with explanations
   - Main character arcs

3. Analysis: (2 paragraphs):
   - Major themes and symbols
   - Author's message or social commentary
   - Notable literary techniques

4. Conclusion: (1 paragraph):
   - Overall impact/legacy
   - Why it remains relevant

Write in clear, engaging prose at a college reading level. 
Include specific examples and quotations where available.
Write naturally book tittle and author name without highlighting the title.
        
        Source data:
        {raw_data}
        """
        
        response = model.generate_content(prompt)
        summary = response.text

        # Save to database
        conn = sqlite3.connect('summaries.db')
        c = conn.cursor()
        c.execute('INSERT INTO history (book_title, author, summary_text) VALUES (?, ?, ?)',
                  (book_title, author, summary))
        conn.commit()
        conn.close()

        return jsonify({
            'summary': summary,
            'model': 'gemini-1.5-flash'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/history', methods=['GET'])
def get_history():
    try:
        conn = sqlite3.connect('summaries.db')
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT id, book_title, author, created_at FROM history ORDER BY id DESC')
        rows = c.fetchall()
        
        history = []
        for row in rows:
            history.append({
                'id': row['id'],
                'book_title': row['book_title'],
                'author': row['author'],
                'created_at': row['created_at']
            })
        conn.close()
        return jsonify(history)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/<int:summary_id>', methods=['GET'])
def get_summary_by_id(summary_id):
    try:
        conn = sqlite3.connect('summaries.db')
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM history WHERE id = ?', (summary_id,))
        row = c.fetchone()
        conn.close()
        
        if row:
            return jsonify({
                'id': row['id'],
                'book_title': row['book_title'],
                'author': row['author'],
                'summary': row['summary_text'],
                'created_at': row['created_at']
            })
        else:
            return jsonify({'error': 'Summary not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    app.run(port=5001, debug=True)
